"""
main.py - FastAPI backend for Job Auto Dashboard
Run: uvicorn main:app --reload --port 8000
"""

import os
import logging
import json
from datetime import datetime
from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database import (
    init_db, get_jobs, get_applications, get_logs,
    get_dashboard_stats, get_latest_run_summary,
    update_application_status, delete_application, add_log
)
from config import load_settings, save_settings
from job_offset import load_offsets, reset_all_offsets
from duplicate_detector import reset_seen

# ─── Logging Setup ────────────────────────────────────────────────────────────

# Create required directories BEFORE setting up file logging
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)
os.makedirs("templates", exist_ok=True)


class DBLogHandler(logging.Handler):
    def emit(self, record):
        try:
            add_log(record.levelname, record.getMessage(), "")
        except Exception:
            pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log"),
        logging.StreamHandler(),
        DBLogHandler(),
    ]
)
logger = logging.getLogger("main")

# ─── App Setup ────────────────────────────────────────────────────────────────

app = FastAPI(title="Job Auto Dashboard", version="2.0.0")
init_db()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# ─── Page Routes ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request, "page": "dashboard"})

@app.get("/jobs", response_class=HTMLResponse)
async def jobs_page(request: Request):
    return templates.TemplateResponse("jobs.html", {"request": request, "page": "jobs"})

@app.get("/applications", response_class=HTMLResponse)
async def applications_page(request: Request):
    return templates.TemplateResponse("applications.html", {"request": request, "page": "applications"})

@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request, "page": "settings"})

@app.get("/logs", response_class=HTMLResponse)
async def logs_page(request: Request):
    return templates.TemplateResponse("logs.html", {"request": request, "page": "logs"})


# ─── API Routes ───────────────────────────────────────────────────────────────

@app.get("/api/stats")
async def api_stats():
    stats = get_dashboard_stats()
    summary = get_latest_run_summary()
    return {"stats": stats, "last_run": summary}


@app.get("/api/jobs")
async def api_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=5, le=100),
    search: str = Query(""),
    status: str = Query(""),
    source: str = Query(""),
):
    return get_jobs(page=page, per_page=per_page, search=search,
                    status_filter=status, source_filter=source)


@app.get("/api/applications")
async def api_applications(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=5, le=100),
    status: str = Query(""),
):
    return get_applications(page=page, per_page=per_page, status_filter=status)


@app.put("/api/applications/{app_id}/status")
async def api_update_app_status(app_id: int, body: dict):
    status = body.get("status")
    if not status:
        raise HTTPException(400, "status required")
    update_application_status(app_id, status)
    return {"success": True}


@app.delete("/api/applications/{app_id}")
async def api_delete_application(app_id: int):
    delete_application(app_id)
    return {"success": True}


@app.post("/api/applications/{app_id}/resend")
async def api_resend_application(app_id: int):
    from database import get_conn
    conn = get_conn()
    row = conn.execute("SELECT * FROM applications WHERE id=?", (app_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Application not found")
    app = dict(row)
    settings = load_settings()
    from email_sender import send_application_email
    result = send_application_email(app, settings.get("resume_path", "resume.pdf"))
    if result["success"]:
        update_application_status(app_id, "SENT")
        add_log("INFO", f"Resent email to {app.get('company')}", result["message"])
    else:
        add_log("ERROR", f"Resend failed: {app.get('company')}", result["error"])
    return result


@app.get("/api/logs")
async def api_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=10, le=200),
    level: str = Query(""),
):
    return get_logs(page=page, per_page=per_page, level_filter=level)


@app.get("/api/settings")
async def api_get_settings():
    s = load_settings()
    # Never expose password in API
    s["smtp_password"] = "***" if s.get("smtp_password") else ""
    return s


@app.post("/api/settings")
async def api_save_settings(body: dict):
    current = load_settings()
    # Don't overwrite password if masked
    if body.get("smtp_password") == "***":
        body["smtp_password"] = current.get("smtp_password", "")
    current.update(body)
    save_settings(current)
    add_log("INFO", "Settings updated")
    return {"success": True}


@app.get("/api/offsets")
async def api_get_offsets():
    return load_offsets()


@app.post("/api/offsets/reset")
async def api_reset_offsets():
    reset_all_offsets()
    add_log("INFO", "Job offsets reset")
    return {"success": True}


@app.post("/api/duplicates/reset")
async def api_reset_duplicates():
    reset_seen()
    add_log("INFO", "Duplicate detection cache reset")
    return {"success": True}


@app.post("/api/run")
async def api_trigger_run():
    """Manually trigger a job processing run (demo with mock data)."""
    from job_processor import process_job_batch
    import threading

    def run_in_bg():
        # In real use, scrapers would provide this data
        mock_jobs = [
            {
                "company": "TechCorp Kochi",
                "job_title": ".NET Developer",
                "location": "Kochi",
                "source": "LinkedIn",
                "job_url": f"https://linkedin.com/jobs/test-{datetime.now().timestamp()}",
                "posted_date": datetime.now().strftime("%Y-%m-%d"),
                "description": "ASP.NET Core C# Angular TypeScript SQL Server REST API Azure",
                "recruiter_email": "",
            }
        ]
        process_job_batch(mock_jobs)
        logger.info("Manual run completed")

    t = threading.Thread(target=run_in_bg, daemon=True)
    t.start()
    return {"success": True, "message": "Run started in background"}


@app.get("/api/export/excel")
async def api_export_excel():
    path = "data/Applications.xlsx"
    if not os.path.exists(path):
        from database import get_applications
        apps = get_applications(per_page=10000)["applications"]
        from excel_export import export_applications
        export_applications(apps)
    if os.path.exists(path):
        return FileResponse(path, filename="Applications.xlsx",
                           media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    raise HTTPException(404, "No data to export yet")


# ─── Scheduler (APScheduler) ──────────────────────────────────────────────────

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger

    scheduler = BackgroundScheduler()

    def scheduled_run():
        logger.info("[SCHEDULER] Scheduled run triggered")
        add_log("INFO", "Scheduled run started")

    settings = load_settings()
    for time_str in settings.get("scheduler_times", ["09:00"]):
        try:
            h, m = time_str.split(":")
            scheduler.add_job(scheduled_run, CronTrigger(hour=int(h), minute=int(m)))
            logger.info(f"[SCHEDULER] Scheduled at {time_str}")
        except Exception as e:
            logger.warning(f"[SCHEDULER] Bad time format '{time_str}': {e}")

    scheduler.start()
    logger.info("[SCHEDULER] APScheduler started")

except ImportError:
    logger.warning("[SCHEDULER] APScheduler not installed, scheduler disabled")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8010"))
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=port,
        reload=True,
        reload_dirs=["."],
        reload_excludes=["data/*", "logs/*", "__pycache__/*"],
    )
