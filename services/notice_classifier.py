
import re
from datetime import datetime


# --------------------------------------------------
# NOTICE CATEGORY KEYWORDS
# --------------------------------------------------

CATEGORY_KEYWORDS = {
    "Examination": [
        "examination", "exam", "semester exam",
        "mid examination", "mid exam", "hall ticket",
        "internal marks", "external exam",
        "supplementary", "practical exam",
        "theory exam", "time table", "timetable"
    ],

    "Fee Notification": [
        "fee payment", "tuition fee", "exam fee",
        "fee due", "fee deadline", "payment",
        "remittance", "late fee", "dues",
        "scholarship fee"
    ],

    "Assignment": [
        "assignment", "submission", "submit",
        "record work", "lab record", "coursework",
        "project submission", "internal assessment",
        "last date for submission"
    ],

    "Academic Calendar": [
        "academic calendar", "semester calendar",
        "commencement of classes", "working days",
        "semester commencement", "semester end",
        "vacation", "holidays", "reopening",
        "class work"
    ],

    "College Event": [
        "workshop", "seminar", "hackathon",
        "symposium", "fest", "technical event",
        "cultural event", "guest lecture",
        "conference", "registration"
    ]
}


# --------------------------------------------------
# PRIORITY KEYWORDS
# --------------------------------------------------

HIGH_PRIORITY_KEYWORDS = [
    "urgent",
    "immediately",
    "last date",
    "deadline",
    "without fail",
    "mandatory",
    "final date",
    "strictly"
]

MEDIUM_PRIORITY_KEYWORDS = [
    "important",
    "reminder",
    "notice",
    "notification",
    "schedule",
    "register"
]


# --------------------------------------------------
# DATE EXTRACTION
# --------------------------------------------------

DATE_PATTERNS = [
    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    r"\b\d{4}-\d{1,2}-\d{1,2}\b",
    r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b"
]


def extract_dates(text):

    found_dates = []

    for pattern in DATE_PATTERNS:

        matches = re.findall(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        for match in matches:

            if match not in found_dates:
                found_dates.append(match)

    return found_dates


# --------------------------------------------------
# CATEGORY CLASSIFICATION
# --------------------------------------------------

def classify_category(text):

    cleaned_text = text.lower()

    scores = {}

    for category, keywords in CATEGORY_KEYWORDS.items():

        score = 0

        for keyword in keywords:

            count = cleaned_text.count(keyword.lower())

            score += count

        scores[category] = score

    best_category = max(
        scores,
        key=scores.get
    )

    best_score = scores[best_category]

    if best_score == 0:

        return "General Notice", 0, scores

    return best_category, best_score, scores


# --------------------------------------------------
# PRIORITY CLASSIFICATION
# --------------------------------------------------

def classify_priority(text):

    cleaned_text = text.lower()

    if any(
        keyword in cleaned_text
        for keyword in HIGH_PRIORITY_KEYWORDS
    ):

        return "High"

    if any(
        keyword in cleaned_text
        for keyword in MEDIUM_PRIORITY_KEYWORDS
    ):

        return "Medium"

    return "Normal"


# --------------------------------------------------
# MAIN NOTICE ANALYSIS
# --------------------------------------------------

def analyze_notice(text):

    if not text or not text.strip():

        return {
            "category": "General Notice",
            "priority": "Normal",
            "dates": [],
            "keyword_score": 0,
            "category_scores": {},
            "summary": "No readable text was found.",
            "method": "Rule-based classification"
        }

    category, score, scores = classify_category(text)

    priority = classify_priority(text)

    dates = extract_dates(text)

    # Create a readable preview
    cleaned_text = " ".join(text.split())

    summary = cleaned_text[:500]

    if len(cleaned_text) > 500:
        summary += "..."

    return {
        "category": category,
        "priority": priority,
        "dates": dates,
        "keyword_score": score,
        "category_scores": scores,
        "summary": summary,
        "method": "Rule-based classification"
    }
