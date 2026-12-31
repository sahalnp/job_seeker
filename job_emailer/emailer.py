"""Automated job application emailer using Gmail SMTP and .env credentials."""

from __future__ import annotations

import argparse
import csv
import html
import os
import smtplib
import ssl
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from cv_generator import generate_tailored_cv
from decorators import log_execution, retry_on_error
from templates import build_email_content

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_BACKEND_ENV = BASE_DIR.parent / "solinify-whatsapp-crm-BackEnd" / ".env"
DEFAULT_LOCAL_ENV = BASE_DIR / ".env"
DEFAULT_JOBS_CSV = BASE_DIR / "jobs.csv"
DEFAULT_SENT_LOG = BASE_DIR / "sent_log.csv"
DEFAULT_CV_PATH = BASE_DIR / "cv.pdf"
DEFAULT_GENERATED_CVS_DIR = BASE_DIR / "generated_cvs"


def load_env_file(env_path: Path) -> dict[str, str]:
    """Parse key=value pairs from a .env file without overwriting existing env vars."""
    loaded: dict[str, str] = {}
    if not env_path.exists():
        return loaded
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            loaded[key] = value
            os.environ.setdefault(key, value)
    return loaded


def resolve_credentials(env_file: Path | None = None) -> tuple[str, str]:
    """Load GMAIL and GMAIL_APP_PASSWORD from .env or environment variables."""
    if env_file:
        load_env_file(env_file)
    else:
        load_env_file(DEFAULT_LOCAL_ENV)
        load_env_file(DEFAULT_BACKEND_ENV)

    gmail = os.environ.get("GMAIL", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not gmail:
        raise ValueError("Missing GMAIL in .env (expected e.g. GMAIL=npmuhammedsahal@gmail.com).")
    if not app_password:
        raise ValueError(
            "Missing GMAIL_APP_PASSWORD in .env. "
            "Generate a 16-character Google App Password and add GMAIL_APP_PASSWORD=... to your .env file."
        )
    return gmail, app_password


def resolve_report_email(env_file: Path | None = None, fallback: str = "") -> str:
    """Return REPORT_EMAIL from .env if set, otherwise fallback to sender email."""
    if env_file:
        load_env_file(env_file)
    else:
        load_env_file(DEFAULT_LOCAL_ENV)
        load_env_file(DEFAULT_BACKEND_ENV)
    return os.environ.get("REPORT_EMAIL", "").strip() or fallback


def load_sent_keys(log_path: Path) -> set[tuple[str, str]]:
    """Return set of (recipient_email, role) already sent."""
    if not log_path.exists():
        return set()
    sent: set[tuple[str, str]] = set()
    with log_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("status") == "sent":
                sent.add((row.get("email", "").strip().lower(), row.get("role", "").strip().lower()))
    return sent


def append_sent_log(log_path: Path, email: str, company: str, role: str, subject: str, status: str, error: str = "") -> None:
    """Append an application attempt to the sent log CSV."""
    file_exists = log_path.exists()
    with log_path.open("a", encoding="utf-8", newline="") as f:
        fieldnames = ["timestamp", "email", "company", "role", "subject", "status", "error"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "email": email,
                "company": company,
                "role": role,
                "subject": subject,
                "status": status,
                "error": error,
            }
        )


def build_message(sender: str, recipient: str, subject: str, body: str, cv_path: Path) -> EmailMessage:
    """Construct an EmailMessage with the CV PDF attached."""
    if not cv_path.exists():
        raise FileNotFoundError(f"CV file not found at: {cv_path}")

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    cv_bytes = cv_path.read_bytes()
    msg.add_attachment(
        cv_bytes,
        maintype="application",
        subtype="pdf",
        filename=cv_path.name,
    )
    return msg


@retry_on_error(retries=2, delay=2.0, reraise=True)
def send_via_gmail(sender: str, app_password: str, msg: EmailMessage) -> None:
    """Send an EmailMessage through Gmail SMTP over SSL."""
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(sender, app_password)
        server.send_message(msg)


@log_execution("Job Application Emailer")
def process_applications(
    jobs_csv: Path,
    cv_path: Path,
    log_path: Path,
    dry_run: bool = True,
    delay_seconds: float = 10.0,
    force: bool = False,
    env_file: Path | None = None,
    tailor_cv: bool = True,
    generated_cvs_dir: Path = DEFAULT_GENERATED_CVS_DIR,
    max_send: int = 0,
) -> tuple[dict[str, int], list[str]]:
    """Process all pending job rows in jobs_csv and send (or preview) emails."""
    if not jobs_csv.exists():
        raise FileNotFoundError(f"Jobs CSV not found at: {jobs_csv}")

    if dry_run:
        load_env_file(env_file or DEFAULT_BACKEND_ENV)
        sender = os.environ.get("GMAIL", "npmuhammedsahal@gmail.com").strip()
        app_password = ""
    else:
        sender, app_password = resolve_credentials(env_file)

    sent_keys = set() if force else load_sent_keys(log_path)
    stats = {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}
    run_results: list[dict[str, str]] = []

    with jobs_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    for idx, row in enumerate(rows):
        if not dry_run and max_send > 0 and stats["sent"] >= max_send:
            print(f"[LIMIT] Reached max_send={max_send} for this run.")
            break

        recipient = (row.get("email") or "").strip()
        company = (row.get("company") or "").strip()
        role = (row.get("role") or "").strip()
        track = (row.get("track") or "").strip()
        hiring_manager = (row.get("hiring_manager") or "").strip()
        custom_note = (row.get("custom_note") or "").strip()
        job_description = (row.get("job_description") or "").strip()

        if not recipient or not company or not role:
            stats["skipped"] += 1
            continue

        key = (recipient.lower(), role.lower())
        if key in sent_keys:
            print(f"[SKIP] Already sent to {recipient} for {role} at {company}")
            stats["skipped"] += 1
            continue

        subject, body = build_email_content(
            company=company,
            role=role,
            track=track,
            hiring_manager=hiring_manager,
            custom_note=custom_note,
        )

        attachment_cv = cv_path
        if tailor_cv and job_description:
            attachment_cv = generate_tailored_cv(
                job_description=job_description,
                role=role,
                company=company,
                output_dir=generated_cvs_dir,
            )

        if dry_run:
            print("=" * 60)
            print(f"[DRY RUN] From: {sender}")
            print(f"To:      {recipient}")
            print(f"Subject: {subject}")
            print(f"CV:      {attachment_cv} (exists={attachment_cv.exists()})")
            print("-" * 60)
            print(body)
            stats["previewed"] += 1
            continue

        try:
            msg = build_message(sender=sender, recipient=recipient, subject=subject, body=body, cv_path=attachment_cv)
            send_via_gmail(sender=sender, app_password=app_password, msg=msg)
            append_sent_log(log_path, recipient, company, role, subject, status="sent")
            sent_keys.add(key)
            stats["sent"] += 1
            run_results.append(
                {"status": "SENT", "company": company, "role": role, "email": recipient, "cv": attachment_cv.name, "error": ""}
            )
            print(f"[SENT] {recipient} | {company} | {role}")
            if delay_seconds > 0 and idx < len(rows) - 1:
                time.sleep(delay_seconds)
        except Exception as exc:
            append_sent_log(log_path, recipient, company, role, subject, status="failed", error=str(exc))
            stats["failed"] += 1
            run_results.append(
                {"status": "FAILED", "company": company, "role": role, "email": recipient, "cv": attachment_cv.name, "error": str(exc)}
            )
            print(f"[FAILED] {recipient} | {company} | {role} -> {exc}")

    return stats, run_results


def send_run_summary_email(
    sender: str,
    app_password: str,
    stats: dict[str, int],
    run_results: list[dict[str, str]],
    summary_prefix: str = "[Job Emailer Summary]",
    recipient: str | None = None,
    heading: str = "Automated Job Application Run Summary",
) -> None:
    """Send an HTML-table summary notification email to REPORT_EMAIL (or sender) after a run."""
    ts = datetime.now(timezone.utc).isoformat()
    target_email = (recipient or "").strip() or sender
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = target_email
    msg["Subject"] = (
        f"{summary_prefix} Sent: {stats['sent']} | Skipped: {stats['skipped']} | Failed: {stats['failed']}"
    )

    plain_rows = [
        f"[{r['status']}] {r['company']} | {r['role']} -> {r['email']} (CV: {r['cv']})"
        + (f" ({r['error']})" if r.get("error") else "")
        for r in run_results
    ]
    details_txt = "\n".join(plain_rows) if plain_rows else "No new applications were sent in this run."
    msg.set_content(
        f"{heading}\n"
        f"Timestamp (UTC): {ts}\n\n"
        f"Sent: {stats['sent']} | Skipped: {stats['skipped']} | Failed: {stats['failed']}\n\n"
        f"{details_txt}\n"
    )

    esc = html.escape
    if run_results:
        table_rows = "\n".join(
            f"<tr>"
            f"<td style='padding:6px 10px;border:1px solid #ddd;font-weight:bold;color:{'#15803d' if r['status']=='SENT' else '#b91c1c'};'>{esc(r['status'])}</td>"
            f"<td style='padding:6px 10px;border:1px solid #ddd;'>{esc(r['company'])}</td>"
            f"<td style='padding:6px 10px;border:1px solid #ddd;'>{esc(r['role'])}</td>"
            f"<td style='padding:6px 10px;border:1px solid #ddd;'>{esc(r['email'])}</td>"
            f"<td style='padding:6px 10px;border:1px solid #ddd;'>{esc(r['cv'])}</td>"
            f"</tr>"
            for r in run_results
        )
        table_html = (
            "<table style='border-collapse:collapse;width:100%;font-family:Arial,sans-serif;font-size:13px;'>"
            "<thead><tr style='background:#0f172a;color:#fff;text-align:left;'>"
            "<th style='padding:8px 10px;border:1px solid #ddd;'>Status</th>"
            "<th style='padding:8px 10px;border:1px solid #ddd;'>Company</th>"
            "<th style='padding:8px 10px;border:1px solid #ddd;'>Role</th>"
            "<th style='padding:8px 10px;border:1px solid #ddd;'>Recipient Email</th>"
            "<th style='padding:8px 10px;border:1px solid #ddd;'>Tailored CV</th>"
            "</tr></thead>"
            f"<tbody>{table_rows}</tbody></table>"
        )
    else:
        table_html = "<p>No new applications were sent in this run.</p>"

    html_body = (
        "<html><body style='font-family:Arial,sans-serif;color:#111;'>"
        f"<h2 style='margin-bottom:4px;'>{esc(heading)}</h2>"
        f"<p style='color:#555;margin-top:0;'>Timestamp (UTC): {esc(ts)}</p>"
        f"<p><strong>Sent:</strong> {stats['sent']} &nbsp;|&nbsp; "
        f"<strong>Skipped:</strong> {stats['skipped']} &nbsp;|&nbsp; "
        f"<strong>Failed:</strong> {stats['failed']}</p>"
        f"{table_html}"
        "</body></html>"
    )
    msg.add_alternative(html_body, subtype="html")
    send_via_gmail(sender=sender, app_password=app_password, msg=msg)


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated Job Application Emailer")
    parser.add_argument("--jobs", type=Path, default=DEFAULT_JOBS_CSV, help="Path to jobs CSV file")
    parser.add_argument("--cv", type=Path, default=DEFAULT_CV_PATH, help="Path to your CV PDF file")
    parser.add_argument("--log", type=Path, default=DEFAULT_SENT_LOG, help="Path to sent log CSV")
    parser.add_argument("--env", type=Path, default=None, help="Optional path to .env file")
    parser.add_argument("--delay", type=float, default=10.0, help="Seconds to wait between emails")
    parser.add_argument("--send", action="store_true", help="Actually send emails (omit for dry-run preview)")
    parser.add_argument("--force", action="store_true", help="Send even if already recorded in sent_log.csv")
    parser.add_argument("--no-tailor-cv", action="store_true", help="Disable per-job tailored CV generation")
    parser.add_argument("--notify-self", action="store_true", help="Email a run summary to your own Gmail")
    parser.add_argument("--max-send", type=int, default=0, help="Max emails to send per run (0 for unlimited)")
    args = parser.parse_args()

    stats, run_results = process_applications(
        jobs_csv=args.jobs,
        cv_path=args.cv,
        log_path=args.log,
        dry_run=not args.send,
        delay_seconds=args.delay,
        force=args.force,
        env_file=args.env,
        tailor_cv=not args.no_tailor_cv,
        max_send=args.max_send,
    )
    print("\nSummary:", stats)
    if args.send and args.notify_self:
        sender, app_password = resolve_credentials(args.env)
        report_to = resolve_report_email(args.env, fallback=sender)
        send_run_summary_email(sender, app_password, stats, run_results, recipient=report_to)
        print(f"[NOTIFY] Summary email sent to {report_to}")


if __name__ == "__main__":
    main()
