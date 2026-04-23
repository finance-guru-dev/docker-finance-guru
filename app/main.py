"""
Finance Guru - FastAPI Main Application
"""
import os
import logging
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.staticfiles import StaticFiles

from .config import INPUT_DIR, OUTPUT_DIR, REPORTS_DIR, OPENROUTER_API_KEY, PRIVACY_MODE
from .parser import parse_csv
from .privacy import sanitize_transactions
from .analyzer import analyze_transactions
from .report import save_report, load_report, list_reports, delete_report

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("finance-guru")

# Global scan status
scan_state = {
    "running": False,
    "progress": 0,
    "message": "Ready",
    "current_file": "",
    "total_files": 0,
    "processed_files": 0,
    "errors": []
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/Shutdown Events."""
    os.makedirs(INPUT_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)
    logger.info("Finance Guru started!")
    logger.info(f"Input folder: {INPUT_DIR}")
    logger.info(f"Output folder: {OUTPUT_DIR}")
    logger.info(f"Privacy mode: {'Active' if PRIVACY_MODE else 'Inactive'}")
    logger.info(f"API Key: {'Configured' if OPENROUTER_API_KEY else 'MISSING!'}")
    yield
    logger.info("Finance Guru stopped.")


app = FastAPI(title="Finance Guru", version="1.0.0", lifespan=lifespan)


# ─── API Endpoints ────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "api_key_set": bool(OPENROUTER_API_KEY),
        "privacy_mode": PRIVACY_MODE
    }


@app.get("/api/status")
async def get_status():
    return scan_state


@app.get("/api/reports")
async def get_reports():
    return list_reports()


@app.get("/api/reports/{report_id}")
async def get_report(report_id: str):
    report = load_report(report_id)
    if not report:
        raise HTTPException(404, "Report not found")
    return report


@app.delete("/api/reports/{report_id}")
async def remove_report(report_id: str):
    success = delete_report(report_id)
    if not success:
        raise HTTPException(404, "Report not found")
    return {"message": "Report deleted"}


@app.get("/api/files")
async def list_input_files():
    """Lists all files in the input folder."""
    files = []
    if not os.path.exists(INPUT_DIR):
        return files

    for f in os.listdir(INPUT_DIR):
        filepath = os.path.join(INPUT_DIR, f)
        if os.path.isfile(filepath):
            files.append({
                "name": f,
                "size": os.path.getsize(filepath),
                "modified": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
                "is_csv": f.lower().endswith('.csv')
            })

    files.sort(key=lambda x: x["modified"], reverse=True)
    return files


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Uploads a file to the input folder."""
    if not file.filename:
        raise HTTPException(400, "No filename provided")

    # Only allow CSV files
    if not file.filename.lower().endswith('.csv'):
        raise HTTPException(400, "Only CSV files are allowed")

    filepath = os.path.join(INPUT_DIR, file.filename)
    content = await file.read()

    with open(filepath, "wb") as f:
        f.write(content)

    size = len(content)
    logger.info(f"File uploaded: {file.filename} ({size} Bytes)")

    return {
        "message": f"File '{file.filename}' uploaded successfully",
        "filename": file.filename,
        "size": size
    }


@app.delete("/api/files/{filename}")
async def delete_input_file(filename: str):
    """Deletes a file from the input folder."""
    filepath = os.path.join(INPUT_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(404, "File not found")

    os.remove(filepath)
    return {"message": f"File '{filename}' deleted"}


@app.post("/api/scan")
async def trigger_scan(background_tasks: BackgroundTasks):
    """Starts a scan of all CSV files in the input folder."""
    if scan_state["running"]:
        raise HTTPException(409, "A scan is already running")

    if not OPENROUTER_API_KEY:
        raise HTTPException(400, "OpenRouter API Key is not configured")

    csv_files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith('.csv')]
    if not csv_files:
        raise HTTPException(404, "No CSV files found in the input folder")

    background_tasks.add_task(run_scan, csv_files)
    return {"message": f"Scan started for {len(csv_files)} file(s)", "files": csv_files}


async def run_scan(csv_files: list):
    """Background task: Processes all CSV files."""
    global scan_state

    scan_state = {
        "running": True,
        "progress": 0,
        "message": "Scan started...",
        "current_file": "",
        "total_files": len(csv_files),
        "processed_files": 0,
        "errors": []
    }

    for i, filename in enumerate(csv_files):
        try:
            progress = int((i / len(csv_files)) * 100)
            scan_state.update({
                "progress": progress,
                "message": f"Processing {filename}...",
                "current_file": filename,
                "processed_files": i
            })

            filepath = os.path.join(INPUT_DIR, filename)
            logger.info(f"Processing: {filename}")

            # 1. Parse CSV
            scan_state["message"] = f"Reading {filename}..."
            transactions, headers, raw_sample = parse_csv(filepath)

            if not transactions:
                scan_state["errors"].append(f"{filename}: No transactions found")
                continue

            logger.info(f"{filename}: {len(transactions)} transactions found")

            # 2. Privacy filter
            if PRIVACY_MODE:
                scan_state["message"] = f"Cleaning sensitive data in {filename}..."
                transactions = sanitize_transactions(transactions)

            # 3. AI Analysis
            scan_state["message"] = f"AI analyzing {filename}..."
            analysis = await analyze_transactions(transactions, headers, raw_sample, filename)

            # 4. Save report
            scan_state["message"] = f"Saving report for {filename}..."
            report = save_report(analysis, filename)
            logger.info(f"Report saved: {report['id']} for {filename}")

        except Exception as e:
            error_msg = f"{filename}: {str(e)}"
            logger.error(f"Processing error: {error_msg}", exc_info=True)
            scan_state["errors"].append(error_msg)

    scan_state.update({
        "running": False,
        "progress": 100,
        "message": f"Scan completed! Processed {len(csv_files)} file(s).",
        "current_file": "",
        "processed_files": len(csv_files)
    })

    logger.info("Scan completed!")


# ─── Static Files (Frontend) ─────────────────────────────
# Must be mounted last, so API routes take precedence
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
