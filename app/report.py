"""
Finance Guru - Report Module
Saves, loads, and manages analysis reports as JSON files.
"""
import json
import os
import uuid
from datetime import datetime

from .config import REPORTS_DIR


def ensure_reports_dir():
    """Ensures that the reports directory exists."""
    os.makedirs(REPORTS_DIR, exist_ok=True)


def save_report(analysis: dict, filename: str) -> dict:
    """Saves an analysis report as a JSON file."""
    ensure_reports_dir()

    report_id = str(uuid.uuid4())[:8]
    now = datetime.now()

    report = {
        "id": report_id,
        "filename": filename,
        "created_at": now.isoformat(),
        "created_at_display": now.strftime("%d.%m.%Y %H:%M"),
        **analysis
    }

    report_path = os.path.join(REPORTS_DIR, f"{report_id}.json")
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    return report


def load_report(report_id: str) -> dict | None:
    """Loads a single report."""
    report_path = os.path.join(REPORTS_DIR, f"{report_id}.json")
    if not os.path.exists(report_path):
        return None

    with open(report_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def list_reports() -> list[dict]:
    """Lists all reports with metadata (without full transaction lists)."""
    ensure_reports_dir()
    reports = []

    for fname in os.listdir(REPORTS_DIR):
        if not fname.endswith('.json'):
            continue

        filepath = os.path.join(REPORTS_DIR, fname)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                report = json.load(f)

            # Return only metadata (no transactions for the list)
            reports.append({
                "id": report.get("id", fname.replace('.json', '')),
                "filename": report.get("filename", "Unknown"),
                "created_at": report.get("created_at", ""),
                "created_at_display": report.get("created_at_display", ""),
                "summary": report.get("summary", {}),
                "categories": report.get("categories", {}),
                "financial_health": report.get("insights", {}).get("financial_health", "")
            })
        except (json.JSONDecodeError, IOError):
            continue

    # Sort by creation date (newest first)
    reports.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return reports


def delete_report(report_id: str) -> bool:
    """Deletes a report."""
    report_path = os.path.join(REPORTS_DIR, f"{report_id}.json")
    if os.path.exists(report_path):
        os.remove(report_path)
        return True
    return False
