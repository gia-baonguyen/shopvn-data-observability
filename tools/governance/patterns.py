"""
============================================================
PII Detection Patterns — Regex + Column Name Heuristics
============================================================
3 detectors:
  1. REGEX_PATTERNS  — match value content (sample N rows từ DB)
  2. COLUMN_NAME_PATTERNS — match column NAME (không cần data)
  3. SEMANTIC_HINTS — match từ `semantic` hoặc `description` trong contract

Mỗi pattern map → suggested_classification.
============================================================
"""

import re
from dataclasses import dataclass
from typing import List, Optional


# ============================================================
# Type definitions
# ============================================================

@dataclass
class PIIMatch:
    """Kết quả 1 lần match — column nào, level gì, ai detect."""
    column: str
    table: str
    classification: str       # public | internal | confidential | restricted
    detector: str             # regex | column_name | semantic
    pattern_name: str         # vd: "vn_phone", "email_in_value"
    confidence: float         # 0.0-1.0
    sample_value: Optional[str] = None


# ============================================================
# 1. REGEX_PATTERNS — value content detection
# ============================================================
# Mỗi entry: (name, compiled regex, classification, confidence)
# Run trên sample 100 rows; > 30% rows match → flag column.

REGEX_PATTERNS = [
    # Email — RFC 5322 simplified
    ("email", re.compile(r"^[\w\.\-+]+@[\w\-]+\.[\w\-\.]+$"), "confidential", 0.95),

    # VN phone — +84..., 84..., 0xxx... 10-11 chữ số
    ("vn_phone", re.compile(r"^(\+84|84|0)\d{9,10}$"), "confidential", 0.92),

    # International phone — E.164
    ("intl_phone", re.compile(r"^\+\d{7,15}$"), "confidential", 0.80),

    # CCCD/CMND VN — 12 chữ số (CCCD) hoặc 9 chữ số (CMND cũ)
    ("vn_national_id", re.compile(r"^\d{9}$|^\d{12}$"), "restricted", 0.75),

    # Credit card — Luhn-able (16 chữ số có thể có dấu cách/gạch)
    ("credit_card", re.compile(r"^[\d\s\-]{13,19}$"), "restricted", 0.65),

    # IBAN — quốc tế
    ("iban", re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{1,30}$"), "restricted", 0.90),

    # IPv4 — có thể là PII (tracking)
    ("ipv4", re.compile(r"^(\d{1,3}\.){3}\d{1,3}$"), "confidential", 0.70),

    # Vietnamese passport — letter + 7 digits (vd: B1234567)
    ("vn_passport", re.compile(r"^[A-Z]\d{7}$"), "restricted", 0.85),

    # Date of birth — YYYY-MM-DD trước hôm nay 18-100 năm
    # Lưu ý: chỉ là gợi ý — date có thể là field bất kỳ
    ("dob_format", re.compile(r"^(19\d{2}|20[01]\d)-\d{2}-\d{2}$"), "restricted", 0.40),
]


# ============================================================
# 2. COLUMN_NAME_PATTERNS — column name heuristics
# ============================================================
# Khi column name khớp keyword → suggest classification.
# Lưu ý: case-insensitive, partial match ('user_email' khớp 'email').

COLUMN_NAME_PATTERNS = [
    # Restricted (regulated PII)
    ("dob",          "restricted",   0.95, ["dob", "birth_date", "birthdate", "date_of_birth"]),
    ("national_id",  "restricted",   0.95, ["cccd", "cmnd", "ssn", "national_id", "id_number"]),
    ("passport",     "restricted",   0.95, ["passport", "passport_no", "passport_number"]),
    ("credit_card",  "restricted",   0.98, ["credit_card", "card_number", "ccn", "cc_number"]),
    ("bank_account", "restricted",   0.90, ["bank_account", "account_number", "iban", "swift"]),
    ("salary",       "restricted",   0.85, ["salary", "income", "wage"]),

    # Confidential (PII cơ bản)
    ("email",        "confidential", 0.95, ["email", "e_mail", "user_email", "contact_email"]),
    ("phone",        "confidential", 0.93, ["phone", "mobile", "tel", "phone_number", "contact_number"]),
    ("name",         "confidential", 0.85, ["full_name", "first_name", "last_name", "user_name", "display_name"]),
    ("address",      "confidential", 0.85, ["address", "street", "city", "postal_code", "zip"]),
    ("ip",           "confidential", 0.75, ["ip", "ip_address", "client_ip", "remote_addr"]),
    ("device",       "confidential", 0.60, ["device_id", "uuid", "fingerprint", "imei"]),
    ("gender",       "confidential", 0.70, ["gender", "sex"]),
    ("age",          "confidential", 0.70, ["age"]),  # có thể derive DOB

    # Internal (không PII nhưng nhạy cảm operational)
    ("auth",         "internal",     0.85, ["password", "secret", "api_key", "token", "session_id"]),
    # NOTE: "password" thực ra phải HASH, không bao giờ lưu plaintext.
    # Nếu detect thấy password column có giá trị non-hash → critical alert.
]


# ============================================================
# 3. SEMANTIC_HINTS — match từ semantic/description text
# ============================================================
# Đọc field "semantic" hoặc "description" trong contract YAML.

SEMANTIC_HINTS = [
    # (substring trong semantic/description, classification, confidence)
    ("RFC 5322",                 "confidential", 0.95),    # email
    ("E.164",                    "confidential", 0.90),    # phone
    ("ISO 3166",                 "public",       0.95),    # country code
    ("VND currency",             "internal",     0.85),    # money (internal vs public tùy company)
    ("PII",                      "confidential", 0.99),    # explicit PII tag
    ("nhạy cảm",                 "restricted",   0.95),    # VN: sensitive
    ("personally identifiable",  "confidential", 0.99),
    ("GDPR",                     "confidential", 0.95),
    ("BVDLCN",                   "confidential", 0.95),    # VN data protection law
]


# ============================================================
# Helpers
# ============================================================

def classify_by_column_name(column: str) -> List[tuple]:
    """Match column name → list (pattern_name, classification, confidence).

    Returns danh sách match (có thể nhiều — vd "user_email_address" match email + address).
    """
    col_lower = column.lower()
    matches = []
    for pattern_name, classif, conf, keywords in COLUMN_NAME_PATTERNS:
        for kw in keywords:
            if kw in col_lower:
                matches.append((pattern_name, classif, conf))
                break  # 1 match per pattern là đủ
    return matches


def classify_by_value(value: str) -> List[tuple]:
    """Match 1 value chuỗi → list (pattern_name, classification, confidence)."""
    if not value or not isinstance(value, str):
        return []
    matches = []
    for pattern_name, regex, classif, conf in REGEX_PATTERNS:
        if regex.match(value):
            matches.append((pattern_name, classif, conf))
    return matches


def classify_by_semantic(semantic_text: str) -> List[tuple]:
    """Match semantic/description text → list."""
    if not semantic_text:
        return []
    matches = []
    text_lower = semantic_text.lower()
    for hint, classif, conf in SEMANTIC_HINTS:
        if hint.lower() in text_lower:
            matches.append((hint, classif, conf))
    return matches


def max_classification(classifications: List[str]) -> str:
    """Lấy classification CAO NHẤT trong list — restricted > confidential > internal > public."""
    order = {"public": 0, "internal": 1, "confidential": 2, "restricted": 3}
    if not classifications:
        return "internal"
    return max(classifications, key=lambda c: order.get(c, 0))


def aggregate_matches(matches: List[PIIMatch]) -> dict:
    """Aggregate nhiều PIIMatch trên cùng column → 1 final verdict.

    Returns: {
        "classification": str,        # max level từ tất cả detectors
        "detectors_used": List[str],  # ["regex", "column_name"]
        "confidence": float,          # weighted avg
        "patterns_matched": List[str]
    }
    """
    if not matches:
        return {"classification": "internal", "detectors_used": [], "confidence": 0.0, "patterns_matched": []}

    classifs = [m.classification for m in matches]
    final_classif = max_classification(classifs)

    confidences = [m.confidence for m in matches if m.classification == final_classif]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

    return {
        "classification": final_classif,
        "detectors_used": sorted(set(m.detector for m in matches)),
        "confidence": round(avg_conf, 3),
        "patterns_matched": sorted(set(m.pattern_name for m in matches)),
    }
