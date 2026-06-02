"""
email_sender.py - Fixed email sending with detailed logging
"""

import smtplib
import os
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from config import load_settings

logger = logging.getLogger("email_sender")


def get_smtp_config():
    settings = load_settings()
    return {
        "host": settings.get("smtp_host", "smtp.gmail.com"),
        "port": int(settings.get("smtp_port", 587)),
        "email": settings.get("smtp_email", ""),
        "password": settings.get("smtp_password", ""),
        "use_tls": settings.get("smtp_use_tls", True),
    }


def build_email_body(job: dict) -> str:
    company = job.get("company", "")
    title = job.get("job_title", "")
    location = job.get("location", "")
    job_url = job.get("job_url", "")
    match_score = job.get("match_score", 0)

    body = f"""Dear Hiring Manager,

I am writing to express my strong interest in the {title} position at {company}.

I came across this opportunity and believe my skills align well with your requirements.
My profile match score for this role is {match_score}%.

I have attached my resume for your review. I would welcome the opportunity to discuss
how my background in software development could contribute to {company}'s goals.

Job Reference: {job_url}
Location: {location}

Thank you for considering my application. I look forward to hearing from you.

Best regards,
[Your Name]
"""
    return body


def send_application_email(job: dict, resume_path: str) -> dict:
    """
    Send a job application email with resume attachment.
    Returns dict with keys: success (bool), message (str), error (str or None)
    """
    result = {"success": False, "message": "", "error": None}
    cfg = get_smtp_config()

    to_email = job.get("recruiter_email", "")
    company = job.get("company", "Unknown")
    title = job.get("job_title", "Unknown")

    logger.info(f"[EMAIL] Starting email send to {to_email} | {company} - {title}")

    # --- Validation ---
    if not to_email:
        result["error"] = "No recruiter email found"
        logger.warning(f"[EMAIL] Skipped: No recruiter email for {company} - {title}")
        return result

    if not cfg["email"] or not cfg["password"]:
        result["error"] = "SMTP credentials not configured"
        logger.error("[EMAIL] SMTP credentials missing in settings")
        return result

    if not os.path.exists(resume_path):
        result["error"] = f"Resume not found at path: {resume_path}"
        logger.error(f"[EMAIL] Resume file missing: {resume_path}")
        return result

    # --- Build Message ---
    try:
        msg = MIMEMultipart()
        msg["From"] = cfg["email"]
        msg["To"] = to_email
        msg["Subject"] = f"Application for {title} at {company}"

        body = build_email_body(job)
        msg.attach(MIMEText(body, "plain"))
        logger.info(f"[EMAIL] Email body generated for {company}")

        # Attach resume
        with open(resume_path, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
        encoders.encode_base64(part)
        resume_filename = os.path.basename(resume_path)
        part.add_header("Content-Disposition", f'attachment; filename="{resume_filename}"')
        msg.attach(part)
        logger.info(f"[EMAIL] Resume attached: {resume_filename}")

    except Exception as e:
        result["error"] = f"Failed to build email: {str(e)}"
        logger.error(f"[EMAIL] Message build error: {e}", exc_info=True)
        return result

    # --- SMTP Send ---
    try:
        logger.info(f"[EMAIL] SMTP Connection Started → {cfg['host']}:{cfg['port']}")
        server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=30)
        server.ehlo()

        if cfg["use_tls"]:
            server.starttls()
            server.ehlo()
            logger.info("[EMAIL] TLS Handshake Completed")

        server.login(cfg["email"], cfg["password"])
        logger.info(f"[EMAIL] SMTP Auth Success for {cfg['email']}")

        logger.info(f"[EMAIL] Email Sending Started → {to_email}")
        server.sendmail(cfg["email"], to_email, msg.as_string())
        server.quit()

        result["success"] = True
        result["message"] = f"Email Sent Successfully to {to_email}"
        logger.info(f"[EMAIL] ✅ Email Sent Successfully → {to_email} | {company} - {title}")

    except smtplib.SMTPAuthenticationError as e:
        result["error"] = (
            f"Gmail Auth Failed: {e}. "
            "Check App Password at https://myaccount.google.com/apppasswords. "
            "Ensure 2FA is enabled and you are using a 16-char App Password."
        )
        logger.error(f"[EMAIL] ❌ SMTP Auth Failed: {e}")
    except smtplib.SMTPRecipientsRefused as e:
        result["error"] = f"Recipient refused: {e}"
        logger.error(f"[EMAIL] ❌ Recipient refused: {e}")
    except smtplib.SMTPException as e:
        result["error"] = f"SMTP Error: {str(e)}"
        logger.error(f"[EMAIL] ❌ SMTP Error: {e}", exc_info=True)
    except Exception as e:
        result["error"] = f"Unexpected error: {str(e)}"
        logger.error(f"[EMAIL] ❌ Email Failed: {e}", exc_info=True)

    if not result["success"]:
        logger.error(f"[EMAIL] Email Failed for {company} - {title}: {result['error']}")

    return result
