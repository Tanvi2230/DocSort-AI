# DocSort AI – AI-Based Smart Document Organizer

## Overview

DocSort AI is a web-based document management system that automatically classifies, organizes, and manages PDF documents using Machine Learning.

The system extracts readable text from uploaded PDFs, predicts their category, generates meaningful filenames, and stores documents in organized folders. It also provides a dashboard and search functionality to make document management easier.

## Features

- **PDF Upload:** Upload individual PDF documents.
- **Automatic Classification:** Classifies documents using Machine Learning.
- **Multiple Categories:** AWS, Google Cloud, NPTEL, and Major Project Reports.
- **Needs Review:** Low-confidence predictions are sent for manual review.
- **Smart File Renaming:** Generates meaningful filenames using extracted document information.
- **Automatic Organization:** Stores documents in category-wise folders.
- **Document Dashboard:** Displays document statistics and categories.
- **Search Functionality:** Helps locate stored documents.
- **Duplicate Detection:** Uses SHA-256 hashing to identify exact duplicate files.
- **Database Integration:** Stores document metadata in MySQL.

## Tech Stack

| Component | Technology |
|---|---|
| Frontend | React.js, HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Machine Learning | Scikit-learn |
| Classification | TF-IDF, Multinomial Naive Bayes |
| PDF Processing | PyPDF2 |
| Database | MySQL |
| Data Processing | Pandas |

## Machine Learning Approach

DocSort AI uses a text classification pipeline:

1. Extract readable text from PDF files using PyPDF2.
2. Convert text into numerical features using TF-IDF.
3. Predict document categories using Multinomial Naive Bayes.
4. Check prediction confidence.
5. Send low-confidence documents to the Needs Review category.

## Project Structure

```text
DocSort-AI/
│
├── ai_service/
│   ├── app.py
│   ├── dataset.csv
│   ├── docsort_model.pkl
│   ├── filename_utils.py
│   └── train_model.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── storage/
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Tanvi2230/DocSort-AI.git
cd DocSort-AI
```

### 2. Backend Setup

Create and activate a Python virtual environment, then install the required backend dependencies.

```bash
python -m venv venv
```

Install the dependencies required by the backend and configure your MySQL database and environment variables.

Run the Flask server:

```bash
python ai_service/app.py
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite in your browser.

## Future Scope

- OCR support for scanned documents.
- Improved classification using larger and more diverse datasets.
- Advanced document analytics.
- Enhanced cloud storage integration.

## Author

**Tanvi Shrivastava**

GitHub: [Tanvi2230](https://github.com/Tanvi2230)

Project Repository: [DocSort-AI](https://github.com/Tanvi2230/DocSort-AI)
