"""
job_processor.py - Core job processing pipeline
"""

import logging
import re
from datetime import datetime, timedelta

from config import load_settings
from database import (
    upsert_job, add_application, save_run_summary,
    update_job_status, add_log, get_dashboard_stats
)
from duplicate_detector import is_duplicate, mark_seen
from skill_matcher import extract_skills_from_resume, score_job
from email_sender import send_application_email
from job_offset import get_offset, advance_offset
from excel_export import export_applications

logger = logging.getLogger("job_processor")


def is_within_days(posted_date_str: str, days: int = 5) -> bool:
    """Check if a posted date is within the last N days."""
    if not posted_date_str:
        return False
    formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y"]
    for fmt in formats:
        try:
            posted = datetime.strptime(posted_date_str.strip(), fmt)
            return (datetime.now() - posted).days <= days
        except ValueError:
            continue
    return False


def extract_email_from_text(text: str) -> str:
    """Extract first email address from text."""
    match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else ""


def process_job_batch(jobs: list) -> dict:
    """
    Process a batch of raw job dicts through the full pipeline.
    Each job dict should have: company, job_title, location, source,
    job_url, posted_date, description, recruiter_email (optional)
    """
    settings = load_settings()
    resume_path = settings.get("resume_path", "resume.pdf")
    threshold = int(settings.get("match_score_threshold", 60))
    auto_send = settings.get("auto_send", False)
    days_filter = int(settings.get("days_filter", 5))

    resume_skills = extract_skills_from_resume(resume_path)
    logger.info(f"[PROCESSOR] Resume skills loaded: {len(resume_skills)} skills")

    summary = {
        "run_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "jobs_found": len(jobs),
        "jobs_filtered": 0,
        "duplicates_removed": 0,
        "emails_found": 0,
        "applications_sent": 0,
        "failures": 0,
        "details": {},
    }

    processed_applications = []

    for job in jobs:
        company = job.get("company", "Unknown")
        title = job.get("job_title", "Unknown")
        logger.info(f"[PROCESSOR] Processing: {company} - {title}")

        # --- Date Filter ---
        posted_date = job.get("posted_date", "")
        if not is_within_days(posted_date, days_filter):
            logger.info(f"[PROCESSOR] SKIPPED (old/no date): {company} - {title}")
            update_job_status(job.get("job_url", ""), "FILTERED_OLD")
            summary["jobs_filtered"] += 1
            continue

        # --- Duplicate Detection ---
        if is_duplicate(job):
            logger.info(f"[PROCESSOR] DUPLICATE: {company} - {title}")
            job["status"] = "DUPLICATE"
            upsert_job(job)
            summary["duplicates_removed"] += 1
            continue

        # --- Skill Matching ---
        description = job.get("description", "") + " " + title
        match_result = score_job(description, resume_skills, threshold)
        job["match_score"] = match_result["score"]

        if not match_result["above_threshold"]:
            logger.info(
                f"[PROCESSOR] LOW MATCH ({match_result['score']}%): {company} - {title}"
            )
            job["status"] = "LOW_MATCH"
            upsert_job(job)
            summary["jobs_filtered"] += 1
            continue

        # --- Email Extraction ---
        email = job.get("recruiter_email", "")
        if not email:
            email = extract_email_from_text(job.get("description", ""))
            job["recruiter_email"] = email

        if email:
            summary["emails_found"] += 1
            logger.info(f"[PROCESSOR] Email found: {email} for {company}")

        # --- Mark seen ---
        mark_seen(job)

        # --- Auto Send or Queue ---
        if auto_send and email:
            job["status"] = "SENDING"
            upsert_job(job)
            result = send_application_email(job, resume_path)
            if result["success"]:
                job["status"] = "SENT"
                summary["applications_sent"] += 1
                app_id = add_application({
                    **job,
                    "date_applied": datetime.now().strftime("%Y-%m-%d"),
                    "status": "SENT",
                })
                add_log("INFO", f"Application sent to {company}", result["message"])
                processed_applications.append(job)
            else:
                job["status"] = "FAILED"
                summary["failures"] += 1
                add_application({**job, "status": "FAILED", "notes": result["error"]})
                add_log("ERROR", f"Email failed: {company}", result["error"])
        else:
            job["status"] = "READY_TO_SEND"
            add_application({**job, "status": "READY_TO_SEND"})
            processed_applications.append(job)

        upsert_job(job)
        logger.info(f"[PROCESSOR] Done: {company} - {title} | Status: {job['status']}")

    # --- Save Summary ---
    save_run_summary(summary)
    add_log("INFO", "Run Complete", str(summary))

    # --- Excel Export ---
    if processed_applications:
        export_applications(processed_applications)

    logger.info(f"[PROCESSOR] Run Summary: {summary}")
    return summary
