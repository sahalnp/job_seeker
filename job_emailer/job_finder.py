"""Discover preferred software/AI jobs from public & search APIs and extract recruiter emails."""

from __future__ import annotations

import argparse
import csv
import os
import re
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

from decorators import log_execution
from emailer import DEFAULT_BACKEND_ENV, DEFAULT_JOBS_CSV, DEFAULT_LOCAL_ENV, load_env_file

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
IGNORED_EMAIL_PREFIXES = ("noreply", "no-reply", "donotreply", "do-not-reply", "support@example")
PREFERRED_KEYWORDS = (
    "python",
    "django",
    "fastapi",
    "full stack",
    "full-stack",
    "fullstack",
    "mern",
    "node.js",
    "nodejs",
    "express",
    "mongodb",
    "react",
    "next.js",
    "nextjs",
    "typescript",
    "ai",
    "llm",
    "software engineer",
    "backend",
    "frontend",
    "forward deployed",
    "forward-deployed",
    "solutions engineer",
    "deployment engineer",
)


def strip_html(raw_html: str) -> str:
    """Convert HTML job descriptions to clean plain text."""
    return BeautifulSoup(raw_html or "", "html.parser").get_text(" ", strip=True)


def extract_emails(text: str) -> list[str]:
    """Return unique candidate recruiter/HR emails found in text."""
    found: list[str] = []
    for email in EMAIL_RE.findall(text or ""):
        lower = email.lower()
        if ".." in lower or lower.startswith(".") or "@." in lower:
            continue
        if any(lower.startswith(prefix) for prefix in IGNORED_EMAIL_PREFIXES):
            continue
        if lower.endswith((".png", ".jpg", ".jpeg", ".svg", ".webp")):
            continue
        if lower not in found:
            found.append(lower)
    return found


def matches_preferences(title: str, description: str) -> bool:
    """Check whether a job matches Muhammed Sahal's tech stack & roles."""
    haystack = f"{title} {description}".lower()
    return any(kw in haystack for kw in PREFERRED_KEYWORDS)


def fetch_remotive_jobs(limit: int = 50) -> list[dict[str, str]]:
    """Fetch software-dev jobs from Remotive's public API."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get(
            "https://remotive.com/api/remote-jobs?category=software-dev",
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json().get("jobs", [])[:limit]:
            title = item.get("title", "")
            company = item.get("company_name", "")
            desc = strip_html(item.get("description", ""))
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] Remotive fetch failed: {exc}")
    return jobs


def fetch_arbeitnow_jobs(limit: int = 50) -> list[dict[str, str]]:
    """Fetch tech jobs from Arbeitnow's public API."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=20)
        resp.raise_for_status()
        for item in resp.json().get("data", [])[:limit]:
            title = item.get("title", "")
            company = item.get("company_name", "")
            desc = strip_html(item.get("description", ""))
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] Arbeitnow fetch failed: {exc}")
    return jobs


def fetch_remoteok_jobs(limit: int = 50) -> list[dict[str, str]]:
    """Fetch remote developer jobs from Remote OK's public JSON API."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "Mozilla/5.0 (compatible; JobSeekerBot/1.0)"},
            timeout=20,
        )
        resp.raise_for_status()
        for item in resp.json()[1 : limit + 1]:
            if not isinstance(item, dict):
                continue
            title = item.get("position", "")
            company = item.get("company", "")
            desc = strip_html(item.get("description", ""))
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] Remote OK fetch failed: {exc}")
    return jobs


def fetch_himalayas_jobs(limit: int = 50) -> list[dict[str, str]]:
    """Fetch worldwide remote jobs from Himalayas' public JSON API."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get(f"https://himalayas.app/jobs/api?limit={limit}", timeout=20)
        resp.raise_for_status()
        for item in resp.json().get("jobs", []):
            title = item.get("title", "")
            company = item.get("companyName", "")
            desc = strip_html(item.get("description", ""))
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] Himalayas fetch failed: {exc}")
    return jobs


def fetch_workingnomads_jobs(limit: int = 50) -> list[dict[str, str]]:
    """Fetch remote software jobs from Working Nomads' public JSON API."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get("https://www.workingnomads.com/api/exposed_jobs/", timeout=20)
        resp.raise_for_status()
        for item in resp.json()[:limit]:
            title = item.get("title", "")
            company = item.get("company_name", "")
            desc = strip_html(item.get("description", ""))
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] Working Nomads fetch failed: {exc}")
    return jobs


def fetch_rss_jobs(feed_url: str, source_name: str, limit: int = 40) -> list[dict[str, str]]:
    """Fetch jobs from a public RSS/Atom XML feed (e.g., We Work Remotely, Python.org)."""
    import xml.etree.ElementTree as ET

    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get(
            feed_url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JobSeekerBot/1.0)"},
            timeout=20,
        )
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc = strip_html(item.findtext("description") or "")
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                parts = [p.strip() for p in re.split(r"\s+[-|–|:]\s+", title) if p.strip()]
                company = parts[0][:60] if len(parts) > 1 else source_name
                role = parts[1][:80] if len(parts) > 1 else title[:80]
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": role,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] {source_name} RSS fetch failed: {exc}")
    return jobs


def _clean_role_and_company(title: str, snippet: str, link: str) -> tuple[str, str]:
    """Use Groq (if configured) or title heuristics to extract clean (role, company) from a search result."""
    generic_key = os.environ.get("API_KEY", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip() or (generic_key if generic_key.startswith("gsk_") else "")
    if groq_key:
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                json={
                    "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
                    "messages": [
                        {
                            "role": "user",
                            "content": (
                                "Extract a clean job role and company name from this search result. "
                                "If company is not explicitly stated, use the poster/domain name cleanly (no emojis, no 'Post'). "
                                'Return ONLY JSON: {"role": "...", "company": "..."}.\n\n'
                                f"Title: {title}\nSnippet: {snippet}\nURL: {link}"
                            ),
                        }
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.1,
                },
                timeout=15,
            )
            if resp.ok:
                import json

                parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
                role = (parsed.get("role") or "").strip()[:80]
                company = (parsed.get("company") or "").strip()[:60]
                if role and company:
                    return role, company
        except Exception:
            pass

    parts = [p.strip() for p in re.split(r"\s+[-|–|:]\s+", title) if p.strip()]
    role = parts[0][:80] if parts else "Full-Stack / Python Engineer"
    company = parts[1][:60] if len(parts) > 1 else link.split("/")[2].replace("www.", "")
    return role, company


def fetch_serper_jobs(api_key: str) -> list[dict[str, str]]:
    """Search Google via Serper.dev for job openings that list a recruiter/HR email."""
    jobs: list[dict[str, str]] = []
    queries = [
        'Python Django FastAPI hiring "@gmail.com" OR "careers@" OR "hr@" India remote',
        'MERN OR "Node.js" OR React OR "Next.js" Full Stack Developer hiring "@gmail.com" OR "careers@" OR "hr@"',
        'AI Engineer OR LLM Engineer OR "Forward Deployed Engineer" hiring "@gmail.com" OR "careers@" OR "hr@" OR "jobs@"',
        'site:linkedin.com/posts Python Django FastAPI MERN React hiring "send resume" OR "share your CV" "@"',
        '(site:infopark.in OR site:technopark.org OR site:cyberparkkerala.org) (Python OR Django OR React OR MERN OR "Full Stack") "@"',
        '(site:instahyre.com OR site:hirist.tech OR site:foundit.in OR site:internshala.com OR site:hirect.in OR site:wafynet.com) (Python OR MERN OR React OR Node) "@"',
        '(site:wellfound.com OR site:cutshort.io OR site:naukri.com OR site:indeed.com OR site:jobgether.com OR site:arc.dev OR site:remoterocketship.com OR site:ycombinator.com/jobs OR site:djangojobs.net) (Python OR Django OR React OR MERN) "@"',
        'startup hiring "Full Stack" OR "MERN" OR "Python" OR "Next.js" "careers@" OR "jobs@" India',
    ]
    for query in queries:
        for page in (1, 2):
            try:
                resp = requests.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
                    json={"q": query, "num": 10, "page": page, "tbs": "qdr:w"},
                    timeout=20,
                )
                resp.raise_for_status()
                for item in resp.json().get("organic", []):
                    title = item.get("title", "")
                    snippet = item.get("snippet", "")
                    link = item.get("link", "")
                    combined = f"{title} {snippet}"
                    lower_combined = combined.lower()
                    if any(
                        noise in lower_combined
                        for noise in ("[for hire]", "for hire", "actively looking", "open to work", "available immediately")
                    ):
                        continue
                    if not matches_preferences(title, snippet):
                        continue
                    emails = extract_emails(combined)
                    if not emails:
                        continue
                    role, company = _clean_role_and_company(title, snippet, link)
                    for email in emails:
                        jobs.append(
                            {
                                "email": email,
                                "company": company,
                                "role": role,
                                "track": "",
                                "hiring_manager": "",
                                "custom_note": "",
                                "job_description": f"{title}\n{snippet}",
                            }
                        )
            except Exception as exc:
                print(f"[WARN] Serper query failed (page {page}): {exc}")
    return jobs


def fetch_jsearch_jobs(api_key: str, query: str = "Python Django FastAPI React developer") -> list[dict[str, str]]:
    """Fetch aggregated jobs (Google Jobs / LinkedIn / Indeed / etc.) via RapidAPI JSearch."""
    jobs: list[dict[str, str]] = []
    try:
        resp = requests.get(
            "https://jsearch.p.rapidapi.com/search",
            headers={
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
            },
            params={"query": query, "page": "1", "num_pages": "1", "date_posted": "today"},
            timeout=25,
        )
        resp.raise_for_status()
        for item in resp.json().get("data", []):
            title = item.get("job_title", "")
            company = item.get("employer_name", "")
            desc = item.get("job_description", "")
            if not matches_preferences(title, desc):
                continue
            for email in extract_emails(desc):
                jobs.append(
                    {
                        "email": email,
                        "company": company,
                        "role": title,
                        "track": "",
                        "hiring_manager": "",
                        "custom_note": "",
                        "job_description": desc[:2500],
                    }
                )
    except Exception as exc:
        print(f"[WARN] JSearch fetch failed: {exc}")
    return jobs


def fetch_gemini_google_search_jobs(api_key: str) -> list[dict[str, str]]:
    """Use Gemini with Google Search grounding to find real job postings that list an HR/recruiter email."""
    jobs: list[dict[str, str]] = []
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    prompt = (
        "Search Google for recent software engineering job openings (Python, Django, FastAPI, React, Next.js, "
        "Full-Stack, or AI/LLM Engineer) in India or remote from career pages, Wellfound, Cutshort, LinkedIn posts, "
        "Indeed, Naukri, TimesJobs, or company websites that explicitly include a real recruiter or HR email address "
        "to send a resume/CV.\n"
        "Return ONLY a JSON array of objects with keys: "
        "email, company, role, hiring_manager, custom_note, job_description.\n"
        "Only include entries where you observed a real contact email address in the search results. "
        "Do not invent or guess email addresses."
    )
    try:
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "tools": [{"google_search": {}}],
            },
            timeout=45,
        )
        resp.raise_for_status()
        parts = resp.json()["candidates"][0]["content"]["parts"]
        text = "\n".join(p.get("text", "") for p in parts)
        match = re.search(r"\[.*\]", text, flags=re.DOTALL)
        if not match:
            return jobs
        import json

        parsed = json.loads(match.group(0))
        for item in parsed:
            email = (item.get("email") or "").strip().lower()
            company = (item.get("company") or "").strip()
            role = (item.get("role") or "").strip()
            desc = (item.get("job_description") or "").strip()
            if not email or not EMAIL_RE.fullmatch(email) or not company or not role:
                continue
            if any(email.startswith(prefix) for prefix in IGNORED_EMAIL_PREFIXES):
                continue
            jobs.append(
                {
                    "email": email,
                    "company": company,
                    "role": role,
                    "track": "",
                    "hiring_manager": (item.get("hiring_manager") or "").strip(),
                    "custom_note": "",
                    "job_description": desc[:2500],
                }
            )
    except Exception as exc:
        print(f"[WARN] Gemini Google Search fetch failed: {exc}")
    return jobs


@log_execution("Job Discovery")
def discover_and_save(jobs_csv: Path, env_file: Path | None = None) -> int:
    """Discover new jobs with contact emails and append unseen ones to jobs_csv."""
    if env_file:
        load_env_file(env_file)
    else:
        load_env_file(DEFAULT_LOCAL_ENV)
        load_env_file(DEFAULT_BACKEND_ENV)

    existing_keys: set[tuple[str, str]] = set()
    existing_rows: list[dict[str, Any]] = []
    if jobs_csv.exists():
        with jobs_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                existing_rows.append(row)
                existing_keys.add(
                    ((row.get("email") or "").strip().lower(), (row.get("role") or "").strip().lower())
                )

    candidates: list[dict[str, str]] = []
    candidates.extend(fetch_remotive_jobs())
    candidates.extend(fetch_arbeitnow_jobs())
    candidates.extend(fetch_remoteok_jobs())
    candidates.extend(fetch_himalayas_jobs())
    candidates.extend(fetch_workingnomads_jobs())
    candidates.extend(fetch_rss_jobs("https://weworkremotely.com/categories/remote-programming-jobs.rss", "We Work Remotely"))
    candidates.extend(fetch_rss_jobs("https://www.python.org/jobs/feed/rss/", "Python.org"))

    serper_key = os.environ.get("SERPER_API_KEY", "").strip()
    if serper_key:
        candidates.extend(fetch_serper_jobs(serper_key))

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        candidates.extend(fetch_gemini_google_search_jobs(gemini_key))

    jsearch_key = os.environ.get("JSEARCH_API_KEY", "").strip()
    if jsearch_key:
        candidates.extend(fetch_jsearch_jobs(jsearch_key))

    added = 0
    fieldnames = ["email", "company", "role", "track", "hiring_manager", "custom_note", "job_description"]
    for job in candidates:
        key = (job["email"].lower(), job["role"].lower())
        if key in existing_keys:
            continue
        existing_keys.add(key)
        existing_rows.append(job)
        added += 1

    with jobs_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in existing_rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})

    print(f"[DISCOVERY] Found {len(candidates)} email-bearing matches, added {added} new jobs to {jobs_csv}.")
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Discover preferred jobs and save to jobs.csv")
    parser.add_argument("--jobs", type=Path, default=DEFAULT_JOBS_CSV, help="Path to jobs CSV")
    parser.add_argument("--env", type=Path, default=None, help="Optional .env file path")
    args = parser.parse_args()
    discover_and_save(jobs_csv=args.jobs, env_file=args.env)


if __name__ == "__main__":
    main()
