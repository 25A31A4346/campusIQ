
import streamlit as st
import sqlite3
import hashlib
import re
import io
from datetime import datetime, date
from pathlib import Path

import pandas as pd
import pymupdf
import pytesseract

from PIL import Image


# ==================================================
# CAMPUSIQ 2.0 - CONFIGURATION
# ==================================================

APP_NAME = "CampusIQ"
DB_PATH = Path(__file__).parent / "database" / "campusiq.db"

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="CampusIQ | Academic Intelligence",
    page_icon="🎓",
    layout="wide"
)


# ==================================================
# DATABASE
# ==================================================

def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                file_hash TEXT UNIQUE NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                dates TEXT,
                extracted_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)


initialize_database()


# ==================================================
# NOTICE CLASSIFICATION
# ==================================================

KEYWORDS = {
    "Examination": [
        "examination", "exam", "hall ticket",
        "semester exam", "mid exam", "timetable",
        "time table", "practical exam", "results"
    ],
    "Fee Notification": [
        "fee payment", "tuition fee", "exam fee",
        "fee due", "late fee", "payment deadline",
        "fee notification"
    ],
    "Assignment": [
        "assignment", "submission", "submit",
        "lab record", "project submission",
        "coursework", "internal assessment"
    ],
    "Academic Calendar": [
        "academic calendar", "semester commencement",
        "working days", "vacation", "reopening",
        "class work", "holidays"
    ],
    "College Event": [
        "workshop", "seminar", "hackathon",
        "symposium", "technical event",
        "cultural event", "guest lecture"
    ]
}

HIGH_WORDS = [
    "urgent", "immediately", "last date",
    "deadline", "without fail", "mandatory",
    "final date", "strictly"
]

MEDIUM_WORDS = [
    "important", "reminder", "registration",
    "register", "notification"
]


def classify_notice(text):
    content = text.lower()

    scores = {}

    for category, words in KEYWORDS.items():
        scores[category] = sum(
            content.count(word) for word in words
        )

    category = max(scores, key=scores.get)

    if scores[category] == 0:
        category = "General Notice"

    if any(word in content for word in HIGH_WORDS):
        priority = "High"
    elif any(word in content for word in MEDIUM_WORDS):
        priority = "Medium"
    else:
        priority = "Normal"

    return category, priority, scores


# ==================================================
# DATE EXTRACTION
# ==================================================

DATE_PATTERNS = [
    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    r"\b\d{4}-\d{1,2}-\d{1,2}\b",
    r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b"
]


def extract_dates(text):
    found = []

    for pattern in DATE_PATTERNS:
        matches = re.findall(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        for item in matches:
            if item not in found:
                found.append(item)

    return found


# ==================================================
# PDF EXTRACTION AND OCR
# ==================================================

def extract_pdf(pdf_bytes):
    document = pymupdf.open(
        stream=pdf_bytes,
        filetype="pdf"
    )

    page_results = []
    complete_text = []

    for index, page in enumerate(document):

        text = page.get_text("text").strip()
        ocr_used = False

        # OCR scanned pages or pages with no selectable text
        if len(text) < 20:
            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(2, 2),
                alpha=False
            )

            image = Image.frombytes(
                "RGB",
                [pix.width, pix.height],
                pix.samples
            )

            text = pytesseract.image_to_string(
                image,
                lang="eng"
            ).strip()

            ocr_used = True

        page_results.append({
            "page": index + 1,
            "text": text,
            "ocr": ocr_used
        })

        complete_text.append(text)

    document.close()

    return page_results, "\n\n".join(complete_text)


# ==================================================
# DATABASE OPERATIONS
# ==================================================

def save_notice(filename, pdf_bytes, text):
    file_hash = hashlib.sha256(pdf_bytes).hexdigest()

    category, priority, scores = classify_notice(text)
    dates = extract_dates(text)

    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO notices
            (filename, file_hash, category, priority,
             dates, extracted_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            filename,
            file_hash,
            category,
            priority,
            ", ".join(dates),
            text,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        saved = cursor.rowcount > 0

    return saved, category, priority, dates, scores


def load_notices():
    with get_connection() as conn:
        return pd.read_sql_query("""
            SELECT id, filename, category, priority,
                   dates, created_at, extracted_text
            FROM notices
            ORDER BY id DESC
        """, conn)


def delete_notice(notice_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM notices WHERE id = ?",
            (notice_id,)
        )


# ==================================================
# SMART QUESTION ANSWERING
# ==================================================

def answer_question(question, document_text):
    question_words = {
        word.lower()
        for word in re.findall(r"\b[a-zA-Z]{3,}\b", question)
    }

    sentences = re.split(
        r"(?<=[.!?])\s+|\n+",
        document_text
    )

    scored = []

    for sentence in sentences:
        words = {
            word.lower()
            for word in re.findall(
                r"\b[a-zA-Z]{3,}\b",
                sentence
            )
        }

        score = len(question_words.intersection(words))

        if score > 0:
            scored.append((score, sentence.strip()))

    scored.sort(key=lambda item: item[0], reverse=True)

    if not scored:
        return (
            "I could not find a matching answer in this document. "
            "Try using different keywords."
        )

    return "\n\n".join(
        sentence for score, sentence in scored[:5]
    )


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

st.sidebar.title("🎓 CampusIQ")
st.sidebar.caption("The Intelligent Academic Companion")
st.sidebar.divider()

page = st.sidebar.radio(
    "Navigate",
    [
        "Dashboard",
        "Upload & Analyse",
        "Notice Library",
        "Deadline Tracker",
        "Smart Search",
        "Ask CampusIQ"
    ]
)

st.sidebar.divider()
st.sidebar.caption("CampusIQ 2.0 | MVP")


# ==================================================
# LOAD DATA
# ==================================================

data = load_notices()


# ==================================================
# DASHBOARD
# ==================================================

if page == "Dashboard":

    st.title("🎓 CampusIQ Dashboard")

    st.write(
        "Your college documents, deadlines and notices "
        "in one intelligent workspace."
    )

    total = len(data)

    high = (
        int((data["priority"] == "High").sum())
        if total else 0
    )

    documents_with_dates = (
        int((data["dates"].fillna("") != "").sum())
        if total else 0
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Documents Processed", total)
    c2.metric("High Priority Notices", high)
    c3.metric("Documents With Dates", documents_with_dates)

    st.divider()

    st.subheader("Recent Academic Documents")

    if data.empty:
        st.info(
            "Your dashboard is empty. Upload your first "
            "college PDF to get started."
        )
    else:
        st.dataframe(
            data[
                [
                    "filename",
                    "category",
                    "priority",
                    "dates",
                    "created_at"
                ]
            ].head(10),
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Notice Categories")

        category_counts = (
            data["category"]
            .value_counts()
            .rename_axis("Category")
            .reset_index(name="Documents")
        )

        st.bar_chart(
            category_counts,
            x="Category",
            y="Documents"
        )

    st.divider()

    st.caption(
        "CampusIQ | Turning College Information into Intelligent Actions"
    )


# ==================================================
# UPLOAD AND ANALYSE
# ==================================================

elif page == "Upload & Analyse":

    st.title("📄 Document Intelligence")

    st.write(
        "Upload a college circular, syllabus, examination "
        "notice or academic PDF."
    )

    uploaded = st.file_uploader(
        "Choose a PDF",
        type=["pdf"]
    )

    if uploaded:

        st.success(
            f"Selected: {uploaded.name}"
        )

        if st.button(
            "🚀 Analyse Document",
            type="primary"
        ):

            try:
                with st.spinner(
                    "Extracting text and analysing document..."
                ):

                    pdf_bytes = uploaded.getvalue()

                    pages, full_text = extract_pdf(pdf_bytes)

                    if not full_text.strip():
                        st.error(
                            "No readable text found in this PDF."
                        )
                        st.stop()

                    saved, category, priority, dates, scores = (
                        save_notice(
                            uploaded.name,
                            pdf_bytes,
                            full_text
                        )
                    )

                if saved:
                    st.success(
                        "Document analysed and saved successfully!"
                    )
                else:
                    st.info(
                        "This document already exists in your library. "
                        "Its previous copy was retained."
                    )

                st.divider()

                st.subheader("Analysis Results")

                a, b, c = st.columns(3)

                a.metric("Pages", len(pages))
                b.metric("Category", category)
                c.metric("Priority", priority)

                st.subheader("📅 Detected Dates")

                if dates:
                    for item in dates:
                        st.write("📌", item)
                else:
                    st.info("No dates detected.")

                ocr_count = sum(
                    1 for item in pages if item["ocr"]
                )

                st.write(
                    f"OCR used on {ocr_count} of {len(pages)} pages."
                )

                st.subheader("Classification Scores")

                score_data = pd.DataFrame(
                    list(scores.items()),
                    columns=["Category", "Matches"]
                )

                st.bar_chart(
                    score_data,
                    x="Category",
                    y="Matches"
                )

                with st.expander("View extracted text"):

                    for item in pages:
                        st.markdown(
                            f"**Page {item['page']}** "
                            f"({'OCR' if item['ocr'] else 'Text extraction'})"
                        )

                        st.text(item["text"])

                st.download_button(
                    "Download Extracted Text",
                    data=full_text,
                    file_name="campusiq_extracted_text.txt",
                    mime="text/plain"
                )

            except Exception as error:
                st.error(
                    f"Processing failed: {error}"
                )

                st.info(
                    "Check that Tesseract is installed and "
                    "its English language data is available."
                )


# ==================================================
# NOTICE LIBRARY
# ==================================================

elif page == "Notice Library":

    st.title("📚 Academic Notice Library")

    data = load_notices()

    if data.empty:

        st.info(
            "No documents stored yet. Upload a PDF first."
        )

    else:

        search = st.text_input(
            "Search document names or categories"
        )

        categories = ["All"] + sorted(
            data["category"].unique().tolist()
        )

        selected = st.selectbox(
            "Filter category",
            categories
        )

        filtered = data.copy()

        if search:
            filtered = filtered[
                filtered["filename"].str.contains(
                    search,
                    case=False,
                    na=False
                )
                |
                filtered["category"].str.contains(
                    search,
                    case=False,
                    na=False
                )
            ]

        if selected != "All":
            filtered = filtered[
                filtered["category"] == selected
            ]

        st.dataframe(
            filtered[
                [
                    "filename",
                    "category",
                    "priority",
                    "dates",
                    "created_at"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        if not filtered.empty:

            selected_id = st.selectbox(
                "Open a document",
                filtered["id"].tolist(),
                format_func=lambda x: filtered.loc[
                    filtered["id"] == x,
                    "filename"
                ].iloc[0]
            )

            notice = data[data["id"] == selected_id].iloc[0]

            st.subheader(notice["filename"])

            st.write("Category:", notice["category"])
            st.write("Priority:", notice["priority"])
            st.write("Dates:", notice["dates"] or "None")

            st.text_area(
                "Extracted document text",
                notice["extracted_text"],
                height=300
            )

            if st.button("Delete this document"):
                delete_notice(int(selected_id))
                st.success("Document deleted.")
                st.rerun()


# ==================================================
# DEADLINE TRACKER
# ==================================================

elif page == "Deadline Tracker":

    st.title("📅 Academic Deadline Tracker")

    data = load_notices()

    if data.empty:
        st.info("Upload academic documents to detect dates.")
    else:

        rows = []

        for _, notice in data.iterrows():

            for detected_date in str(notice["dates"]).split(","):

                detected_date = detected_date.strip()

                if detected_date:
                    rows.append({
                        "Document": notice["filename"],
                        "Category": notice["category"],
                        "Detected Date": detected_date,
                        "Priority": notice["priority"]
                    })

        if rows:
            deadline_df = pd.DataFrame(rows)

            st.warning(
                "Dates are extracted from document text. "
                "Verify their meaning and year before relying on them."
            )

            st.dataframe(
                deadline_df,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download Deadline List",
                data=deadline_df.to_csv(index=False),
                file_name="campusiq_deadlines.csv",
                mime="text/csv"
            )

        else:
            st.info("No dates found in your stored documents.")


# ==================================================
# SMART SEARCH
# ==================================================

elif page == "Smart Search":

    st.title("🔍 Smart Academic Search")

    query = st.text_input(
        "Search across your academic documents",
        placeholder="Example: examination fee last date"
    )

    data = load_notices()

    if query:

        terms = [
            word.lower()
            for word in query.split()
            if len(word) > 1
        ]

        results = []

        for _, notice in data.iterrows():

            searchable = (
                notice["filename"] + " " +
                notice["category"] + " " +
                notice["extracted_text"]
            ).lower()

            score = sum(
                searchable.count(term)
                for term in terms
            )

            if score > 0:
                results.append((score, notice))

        results.sort(
            key=lambda item: item[0],
            reverse=True
        )

        if results:

            st.success(
                f"Found {len(results)} matching documents."
            )

            for score, notice in results:

                with st.expander(
                    f"{notice['filename']} | Relevance: {score}"
                ):

                    st.write(
                        "Category:",
                        notice["category"]
                    )

                    st.write(
                        "Priority:",
                        notice["priority"]
                    )

                    st.write(
                        notice["extracted_text"][:2500]
                    )

        else:
            st.warning("No matching documents found.")


# ==================================================
# ASK CAMPUSIQ
# ==================================================

elif page == "Ask CampusIQ":

    st.title("💬 Ask CampusIQ")

    st.write(
        "Ask questions about your uploaded academic documents."
    )

    data = load_notices()

    if data.empty:

        st.info(
            "Upload at least one PDF before asking questions."
        )

    else:

        selected_id = st.selectbox(
            "Select an academic document",
            data["id"].tolist(),
            format_func=lambda x: data.loc[
                data["id"] == x,
                "filename"
            ].iloc[0]
        )

        selected_notice = data[
            data["id"] == selected_id
        ].iloc[0]

        question = st.text_input(
            "Your question",
            placeholder="Example: What is the examination date?"
        )

        if st.button("Ask CampusIQ", type="primary"):

            if question.strip():

                answer = answer_question(
                    question,
                    selected_notice["extracted_text"]
                )

                st.subheader("CampusIQ Answer")

                st.info(answer)

                st.caption(
                    "Answers are matched from extracted document text. "
                    "Please verify important academic information "
                    "against the original document."
                )

            else:

                st.warning("Please enter a question.")


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "CampusIQ 2.0 | Built with Python, Streamlit, "
    "SQLite, PyMuPDF and Tesseract OCR."
)
