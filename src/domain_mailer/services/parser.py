"""Parser service for pasted lead text and CSV files with automatic column detection."""

from __future__ import annotations
import csv
import io
import re
from dataclasses import dataclass
from typing import Optional

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

def normalize_email(email: str) -> str:
    """Normalize email to lower-case and strip whitespace."""
    if not email:
        return ""
    return email.strip().lower()

def is_valid_email(email: str) -> bool:
    """Validate email format."""
    if not email:
        return False
    return bool(EMAIL_REGEX.match(normalize_email(email)))

def normalize_domain(domain: str) -> str:
    """
    Normalize raw domain input to clean lowercase domain.
    Strips whitespace, protocols (http://, https://), leading www., trailing paths/slashes/queries.
    Examples:
      'https://ExampleDomain.com/' -> 'exampledomain.com'
      'www.ExampleDomain.com' -> 'exampledomain.com'
    """
    if not domain:
        return ""
    d = domain.strip().lower()
    # Strip protocol
    if d.startswith("http://"):
        d = d[7:]
    elif d.startswith("https://"):
        d = d[8:]
    # Strip leading www.
    if d.startswith("www."):
        d = d[4:]
    # Strip path, query, hash or trailing slash
    d = re.split(r"[/\\?#]", d, maxsplit=1)[0]
    return d.strip()

def validate_price(price: int | float | str) -> tuple[bool, Optional[int], Optional[str]]:
    """
    Validate asking price (must be a positive integer in USD).
    Returns (is_valid, parsed_price, error_message).
    """
    if price is None:
        return False, None, "Asking price is required."

    if isinstance(price, str):
        clean_str = price.strip().lstrip("$").replace(",", "").strip()
        if not clean_str:
            return False, None, "Asking price is required."
        try:
            val = float(clean_str)
        except ValueError:
            return False, None, "Please enter a valid numeric price."
    else:
        val = float(price)

    if val <= 0:
        return False, None, "Asking price must be greater than 0."

    int_val = int(round(val))
    return True, int_val, None

@dataclass
class ParsedLead:
    email: str
    first_name: str = ""
    last_name: str = ""
    company: str = ""
    error: Optional[str] = None

@dataclass
class ParseResult:
    leads: list[ParsedLead]
    total_rows: int
    success_count: int
    error_count: int
    errors: list[str]

def split_full_name(full_name: str) -> tuple[str, str]:
    """Split a single string into first and last name."""
    parts = full_name.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]

def parse_pasted_leads(text: str) -> ParseResult:
    """
    Parse multiline pasted leads.
    Supports formats:
    - user@example.com
    - John Smith, user@example.com, Acme Corp
    - John, Smith, user@example.com, Acme Corp
    - Tab or comma delimited
    """
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    leads: list[ParsedLead] = []
    errors: list[str] = []

    for idx, line in enumerate(lines, start=1):
        # Determine delimiter (comma, tab, or semicolon)
        delimiter = "\t" if "\t" in line else (";" if ";" in line and "," not in line else ",")
        tokens = [t.strip() for t in line.split(delimiter)]
        
        # Check if single token is an email
        if len(tokens) == 1:
            raw_email = tokens[0]
            if is_valid_email(raw_email):
                leads.append(ParsedLead(email=normalize_email(raw_email)))
            else:
                errors.append(f"Row {idx}: Invalid email '{raw_email}'")
            continue

        # Look for the token that looks like an email
        email_idx = -1
        for i, token in enumerate(tokens):
            if is_valid_email(token):
                email_idx = i
                break

        if email_idx == -1:
            errors.append(f"Row {idx}: No valid email found in '{line}'")
            continue

        email = normalize_email(tokens[email_idx])
        other_tokens = [t for i, t in enumerate(tokens) if i != email_idx]

        first_name = ""
        last_name = ""
        company = ""

        if len(other_tokens) == 1:
            # Could be name or company
            first_name, last_name = split_full_name(other_tokens[0])
        elif len(other_tokens) == 2:
            # First token is name, second is company
            first_name, last_name = split_full_name(other_tokens[0])
            company = other_tokens[1]
        elif len(other_tokens) >= 3:
            first_name = other_tokens[0]
            last_name = other_tokens[1]
            company = ", ".join(other_tokens[2:])

        leads.append(
            ParsedLead(
                email=email,
                first_name=first_name,
                last_name=last_name,
                company=company,
            )
        )

    return ParseResult(
        leads=leads,
        total_rows=len(lines),
        success_count=len(leads),
        error_count=len(errors),
        errors=errors,
    )

HEADER_SYNONYMS = {
    "first_name": ["first_name", "firstname", "first name", "fname", "given name", "first"],
    "last_name": ["last_name", "lastname", "last name", "lname", "surname", "last"],
    "full_name": ["name", "full name", "fullname", "contact name", "contact"],
    "email": ["email", "email address", "e-mail", "mail", "email_address"],
    "company": ["company", "company name", "organization", "organisation", "business", "corp"],
}

def detect_csv_headers(headers: list[str]) -> dict[str, str]:
    """
    Attempt automatic mapping from CSV header names to lead fields.
    Returns a dict mapping lead field -> CSV header name.
    """
    mapping: dict[str, str] = {}
    normalized_to_original = {h.strip().lower(): h for h in headers if h}

    for field, synonyms in HEADER_SYNONYMS.items():
        for syn in synonyms:
            if syn in normalized_to_original:
                mapping[field] = normalized_to_original[syn]
                break

    return mapping

def parse_csv_content(csv_text: str, column_mapping: dict[str, str] | None = None) -> ParseResult:
    """Parse CSV text with optional column mapping."""
    f = io.StringIO(csv_text.strip())
    reader = csv.DictReader(f)
    if not reader.fieldnames:
        return ParseResult(leads=[], total_rows=0, success_count=0, error_count=0, errors=["Empty CSV content"])

    mapping = column_mapping or detect_csv_headers(reader.fieldnames)
    email_col = mapping.get("email")
    first_name_col = mapping.get("first_name")
    last_name_col = mapping.get("last_name")
    full_name_col = mapping.get("full_name")
    company_col = mapping.get("company")

    if not email_col:
        return ParseResult(
            leads=[],
            total_rows=0,
            success_count=0,
            error_count=1,
            errors=["No email column detected. Please map the email column."],
        )

    leads: list[ParsedLead] = []
    errors: list[str] = []
    row_count = 0

    for idx, row in enumerate(reader, start=1):
        row_count += 1
        raw_email = row.get(email_col, "")
        if not is_valid_email(raw_email):
            errors.append(f"Row {idx}: Invalid or empty email '{raw_email}'")
            continue

        email = normalize_email(raw_email)
        first_name = (row.get(first_name_col, "") if first_name_col else "").strip()
        last_name = (row.get(last_name_col, "") if last_name_col else "").strip()
        company = (row.get(company_col, "") if company_col else "").strip()

        if not first_name and full_name_col:
            raw_full = (row.get(full_name_col, "") or "").strip()
            first_name, last_name = split_full_name(raw_full)

        leads.append(
            ParsedLead(
                email=email,
                first_name=first_name,
                last_name=last_name,
                company=company,
            )
        )

    return ParseResult(
        leads=leads,
        total_rows=row_count,
        success_count=len(leads),
        error_count=len(errors),
        errors=errors,
    )
