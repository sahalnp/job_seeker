"""Discover people/companies looking for someone to build a website or app and send tailored proposals."""

from __future__ import annotations

import argparse
import csv
import os
import re
import time
from pathlib import Path

import requests

from cv_generator import generate_tailored_cv
from emailer import (
    DEFAULT_BACKEND_ENV,
    DEFAULT_GENERATED_CVS_DIR,
    DEFAULT_LOCAL_ENV,
    build_message,
    load_env_file,
    resolve_credentials,
    resolve_report_email,
    send_run_summary_email,
    send_via_gmail,
)
from job_finder import extract_emails

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FREELANCE_CSV = BASE_DIR / "freelance_leads.csv"
DEFAULT_FREELANCE_SENT_LOG = BASE_DIR / "freelance_sent_log.csv"

NOISE_PHRASES = (
    "[for hire]",
    "for hire",
    "i am a web developer",
    "we are a web development agency",
    "hire dedicated developers",
    "top 10 web development companies",
)


def _clean_lead_meta(title: str, snippet: str, link: str) -> tuple[str, str]:
    """Extract clean (client_or_company, project_need) using Groq or heuristics."""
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
                                "Extract the client/business name and a short 4-8 word project need "
                                "(e.g. 'Custom E-commerce Website', 'Next.js SaaS App') from this post. "
                                'Return ONLY JSON: {"client": "...", "project": "..."}.\n\n'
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
                client = (parsed.get("client") or "").strip()[:60]
                project = (parsed.get("project") or "").strip()[:80]
                if client and project:
                    return client, project
        except Exception:
            pass

    domain = link.split("/")[2].replace("www.", "") if "://" in link else "Client"
    return domain[:60], "Website / App Development"


def discover_freelance_leads(serper_key: str) -> list[dict[str, str]]:
    """Search Google via Serper.dev for people/businesses needing a website or app built."""
    queries = [
        '"looking for a developer" OR "need someone to build" ("website" OR "web app" OR "mobile app") ("@gmail.com" OR "contact@" OR "hello@")',
        '"looking for" ("web developer" OR "app developer" OR "full stack developer" OR "React" OR "Next.js") "freelance" "@"',
        '"need a website" OR "build our website" OR "need an app" ("email" OR "@gmail.com" OR "hello@")',
        'site:linkedin.com/posts ("looking for a freelance" OR "need a developer to build") ("website" OR "app" OR "MVP") "@"',
    ]

    leads: list[dict[str, str]] = []
    seen_emails: set[str] = set()

    for query in queries:
        for page in (1, 2):
            try:
                resp = requests.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                    json={"q": query, "num": 10, "page": page, "tbs": "qdr:w"},
                    timeout=15,
                )
                resp.raise_for_status()
                for item in resp.json().get("organic", []):
                    title = item.get("title", "")
                    snippet = item.get("snippet", "")
                    link = item.get("link", "")
                    combined = f"{title} {snippet}"
                    lower = combined.lower()
                    if any(noise in lower for noise in NOISE_PHRASES):
                        continue
                    emails = extract_emails(combined)
                    if not emails:
                        continue
                    client, project = _clean_lead_meta(title, snippet, link)
                    for email in emails:
                        if email in seen_emails:
                            continue
                        seen_emails.add(email)
                        leads.append(
                            {
                                "email": email,
                                "client": client,
                                "project": project,
                                "source_url": link,
                                "description": f"{title}\n{snippet}"[:2500],
                            }
                        )
            except Exception as exc:
                print(f"[WARN] Freelance lead search failed (page {page}): {exc}")
    return leads


def build_freelance_email(client: str, project: str) -> tuple[str, str]:
    """Generate a tailored freelance/project proposal email."""
    subject = f"Helping You Build {project} – Muhammed Sahal (Full-Stack & AI Developer)"
    body = (
        f"Hi {client} Team,\n\n"
        f"I saw that you are looking for help with {project} and would love to help you build and ship it.\n\n"
        f"I am Muhammed Sahal, a Full-Stack & AI Engineer with 2+ years of production experience building custom "
        f"websites, SaaS web apps, mobile apps, and AI-powered business tools end to end (React, Next.js, TypeScript, "
        f"Node.js/MERN, Python/Django/FastAPI, PostgreSQL/MongoDB, Docker, AWS).\n\n"
        f"Recent Work:\n"
        f"- Built custom AI-powered CRM & automation platforms (FastAPI/Node.js, Next.js, PostgreSQL/MongoDB, AWS).\n"
        f"- Built full-stack food delivery & real-time tracking apps (React Native, Django, Socket.IO).\n"
        f"- Built real-time KPI & analytics dashboards with secure authentication and fast deployment.\n\n"
        f"You can view my portfolio and work here:\n"
        f"- Portfolio: https://sahal-porfolio.vercel.app\n"
        f"- GitHub: https://github.com/sahalnp\n"
        f"- LinkedIn: https://linkedin.com/in/muhammed-sahal\n\n"
        f"I have attached my tailored profile/CV for your review. Let me know if you'd like to hop on a quick call "
        f"to discuss your requirements and timeline.\n\n"
        f"Best regards,\n"
        f"Muhammed Sahal\n"
        f"8921018932 | npmuhammedsahal@gmail.com"
    )
    return subject, body


def load_sent_freelance_emails(log_path: Path) -> set[str]:
    if not log_path.exists():
        return set()
    sent: set[str] = set()
    with log_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "sent":
                sent.add((row.get("email") or "").strip().lower())
    return sent


def append_freelance_log(log_path: Path, email: str, client: str, project: str, status: str, error: str = "") -> None:
    exists = log_path.exists()
    with log_path.open("a", encoding="utf-8", newline="") as f:
        fields = ["email", "client", "project", "status", "error"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow({"email": email, "client": client, "project": project, "status": status, "error": error})


def run_freelance_outreach(
    leads_csv: Path = DEFAULT_FREELANCE_CSV,
    log_path: Path = DEFAULT_FREELANCE_SENT_LOG,
    dry_run: bool = True,
    delay_seconds: float = 15.0,
    notify_self: bool = False,
    env_file: Path | None = None,
) -> tuple[dict[str, int], list[dict[str, str]]]:
    if env_file:
        load_env_file(env_file)
    else:
        load_env_file(DEFAULT_LOCAL_ENV)
        load_env_file(DEFAULT_BACKEND_ENV)

    serper_key = os.environ.get("SERPER_API_KEY", "").strip()
    if serper_key:
        discovered = discover_freelance_leads(serper_key)
        existing_rows: list[dict[str, str]] = []
        seen_emails: set[str] = set()
        if leads_csv.exists():
            with leads_csv.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    existing_rows.append(row)
                    seen_emails.add((row.get("email") or "").strip().lower())
        added = 0
        for lead in discovered:
            if lead["email"].lower() not in seen_emails:
                seen_emails.add(lead["email"].lower())
                existing_rows.append(lead)
                added += 1
        fields = ["email", "client", "project", "source_url", "description"]
        with leads_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for r in existing_rows:
                writer.writerow({k: r.get(k, "") for k in fields})
        print(f"[FREELANCE DISCOVERY] Found {len(discovered)} leads with emails, added {added} new.")

    if not leads_csv.exists():
        print("[FREELANCE] No freelance_leads.csv found.")
        return {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}, []

    sender = os.environ.get("GMAIL", "sahalnp06@gmail.com").strip()
    app_password = ""
    if not dry_run:
        sender, app_password = resolve_credentials(env_file)

    sent_emails = load_sent_freelance_emails(log_path)
    stats = {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}
    run_results: list[dict[str, str]] = []

    with leads_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    for idx, row in enumerate(rows):
        email = (row.get("email") or "").strip()
        client = (row.get("client") or "").strip()
        project = (row.get("project") or "Website / App Development").strip()
        desc = (row.get("description") or "").strip()
        if not email or not client:
            stats["skipped"] += 1
            continue
        if email.lower() in sent_emails:
            print(f"[SKIP] Already contacted {email} ({client})")
            stats["skipped"] += 1
            continue

        subject, body = build_freelance_email(client, project)
        cv_pdf = generate_tailored_cv(
            job_description=f"Project: {project}\n{desc}",
            role=project,
            company=client,
            output_dir=DEFAULT_GENERATED_CVS_DIR,
        )

        if dry_run:
            print(f"[DRY RUN] To: {email} | Client: {client} | Project: {project} | CV: {cv_pdf.name}")
            stats["previewed"] += 1
            continue

        try:
            msg = build_message(sender=sender, recipient=email, subject=subject, body=body, cv_path=cv_pdf)
            send_via_gmail(sender=sender, app_password=app_password, msg=msg)
            append_freelance_log(log_path, email, client, project, status="sent")
            sent_emails.add(email.lower())
            stats["sent"] += 1
            run_results.append(
                {
                    "status": "SENT",
                    "company": client,
                    "role": project,
                    "email": email,
                    "cv": cv_pdf.name,
                    "error": "",
                }
            )
            print(f"[SENT] {email} | {client} | {project}")
            if delay_seconds > 0 and idx < len(rows) - 1:
                time.sleep(delay_seconds)
        except Exception as exc:
            append_freelance_log(log_path, email, client, project, status="failed", error=str(exc))
            stats["failed"] += 1
            run_results.append(
                {
                    "status": "FAILED",
                    "company": client,
                    "role": project,
                    "email": email,
                    "cv": cv_pdf.name,
                    "error": str(exc),
                }
            )
            print(f"[FAILED] {email} | {client} -> {exc}")

    if not dry_run and notify_self:
        report_to = resolve_report_email(env_file, fallback=sender)
        send_run_summary_email(
            sender,
            app_password,
            stats,
            run_results,
            summary_prefix="[Freelance Lead Outreach]",
            recipient=report_to,
        )
        print(f"[NOTIFY] Freelance outreach summary sent to {report_to}")

    return stats, run_results


def main() -> None:
    parser = argparse.ArgumentParser(description="Freelance Website/App Lead Discovery & Proposal Emailer")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--send", action="store_true", help="Actually send emails (omit for dry-run)")
    parser.add_argument("--notify-self", action="store_true", help="Send HTML table summary to REPORT_EMAIL")
    args = parser.parse_args()

    stats, _ = run_freelance_outreach(
        dry_run=not args.send,
        delay_seconds=args.delay,
        notify_self=args.notify_self,
    )
    print("\nSummary:", stats)


if __name__ == "__main__":
    main()
