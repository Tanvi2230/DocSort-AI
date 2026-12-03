
import re


IGNORED_WORDS = {
    "for", "has", "having", "in", "on", "upon",
    "successfully", "completed", "completion",
    "course", "certificate", "certification",
    "examination", "exam", "the", "this", "and",
    "from", "aws", "amazon", "web", "services",
    "google", "cloud", "nptel", "roll", "number",
    "credits", "recommended", "verify", "fundamentals",
    "object", "oriented", "programming", "database",
    "management", "systems", "system", "java", "python",
    "certified", "practitioner", "national", "programme",
    "technology", "enhanced", "learning", "training",
    "university", "institute", "department", "professor",
    "platform", "offered", "organized", "organised",
    "presented", "awarded", "issued", "date", "valid",
    "credit", "score", "grade", "marks"
}


def clean_person_name(candidate):
    if not candidate:
        return None

    candidate = re.sub(
        r"\b(?:for successfully|for completing|upon completion).*",
        "",
        candidate,
        flags=re.IGNORECASE
    )

    candidate = candidate.strip(" \t\r\n:.-,;")

    candidate = re.sub(
        r"^(?:mr|mrs|ms|miss|dr)\.?\s+",
        "",
        candidate,
        flags=re.IGNORECASE
    )

    words = candidate.split()

    if not 2 <= len(words) <= 4:
        return None

    for word in words:
        if not re.fullmatch(r"[A-Za-z][A-Za-z'’-]*", word):
            return None

        if word.lower() in IGNORED_WORDS:
            return None

    return " ".join(word.capitalize() for word in words)


def extract_person_name(text):

    if not text:
        return None

    text = text.replace("\u00a0", " ")
    text = text.replace("\r", "\n")

    patterns = [
        r"\bthis certificate is awarded to\s+([^\n,;]+)",
        r"\bthis is to certify that\s+([^\n,;]+)",
        r"\bawarded to\s+([^\n,;]+)",
        r"\bpresented to\s+([^\n,;]+)",
        r"\bissued to\s+([^\n,;]+)",
        r"\bsuccessfully completed by\s+([^\n,;]+)",
        r"\bname\s*[:\-]\s*([^\n,;]+)",
        r"\bcertifies that\s+([^\n,;]+)",
        r"\bcertify that\s+([^\n,;]+)"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            name = clean_person_name(match.group(1))

            if name:
                return name

    lines = text.splitlines()

    for line in lines:
        line = line.strip()

        if not line or re.search(r"\d", line):
            continue

        if line.isupper():
            name = clean_person_name(line)

            if name:
                return name

    for line in lines:
        line = line.strip()

        if not line or re.search(r"\d", line):
            continue

        if not 2 <= len(line.split()) <= 4:
            continue

        if line == line.upper():
            continue

        if all(
            word[0].isupper() and word[1:].islower()
            for word in line.split()
            if word
        ):
            name = clean_person_name(line)

            if name:
                return name

    return None


def extract_subject(text):

    if not text:
        return None

    text = text.replace("\u00a0", " ")
    text = text.replace("\r", "\n")

    patterns = [
        r"\b(?:course\s+title|course\s+name|subject)\s*[:\-]\s*([^\n]+)",
        r"\b(?:title\s+of\s+the\s+course)\s*[:\-]?\s*([^\n]+)",
        r"\b(?:course)\s*[:\-]\s*([^\n]+)",
        r"\b(?:successfully\s+completed|completed)\s+(?:the\s+course\s+)?(?:on|in)\s+([^\n]+)"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if not match:
            continue

        candidate = match.group(1).strip(" .:-")

        candidate = re.split(
            r"\b(?:during|from|by|with|on completion|offered by)\b",
            candidate,
            maxsplit=1,
            flags=re.IGNORECASE
        )[0].strip()

        candidate = re.sub(
            r"[^A-Za-z0-9 ]",
            " ",
            candidate
        )

        candidate = re.sub(r"\s+", " ", candidate).strip()

        if 1 <= len(candidate.split()) <= 8:
            return candidate

    return None


def extract_session(text):

    months = {
        "jan": "Jan", "january": "Jan",
        "feb": "Feb", "february": "Feb",
        "mar": "Mar", "march": "Mar",
        "apr": "Apr", "april": "Apr",
        "may": "May",
        "jun": "Jun", "june": "Jun",
        "jul": "Jul", "july": "Jul",
        "aug": "Aug", "august": "Aug",
        "sep": "Sep", "sept": "Sep", "september": "Sep",
        "oct": "Oct", "october": "Oct",
        "nov": "Nov", "november": "Nov",
        "dec": "Dec", "december": "Dec"
    }

    clean_text = text.replace("–", "-").replace("—", "-")
    clean_text = re.sub(r"\s+", " ", clean_text)

    month_pattern = (
        r"(January|February|March|April|May|June|July|August|"
        r"September|Sept|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    )

    range_pattern = (
        rf"\b{month_pattern}\s*(?:to|-)\s*"
        rf"{month_pattern}\s*,?\s*(20\d{{2}})\b"
    )

    match = re.search(range_pattern, clean_text, re.IGNORECASE)

    if match:
        start_month = months[match.group(1).lower()]
        end_month = months[match.group(2).lower()]
        year = match.group(3)

        return f"{start_month}-{end_month} {year}"

    separate_year_pattern = (
        rf"\b{month_pattern}\s+(20\d{{2}})\s*"
        rf"(?:to|-)\s*{month_pattern}\s+(20\d{{2}})\b"
    )

    match = re.search(
        separate_year_pattern,
        clean_text,
        re.IGNORECASE
    )

    if match:
        start_month = months[match.group(1).lower()]
        start_year = match.group(2)
        end_month = months[match.group(3).lower()]
        end_year = match.group(4)

        return f"{start_month} {start_year}-{end_month} {end_year}"

    session_patterns = [
        r"\b(?:academic\s+)?session\s*[:\-]?\s*(20\d{2}\s*[-/]\s*\d{2,4})\b",
        r"\b(?:academic\s+year|training\s+year|course\s+year)\s*[:\-]?\s*(20\d{2}(?:\s*[-/]\s*\d{2,4})?)\b",
        r"\b(?:session|academic\s+session|batch)\s*[:\-]?\s*(20\d{2})\b"
    ]

    for pattern in session_patterns:
        match = re.search(pattern, clean_text, re.IGNORECASE)

        if match:
            return re.sub(r"\s+", "", match.group(1))

    year_pattern = r"\b(?:year|course\s+year)\s*[:\-]\s*(20\d{2})\b"

    match = re.search(year_pattern, clean_text, re.IGNORECASE)

    if match:
        return match.group(1)

    return None


def build_document_filename(category, person_name, subject=None):

    def safe_component(value):
        return re.sub(
            r"[^A-Za-z0-9_-]+",
            "_",
            value
        ).strip("_")

    category_name = safe_component(
        category.replace(" ", "_")
    )

    person = safe_component(
        (person_name or "Unknown").replace(" ", "_")
    )

    subject_name = safe_component(
        (subject or "Unknown_Subject").replace(" ", "_")
    )

    return f"{person}_{category_name}_{subject_name}.pdf"
