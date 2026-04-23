"""
Finance Guru - CSV Parser
Reads bank CSV files with automatic detection of encoding and delimiters.
"""
import csv
import io
import re
import chardet
from typing import Optional, List, Dict, Tuple


def detect_encoding(filepath: str) -> str:
    """Detects the encoding of a file."""
    with open(filepath, 'rb') as f:
        raw = f.read(10000)
        result = chardet.detect(raw)
        return result.get('encoding', 'utf-8') or 'utf-8'


def detect_delimiter(sample: str) -> str:
    """Detects the delimiter of a CSV file."""
    sniffer = csv.Sniffer()
    try:
        dialect = sniffer.sniff(sample, delimiters=';,\t|')
        return dialect.delimiter
    except csv.Error:
        # Count occurrences of common delimiters
        counts = {d: sample.count(d) for d in [';', ',', '\t', '|']}
        return max(counts, key=counts.get)


def clean_amount(value: str) -> Optional[float]:
    """Converts an amount string to a number (German/English format)."""
    if not value or not isinstance(value, str):
        return None

    value = value.strip()
    # Remove currency symbols and spaces
    value = re.sub(r'[€$£\s]', '', value)

    if not value:
        return None

    try:
        # German format: 1.234,56
        if ',' in value and '.' in value:
            if value.rindex(',') > value.rindex('.'):
                value = value.replace('.', '').replace(',', '.')
            else:
                value = value.replace(',', '')
        elif ',' in value:
            value = value.replace(',', '.')

        return float(value)
    except (ValueError, AttributeError):
        return None


def skip_bank_header(lines: List[str]) -> List[str]:
    """
    Skips bank-specific header lines (metadata before the actual data).
    Detects the beginning of the table data based on typical column headers.
    """
    header_keywords = [
        'buchungstag', 'buchungsdatum', 'datum', 'valuta', 'wertstellung',
        'date', 'booking', 'umsatz', 'betrag', 'amount', 'saldo',
        'verwendungszweck', 'beschreibung', 'empfänger', 'auftraggeber',
        'description', 'recipient', 'sender'
    ]

    for i, line in enumerate(lines):
        line_lower = line.lower()
        matches = sum(1 for kw in header_keywords if kw in line_lower)
        if matches >= 2:
            return lines[i:]

    return lines


def parse_csv(filepath: str) -> Tuple[List[Dict], List[str], str]:
    """
    Reads a CSV file and returns transactions, headers, and raw content.

    Returns:
        tuple: (transactions, headers, raw_sample)
            - transactions: List of dicts with all columns
            - headers: List of column headers
            - raw_sample: Raw text of the first lines for AI analysis
    """
    encoding = detect_encoding(filepath)

    with open(filepath, 'r', encoding=encoding, errors='replace') as f:
        raw_content = f.read()

    # Detect delimiter
    lines = raw_content.strip().split('\n')
    if not lines:
        return [], [], ""

    # Skip bank header
    data_lines = skip_bank_header(lines)
    if not data_lines:
        return [], [], ""

    delimiter = detect_delimiter('\n'.join(data_lines[:5]))

    # Parse CSV
    reader = csv.DictReader(io.StringIO('\n'.join(data_lines)), delimiter=delimiter)
    headers = reader.fieldnames or []

    transactions = []
    for row in reader:
        # Skip empty rows
        if all(not v or not v.strip() for v in row.values()):
            continue
        # Create cleaned dict
        clean_row = {k.strip(): (v.strip() if v else '') for k, v in row.items() if k}
        transactions.append(clean_row)

    # Raw text sample for AI (Header + first 5 rows)
    raw_sample = '\n'.join(data_lines[:6])

    return transactions, [h.strip() for h in headers if h], raw_sample
