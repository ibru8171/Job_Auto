# Job Auto v2.0 — Automated Job Application System

## Features
- **Email Sending** — Fixed SMTP with detailed logging & Gmail App Password support
- **UI Dashboard** — FastAPI + Bootstrap 5 with Charts, DataTables, responsive design
- **Duplicate Detection** — Advanced fingerprinting (company + title + location + URL)
- **Skill Matching** — Resume parser + 0–100% match scoring
- **Job Offsets** — Track processed position per source (LinkedIn, Indeed, Infopark)
- **Date Filter** — Only jobs posted within last 5 days (configurable)
- **Excel Export** — Styled Applications.xlsx with all columns
- **Scheduler** — APScheduler with configurable daily run times
- **5 Dashboard Pages** — Dashboard, Jobs, Applications, Logs, Settings

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Place your resume
Copy your resume PDF to the project folder:
```bash
cp /path/to/your/resume.pdf ./resume.pdf
```

### 3. Configure settings
Start the server and go to **Settings** page, or edit `data/settings.json` directly.

**Gmail App Password Setup:**
1. Enable 2-Factor Authentication on your Google account
2. Go to https://myaccount.google.com/apppasswords
3. Generate a new App Password (select "Mail" + "Other")
4. Copy the 16-character password into Settings → App Password

### 4. Run the server
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8010 --reload-dir . --reload-exclude "data/*" --reload-exclude "logs/*" --reload-exclude "__pycache__/*"
```

Open: http://localhost:8010

---

## Project Structure

```
Job_Auto/
├── main.py              # FastAPI app + routes + scheduler
├── email_sender.py      # SMTP email with detailed logging
├── job_processor.py     # Core pipeline (filter → match → send)
├── database.py          # SQLite (jobs, applications, logs, summaries)
├── config.py            # Settings load/save (data/settings.json)
├── skill_matcher.py     # Resume skill extraction + scoring
├── duplicate_detector.py # Fingerprint-based duplicate detection
├── job_offset.py        # Per-source offset tracking
├── excel_export.py      # Styled Applications.xlsx export
├── requirements.txt
├── templates/           # Jinja2 HTML templates
│   ├── base.html        # Sidebar layout
│   ├── dashboard.html   # Stat cards + charts
│   ├── jobs.html        # Jobs grid with filters
│   ├── applications.html
│   ├── logs.html
│   └── settings.html
└── data/                # Auto-created
    ├── settings.json
    ├── jobs.db
    ├── job_offset.json
    ├── seen_jobs.json
    └── Applications.xlsx
```

---

## Integrating Your Scrapers

In `main.py`, the `/api/run` endpoint calls `job_processor.process_job_batch(jobs)`.

Replace the mock data with your actual scrapers:

```python
@app.post("/api/run")
async def api_trigger_run():
    from your_scrapers import scrape_linkedin, scrape_indeed, scrape_infopark
    from job_offset import get_offset, advance_offset
    from config import load_settings

    settings = load_settings()
    per_run = settings.get("jobs_per_run", 20)

    jobs = []
    for source, scraper in [("LinkedIn", scrape_linkedin), ("Indeed", scrape_indeed)]:
        offset = get_offset(source)
        new_jobs = scraper(offset=offset, limit=per_run)
        jobs.extend(new_jobs)
        advance_offset(source, len(new_jobs))

    from job_processor import process_job_batch
    summary = process_job_batch(jobs)
    return summary
```

Each job dict should have:
```python
{
    "company": "TechCorp",
    "job_title": ".NET Developer",
    "location": "Kochi",
    "source": "LinkedIn",
    "job_url": "https://...",
    "posted_date": "2025-01-15",   # YYYY-MM-DD preferred
    "description": "Full job description text...",
    "recruiter_email": "",          # optional, extracted automatically if empty
}
```

---

## Email Troubleshooting

| Error | Fix |
|-------|-----|
| SMTPAuthenticationError | Generate new App Password at myaccount.google.com/apppasswords |
| "Less secure app" | Use App Password instead of account password |
| SMTPRecipientsRefused | Check recruiter email is valid |
| No resume found | Set correct resume path in Settings |
| TLS error | Ensure port is 587 with TLS=True |

All SMTP errors are logged with full details in **Logs** page.

---

## Dashboard Pages

| Page | URL | Description |
|------|-----|-------------|
| Dashboard | / | Stats cards + 3 charts + last run summary |
| Jobs | /jobs | All jobs with search, filter, sort, pagination |
| Applications | /applications | Sent emails with resend/delete actions |
| Logs | /logs | Real-time application logs with level filter |
| Settings | /settings | Full config + offset/cache management |
