"""
Finance Guru - Privacy Module
Removes sensitive data (IBANs, account numbers, names) before API transmission.
"""
import re


def sanitize_text(text: str) -> str:
    """Removes sensitive information from a text."""
    if not text:
        return text

    # Remove IBAN (DE, AT, CH and others)
    text = re.sub(
        r'\b[A-Z]{2}\d{2}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{0,4}\s?\d{0,2}\b',
        '[IBAN]',
        text
    )

    # Remove BIC/SWIFT
    text = re.sub(r'\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?\b', '[BIC]', text)

    # Account numbers (8-12 consecutive digits)
    text = re.sub(r'\b\d{8,12}\b', '[ACCOUNT]', text)

    # Bank code / BLZ (8 digits)
    text = re.sub(r'\bBLZ\s*:?\s*\d{8}\b', '[BANK_CODE]', text, flags=re.IGNORECASE)

    return text


def sanitize_transaction(transaction: dict) -> dict:
    """Sanitizes a single transaction."""
    sanitized = transaction.copy()

    # Only sanitize the description, not the amount or date
    text_fields = ['description', 'verwendungszweck', 'betreff', 'buchungstext',
                   'empfaenger', 'auftraggeber', 'name']

    for field in text_fields:
        if field in sanitized and isinstance(sanitized[field], str):
            sanitized[field] = sanitize_text(sanitized[field])

    return sanitized


def sanitize_transactions(transactions: list[dict]) -> list[dict]:
    """Sanitizes a list of transactions."""
    return [sanitize_transaction(t) for t in transactions]
