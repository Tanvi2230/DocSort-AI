from pathlib import Path
import mysql.connector
from dotenv import load_dotenv
import os

# Load .env from main project folder
BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

load_dotenv(PROJECT_DIR / ".env")

try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )

    if connection.is_connected():
        print("MySQL connected successfully!")
        print("Database: docsort_ai")

    connection.close()

except mysql.connector.Error as error:
    print("MySQL connection failed:", error)