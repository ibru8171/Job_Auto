"""
database.py - SQLite persistence for jobs, applications, logs
"""

import sqlite3
import os
import json
from datetime import datetime

DB_PATH = "data/jobs.db"


def get_conn():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_found TEXT,
            posted_date TEXT,
            company TEXT,
            job_title TEXT,
            location TEXT,
            source TEXT,
            job_url TEXT UNIQUE,
            recruiter_email TEXT,
            match_score INTEGER DEFAULT 0,
            status TEXT DEFAULT 'NEW',
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            date_applied TEXT,
            company TEXT,
            job_title TEXT,
            recruiter_email TEXT,
            status TEXT DEFAULT 'SENT',
            match_score INTEGER DEFAULT 0,
            source TEXT,
            job_url TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(job_id) REFERENCES jobs(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS run_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_date TEXT,
            jobs_found INTEGER DEFAULT 0,
            jobs_filtered INTEGER DEFAULT 0,
            duplicates_removed INTEGER DEFAULT 0,
            emails_found INTEGER DEFAULT 0,
            applications_sent INTEGER DEFAULT 0,
            failures INTEGER DEFAULT 0,
            details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS app_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_date TEXT,
            level TEXT,
            message TEXT,
            details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# --- Jobs ---

def upsert_job(job: dict) -> int:
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("""
            INSERT INTO jobs (date_found, posted_date, company, job_title, location,
                source, job_url, recruiter_email, match_score, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_url) DO UPDATE SET
                recruiter_email=excluded.recruiter_email,
                match_score=excluded.match_score,
                status=excluded.status,
                notes=excluded.notes
        """, (
            job.get("date_found", datetime.now().strftime("%Y-%m-%d")),
            job.get("posted_date", ""),
            job.get("company", ""),
            job.get("job_title", ""),
            job.get("location", ""),
            job.get("source", ""),
            job.get("job_url", ""),
            job.get("recruiter_email", ""),
            job.get("match_score", 0),
            job.get("status", "NEW"),
            job.get("notes", ""),
        ))
        conn.commit()
        return c.lastrowid
    finally:
        conn.close()


def update_job_status(job_url: str, status: str):
    conn = get_conn()
    conn.execute("UPDATE jobs SET status=? WHERE job_url=?", (status, job_url))
    conn.commit()
    conn.close()


def get_jobs(page=1, per_page=20, search="", status_filter="", source_filter="") -> dict:
    conn = get_conn()
    c = conn.cursor()
    conditions = []
    params = []

    if search:
        conditions.append("(company LIKE ? OR job_title LIKE ? OR location LIKE ?)")
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    if status_filter:
        conditions.append("status = ?")
        params.append(status_filter)
    if source_filter:
        conditions.append("source = ?")
        params.append(source_filter)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    count = c.execute(f"SELECT COUNT(*) FROM jobs {where}", params).fetchone()[0]
    offset = (page - 1) * per_page
    rows = c.execute(
        f"SELECT * FROM jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, offset]
    ).fetchall()
    conn.close()

    return {
        "total": count,
        "page": page,
        "per_page": per_page,
        "pages": max(1, (count + per_page - 1) // per_page),
        "jobs": [dict(r) for r in rows],
    }


def get_dashboard_stats() -> dict:
    conn = get_conn()
    c = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")

    stats = {
        "jobs_found_today": c.execute(
            "SELECT COUNT(*) FROM jobs WHERE date_found=?", (today,)
        ).fetchone()[0],
        "jobs_processed": c.execute(
            "SELECT COUNT(*) FROM jobs WHERE status NOT IN ('NEW','DUPLICATE')"
        ).fetchone()[0],
        "applications_sent": c.execute(
            "SELECT COUNT(*) FROM applications WHERE status='SENT'"
        ).fetchone()[0],
        "failed_applications": c.execute(
            "SELECT COUNT(*) FROM applications WHERE status='FAILED'"
        ).fetchone()[0],
        "duplicates_removed": c.execute(
            "SELECT COUNT(*) FROM jobs WHERE status='DUPLICATE'"
        ).fetchone()[0],
        "emails_extracted": c.execute(
            "SELECT COUNT(*) FROM jobs WHERE recruiter_email != '' AND recruiter_email IS NOT NULL"
        ).fetchone()[0],
        "jobs_by_source": {},
        "applications_by_status": {},
        "jobs_by_location": {},
    }

    for row in c.execute("SELECT source, COUNT(*) as cnt FROM jobs GROUP BY source"):
        stats["jobs_by_source"][row["source"]] = row["cnt"]

    for row in c.execute("SELECT status, COUNT(*) as cnt FROM applications GROUP BY status"):
        stats["applications_by_status"][row["status"]] = row["cnt"]

    for row in c.execute("SELECT location, COUNT(*) as cnt FROM jobs GROUP BY location ORDER BY cnt DESC LIMIT 10"):
        stats["jobs_by_location"][row["location"]] = row["cnt"]

    conn.close()
    return stats


# --- Applications ---

def add_application(app: dict) -> int:
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO applications (job_id, date_applied, company, job_title,
            recruiter_email, status, match_score, source, job_url, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        app.get("job_id"),
        app.get("date_applied", datetime.now().strftime("%Y-%m-%d")),
        app.get("company", ""),
        app.get("job_title", ""),
        app.get("recruiter_email", ""),
        app.get("status", "SENT"),
        app.get("match_score", 0),
        app.get("source", ""),
        app.get("job_url", ""),
        app.get("notes", ""),
    ))
    conn.commit()
    aid = c.lastrowid
    conn.close()
    return aid


def get_applications(page=1, per_page=20, status_filter="") -> dict:
    conn = get_conn()
    c = conn.cursor()
    conditions, params = [], []
    if status_filter:
        conditions.append("status=?")
        params.append(status_filter)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    count = c.execute(f"SELECT COUNT(*) FROM applications {where}", params).fetchone()[0]
    offset = (page - 1) * per_page
    rows = c.execute(
        f"SELECT * FROM applications {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, offset]
    ).fetchall()
    conn.close()
    return {
        "total": count, "page": page, "per_page": per_page,
        "pages": max(1, (count + per_page - 1) // per_page),
        "applications": [dict(r) for r in rows],
    }


def update_application_status(app_id: int, status: str):
    conn = get_conn()
    conn.execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
    conn.commit()
    conn.close()


def delete_application(app_id: int):
    conn = get_conn()
    conn.execute("DELETE FROM applications WHERE id=?", (app_id,))
    conn.commit()
    conn.close()


# --- Logs ---

def add_log(level: str, message: str, details: str = ""):
    conn = get_conn()
    conn.execute("""
        INSERT INTO app_logs (log_date, level, message, details)
        VALUES (?, ?, ?, ?)
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), level, message, details))
    conn.commit()
    conn.close()


def get_logs(page=1, per_page=50, level_filter="") -> dict:
    conn = get_conn()
    c = conn.cursor()
    conditions, params = [], []
    if level_filter:
        conditions.append("level=?")
        params.append(level_filter.upper())
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    count = c.execute(f"SELECT COUNT(*) FROM app_logs {where}", params).fetchone()[0]
    offset = (page - 1) * per_page
    rows = c.execute(
        f"SELECT * FROM app_logs {where} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [per_page, offset]
    ).fetchall()
    conn.close()
    return {
        "total": count, "page": page, "per_page": per_page,
        "pages": max(1, (count + per_page - 1) // per_page),
        "logs": [dict(r) for r in rows],
    }


# --- Run Summaries ---

def save_run_summary(summary: dict):
    conn = get_conn()
    conn.execute("""
        INSERT INTO run_summaries
            (run_date, jobs_found, jobs_filtered, duplicates_removed,
             emails_found, applications_sent, failures, details)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        summary.get("run_date", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        summary.get("jobs_found", 0),
        summary.get("jobs_filtered", 0),
        summary.get("duplicates_removed", 0),
        summary.get("emails_found", 0),
        summary.get("applications_sent", 0),
        summary.get("failures", 0),
        json.dumps(summary.get("details", {})),
    ))
    conn.commit()
    conn.close()


def get_latest_run_summary() -> dict:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM run_summaries ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if row:
        r = dict(row)
        try:
            r["details"] = json.loads(r.get("details") or "{}")
        except Exception:
            r["details"] = {}
        return r
    return {}
