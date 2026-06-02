"""
skill_matcher.py - Extract skills from resume and score job matches
"""

import re
import logging

logger = logging.getLogger("skill_matcher")

# Default skills (used if resume parsing fails)
DEFAULT_SKILLS = [
    "asp.net core", "asp.net", ".net", "c#", "angular", "typescript",
    "javascript", "sql server", "entity framework", "entity framework core",
    "rest api", "rest apis", "node.js", "nodejs", "react", "azure",
    "web api", "mvc", "html", "css", "git", "docker", "microservices",
]

# Skill aliases (normalized)
SKILL_ALIASES = {
    ".net developer": ".net",
    "asp.net developer": "asp.net core",
    "c# developer": "c#",
    "ef core": "entity framework core",
    "ef": "entity framework",
    "ts": "typescript",
    "js": "javascript",
    "mssql": "sql server",
    "ms sql": "sql server",
    "restful": "rest api",
    "rest": "rest api",
}


def extract_skills_from_text(text: str) -> list:
    """Extract skill keywords from plain text."""
    text_lower = text.lower()
    found = []
    for skill in DEFAULT_SKILLS:
        if skill.lower() in text_lower:
            found.append(skill)
    return list(set(found))


def extract_skills_from_resume(resume_path: str) -> list:
    """Try to extract skills from PDF resume."""
    try:
        import pdfplumber
        with pdfplumber.open(resume_path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        skills = extract_skills_from_text(text)
        logger.info(f"[SKILLS] Extracted {len(skills)} skills from resume")
        return skills if skills else DEFAULT_SKILLS
    except ImportError:
        logger.warning("[SKILLS] pdfplumber not installed, using default skills")
        return DEFAULT_SKILLS
    except Exception as e:
        logger.warning(f"[SKILLS] Resume parse failed: {e}, using default skills")
        return DEFAULT_SKILLS


def normalize_skill(skill: str) -> str:
    s = skill.lower().strip()
    return SKILL_ALIASES.get(s, s)


def score_job(job_text: str, resume_skills: list, threshold: int = 60) -> dict:
    """
    Score a job description against resume skills.
    Returns: {score: int, matched: list, missing: list, above_threshold: bool}
    """
    job_lower = job_text.lower()
    normalized_resume = [normalize_skill(s) for s in resume_skills]

    matched = []
    missing = []
    for skill in normalized_resume:
        if skill in job_lower:
            matched.append(skill)
        else:
            missing.append(skill)

    if not normalized_resume:
        score = 0
    else:
        score = int((len(matched) / len(normalized_resume)) * 100)

    return {
        "score": score,
        "matched": matched,
        "missing": missing,
        "above_threshold": score >= threshold,
    }
