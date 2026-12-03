
from flask import Flask, request, jsonify, send_from_directory, url_for, session, redirect
from flask_cors import CORS
from pathlib import Path
from PyPDF2 import PdfReader
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import mysql.connector
import os
import pickle
import re
import hashlib
import json

if __package__:
    from .filename_utils import (
        build_document_filename,
        extract_person_name,
        extract_session,
        extract_subject
    )
else:
    from filename_utils import (
        build_document_filename,
        extract_person_name,
        extract_session,
        extract_subject
    )


# =========================================================
# FLASK CONFIGURATION
# =========================================================

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "docsort-ai-local-development-key"
)

CORS(
    app,
    origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "http://localhost:5174"
    ],
    supports_credentials=True
)

app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False


# =========================================================
# PATHS AND ENVIRONMENT
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
MODEL_PATH = BASE_DIR / "docsort_model.pkl"

load_dotenv(PROJECT_DIR / ".env")

STORAGE_DIR = PROJECT_DIR / "storage" / "Documents"

GOOGLE_CLIENT_SECRET_FILE = PROJECT_DIR / "google_client_secret.json"

TOKEN_DIR = PROJECT_DIR / "tokens"
TOKEN_DIR.mkdir(parents=True, exist_ok=True)

GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:5000/google/callback"
)

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://127.0.0.1:5173"
)

GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/drive.file"
]


# =========================================================
# CATEGORIES
# =========================================================

CATEGORIES = [
    "AWS",
    "Google Cloud",
    "NPTEL",
    "Major Project Reports",
    "Needs Review"
]

for category in CATEGORIES:
    (STORAGE_DIR / category).mkdir(parents=True, exist_ok=True)


# =========================================================
# LOAD MACHINE LEARNING MODEL
# =========================================================

with open(MODEL_PATH, "rb") as file:
    model = pickle.load(file)


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )


# =========================================================
# GOOGLE DRIVE TOKEN HELPERS
# =========================================================

def get_token_path(email):
    """
    Generate a separate token filename for each Google account.
    """

    email_hash = hashlib.sha256(
        email.lower().encode("utf-8")
    ).hexdigest()

    return TOKEN_DIR / f"{email_hash}.json"


def save_google_credentials(email, credentials):
    """
    Save credentials separately for each teacher.
    """

    token_path = get_token_path(email)

    with open(token_path, "w", encoding="utf-8") as file:
        file.write(credentials.to_json())


def get_google_credentials(email):
    """
    Load and refresh the credentials of a connected teacher.
    """

    token_path = get_token_path(email)

    if not token_path.exists():
        return None

    try:
        with open(token_path, "r", encoding="utf-8") as file:
            token_data = json.load(file)

        credentials = Credentials.from_authorized_user_info(
            token_data,
            GOOGLE_SCOPES
        )

        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            save_google_credentials(email, credentials)

        if not credentials.valid:
            return None

        return credentials

    except Exception as error:
        print("Google credential error:", error)
        return None


# =========================================================
# GOOGLE DRIVE HELPERS
# =========================================================

def get_drive_service(email):
    """
    Create a Google Drive service using the current teacher's account.
    """

    credentials = get_google_credentials(email)

    if not credentials:
        return None

    return build(
        "drive",
        "v3",
        credentials=credentials,
        cache_discovery=False
    )


def get_or_create_drive_folder(drive_service, folder_name):
    """
    Find a category folder in the teacher's Drive.
    Create it if it does not exist.
    """

    safe_name = folder_name.replace("\\", "\\\\").replace("'", "\\'")

    response = drive_service.files().list(
        q=(
            f"name = '{safe_name}' "
            "and mimeType = 'application/vnd.google-apps.folder' "
            "and trashed = false"
        ),
        spaces="drive",
        fields="files(id, name)",
        pageSize=100
    ).execute()

    folders = response.get("files", [])

    if folders:
        return folders[0]["id"]

    folder_metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder"
    }

    folder = drive_service.files().create(
        body=folder_metadata,
        fields="id"
    ).execute()

    return folder["id"]


def upload_to_google_drive(file_path, category, email):
    """
    Upload a classified PDF into the connected teacher's Drive category folder.
    """

    drive_service = get_drive_service(email)

    if not drive_service:
        raise Exception("Google Drive account is not connected or authorized.")

    folder_id = get_or_create_drive_folder(
        drive_service,
        category
    )

    file_metadata = {
        "name": file_path.name,
        "parents": [folder_id]
    }

    media = MediaFileUpload(
        str(file_path),
        mimetype="application/pdf",
        resumable=True
    )

    uploaded_file = drive_service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id, name, webViewLink"
    ).execute()

    return {
        "file_id": uploaded_file.get("id"),
        "web_view_link": uploaded_file.get("webViewLink")
    }


# =========================================================
# GOOGLE OAUTH ROUTES
# =========================================================

@app.route("/google/login", methods=["GET"])
def google_login():

    if not GOOGLE_CLIENT_SECRET_FILE.exists():
        return jsonify({
            "error": "Google client secret file not found."
        }), 500

    try:
        flow = Flow.from_client_secrets_file(
            str(GOOGLE_CLIENT_SECRET_FILE),
            scopes=GOOGLE_SCOPES
        )

        flow.redirect_uri = GOOGLE_REDIRECT_URI

        authorization_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent"
        )

        session["google_oauth_state"] = state

        return redirect(authorization_url)

    except Exception as error:
        return jsonify({
            "error": str(error)
        }), 500


@app.route("/google/callback", methods=["GET"])
def google_callback():

    try:
        if not GOOGLE_CLIENT_SECRET_FILE.exists():
            return jsonify({
                "error": "Google client secret file not found."
            }), 500

        flow = Flow.from_client_secrets_file(
            str(GOOGLE_CLIENT_SECRET_FILE),
            scopes=GOOGLE_SCOPES,
            state=session.get("google_oauth_state")
        )

        flow.redirect_uri = GOOGLE_REDIRECT_URI

        flow.fetch_token(
            authorization_response=request.url
        )

        credentials = flow.credentials

        oauth_service = build(
            "oauth2",
            "v2",
            credentials=credentials,
            cache_discovery=False
        )

        user_info = oauth_service.userinfo().get().execute()

        email = user_info.get("email")

        if not email:
            raise Exception("Unable to identify Google account email.")

        save_google_credentials(email, credentials)

        session["teacher_email"] = email
        session.pop("google_oauth_state", None)

        return redirect(
            FRONTEND_URL + "/?drive=connected"
        )

    except Exception as error:
        print("Google OAuth callback error:", error)

        return redirect(
            FRONTEND_URL + "/?drive=error"
        )


@app.route("/google/status", methods=["GET"])
def google_status():

    email = session.get("teacher_email")

    if not email:
        return jsonify({
            "connected": False,
            "email": None
        })

    credentials = get_google_credentials(email)

    if not credentials:
        session.pop("teacher_email", None)

        return jsonify({
            "connected": False,
            "email": None
        })

    return jsonify({
        "connected": True,
        "email": email
    })


@app.route("/google/disconnect", methods=["POST"])
def google_disconnect():

    session.pop("teacher_email", None)

    return jsonify({
        "connected": False,
        "message": "Google Drive disconnected successfully."
    })


# =========================================================
# FILE HASH
# =========================================================

def calculate_file_hash(file_stream):
    """Generate SHA-256 hash of uploaded PDF."""

    sha256 = hashlib.sha256()

    file_stream.seek(0)

    for chunk in iter(lambda: file_stream.read(4096), b""):
        sha256.update(chunk)

    file_stream.seek(0)

    return sha256.hexdigest()


# =========================================================
# TEXT CLASSIFICATION
# =========================================================

def classify_text(text):

    text_lower = text.lower()

    if (
        "aws certified" in text_lower
        or "cloud practitioner" in text_lower
        or "amazon web services" in text_lower
    ):
        predicted_category = "AWS"
        method = "Keyword matching"

    elif (
        "google cloud" in text_lower
        or "google cloud certified" in text_lower
    ):
        predicted_category = "Google Cloud"
        method = "Keyword matching"

    elif (
        "nptel" in text_lower
        or "national programme on technology enhanced learning" in text_lower
    ):
        predicted_category = "NPTEL"
        method = "Keyword matching"

    else:
        predicted_category = None
        method = "Machine Learning"

    probabilities = model.predict_proba([text])[0]

    best_index = probabilities.argmax()
    confidence = float(probabilities[best_index])

    if predicted_category is None:
        predicted_category = model.classes_[best_index]

        if confidence < 0.40:
            predicted_category = "Needs Review"

    return {
        "category": predicted_category,
        "confidence": round(confidence * 100, 2),
        "method": method
    }


# =========================================================
# SESSION NAME
# =========================================================

def safe_session_name(session_name):

    session_name = re.sub(
        r'[<>:"/\\|?*]',
        "",
        session_name
    )

    session_name = re.sub(
        r"\s+",
        " ",
        session_name
    ).strip()

    return session_name or "Unknown Session"


# =========================================================
# DOCUMENT DETAILS
# =========================================================

def get_document_details(file_path, category_folder, category):

    relative_path = file_path.relative_to(
        PROJECT_DIR
    ).as_posix()

    category_relative_path = file_path.relative_to(
        category_folder
    )

    if category_relative_path.parent == Path("."):
        session_name = "Unsorted / Existing"
    else:
        session_name = category_relative_path.parent.as_posix()

    return {
        "filename": file_path.name,
        "category": category,
        "session": session_name,
        "stored_path": relative_path,
        "open_url": url_for(
            "open_document",
            category=category,
            filename=category_relative_path.as_posix(),
            _external=True
        )
    }


# =========================================================
# CLASSIFY ROUTE
# =========================================================

@app.route("/classify", methods=["POST"])
def classify_document():

    data = request.get_json()

    if not data or not data.get("text"):
        return jsonify({
            "error": "Document text is required"
        }), 400

    result = classify_text(data["text"])

    return jsonify({
        "filename": data.get("filename", "Unknown"),
        **result
    })


# =========================================================
# UPLOAD ROUTE
# =========================================================

@app.route("/upload", methods=["POST"])
def upload_document():

    if "file" not in request.files:
        return jsonify({
            "error": "No file uploaded"
        }), 400

    uploaded_file = request.files["file"]

    if uploaded_file.filename == "":
        return jsonify({
            "error": "No file selected"
        }), 400

    original_filename = secure_filename(
        uploaded_file.filename
    )

    if not original_filename.lower().endswith(".pdf"):
        return jsonify({
            "error": "Only PDF files are supported"
        }), 400

    connection = None
    cursor = None
    created_file_path = None

    try:

        # STEP 1: Generate SHA-256 hash

        file_hash = calculate_file_hash(
            uploaded_file.stream
        )

        # STEP 2: Check duplicate in database

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id, current_filename
            FROM documents
            WHERE file_hash = %s
            """,
            (file_hash,)
        )

        duplicate = cursor.fetchone()

        if duplicate:
            return jsonify({
                "duplicate": True,
                "message": "Duplicate document detected! This PDF has already been uploaded.",
                "existing_filename": duplicate[1]
            }), 409

        # STEP 3: Extract PDF text

        pdf = PdfReader(uploaded_file.stream)

        extracted_text = ""

        for page in pdf.pages:
            extracted_text += (
                page.extract_text() or ""
            ) + "\n"

        if not extracted_text.strip():
            return jsonify({
                "error": "No readable text found in PDF"
            }), 400

        # STEP 4: Classification

        result = classify_text(extracted_text)

        # STEP 5: Extract document details

        person_name = extract_person_name(
            extracted_text
        )

        subject = extract_subject(
            extracted_text
        )

        detected_session = extract_session(
            extracted_text
        )

        session_name = safe_session_name(
            detected_session or "Unknown Session"
        )

        # STEP 6: Create local category folders

        category_folder = (
            STORAGE_DIR / result["category"]
        )

        category_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        session_folder = (
            category_folder / session_name
        )

        session_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        # STEP 7: Generate filename

        filename = build_document_filename(
            result["category"],
            person_name,
            subject
        )

        file_path = session_folder / filename

        # STEP 8: Prevent filename overwrite

        suffix = 2

        while True:

            try:
                destination = file_path.open("xb")
                created_file_path = file_path
                break

            except FileExistsError:

                file_path = session_folder / (
                    f"{Path(filename).stem}_{suffix}"
                    f"{Path(filename).suffix}"
                )

                suffix += 1

        # STEP 9: Save PDF locally

        with destination:
            uploaded_file.stream.seek(0)
            uploaded_file.save(destination)

        stored_path = file_path.relative_to(
            PROJECT_DIR
        ).as_posix()

        # STEP 10: Save metadata in MySQL

        sql = """
            INSERT INTO documents (
                original_filename,
                current_filename,
                category,
                file_type,
                session,
                semester,
                upload_date,
                stored_path,
                confidence,
                classification_method,
                file_hash
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                CURRENT_TIMESTAMP, %s, %s, %s, %s
            )
        """

        values = (
            original_filename,
            file_path.name,
            result["category"],
            "PDF",
            session_name,
            None,
            stored_path,
            result["confidence"],
            result["method"],
            file_hash
        )

        cursor.execute(sql, values)

        document_id = cursor.lastrowid

        connection.commit()

        # STEP 11: Upload to connected teacher's Google Drive

        drive_result = None
        drive_error = None

        teacher_email = session.get("teacher_email")

        if teacher_email:

            try:
                drive_result = upload_to_google_drive(
                    file_path,
                    result["category"],
                    teacher_email
                )

            except Exception as error:
                drive_error = str(error)
                print("Google Drive upload error:", error)

        return jsonify({
            "id": document_id,
            "filename": file_path.name,
            "original_filename": original_filename,
            "person_name": person_name,
            "subject": subject,
            "category": result["category"],
            "confidence": result["confidence"],
            "method": result["method"],
            "session": session_name,
            "stored_path": stored_path,
            "duplicate": False,
            "drive_uploaded": drive_result is not None,
            "drive_email": teacher_email,
            "drive_file_id": (
                drive_result["file_id"]
                if drive_result else None
            ),
            "drive_web_view_link": (
                drive_result["web_view_link"]
                if drive_result else None
            ),
            "drive_error": drive_error,
            "message": "Document uploaded and saved successfully"
        })

    except mysql.connector.IntegrityError as error:

        if connection and connection.is_connected():
            connection.rollback()

        if created_file_path:
            created_file_path.unlink(missing_ok=True)

        if error.errno == 1062:
            return jsonify({
                "duplicate": True,
                "message": "Duplicate document detected! This PDF has already been uploaded."
            }), 409

        return jsonify({
            "error": str(error)
        }), 500

    except Exception as error:

        if connection and connection.is_connected():
            connection.rollback()

        if created_file_path:
            created_file_path.unlink(missing_ok=True)

        return jsonify({
            "error": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# =========================================================
# SEARCH ROUTE
# =========================================================

@app.route("/search", methods=["GET"])
def search_documents():

    query = request.args.get(
        "q",
        ""
    ).strip().lower()

    if not query:
        return jsonify({
            "error": "Search query is required"
        }), 400

    matches = []

    for category in CATEGORIES:

        category_folder = STORAGE_DIR / category

        for file_path in category_folder.rglob("*.pdf"):

            details = get_document_details(
                file_path,
                category_folder,
                category
            )

            if (
                query in file_path.name.lower()
                or query in details["session"].lower()
                or query in category.lower()
            ):
                matches.append(details)

    return jsonify({
        "query": query,
        "total": len(matches),
        "results": matches
    })


# =========================================================
# CATEGORY DOCUMENTS ROUTE
# =========================================================

@app.route("/documents/<category>", methods=["GET"])
def get_documents(category):

    if category not in CATEGORIES:
        return jsonify({
            "error": "Invalid category"
        }), 404

    category_folder = STORAGE_DIR / category

    documents = []

    for file_path in category_folder.rglob("*.pdf"):

        documents.append(
            get_document_details(
                file_path,
                category_folder,
                category
            )
        )

    return jsonify({
        "category": category,
        "total": len(documents),
        "documents": documents
    })


# =========================================================
# OPEN DOCUMENT ROUTE
# =========================================================

@app.route("/files/<category>/<path:filename>", methods=["GET"])
def open_document(category, filename):

    if category not in CATEGORIES:
        return jsonify({
            "error": "Invalid category"
        }), 404

    category_folder = STORAGE_DIR / category

    return send_from_directory(
        category_folder,
        filename,
        as_attachment=False
    )


# =========================================================
# SUMMARY ROUTE
# =========================================================

@app.route("/summary", methods=["GET"])
def get_summary():

    connection = None
    cursor = None

    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )

        # STEP 1: Total documents

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM documents
        """)

        total_documents = cursor.fetchone()["total"]

        # STEP 2: Category-wise counts

        cursor.execute("""
            SELECT category, COUNT(*) AS count
            FROM documents
            GROUP BY category
        """)

        category_counts = {
            category: 0 for category in CATEGORIES
        }

        for row in cursor.fetchall():
            category_counts[row["category"]] = row["count"]

        # STEP 3: Recent 5 uploads

        cursor.execute("""
            SELECT
                id,
                original_filename,
                current_filename,
                category,
                file_type,
                session,
                upload_date,
                confidence
            FROM documents
            ORDER BY upload_date DESC, id DESC
            LIMIT 5
        """)

        recent_uploads = []

        for row in cursor.fetchall():

            if row["upload_date"]:
                row["upload_date"] = (
                    row["upload_date"].isoformat()
                    if hasattr(row["upload_date"], "isoformat")
                    else str(row["upload_date"])
                )

            recent_uploads.append(row)

        return jsonify({
            "total_documents": total_documents,
            "category_counts": category_counts,
            "recent_uploads": recent_uploads
        })

    except Exception as error:

        return jsonify({
            "error": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# =========================================================
# DATABASE STATUS ROUTE
# =========================================================

@app.route("/db-status", methods=["GET"])
def database_status():

    connection = None
    cursor = None

    try:

        connection = get_db_connection()

        cursor = connection.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM documents"
        )

        total_documents = cursor.fetchone()[0]

        return jsonify({
            "database": "Connected",
            "total_documents": total_documents
        })

    except Exception as error:

        return jsonify({
            "database": "Disconnected",
            "error": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        debug=True,
        port=5000
    )
