"""Discover shops/businesses without a website via Google Maps & web platforms and pitch website, app & AI integration."""

from __future__ import annotations

import argparse
import csv
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.message import EmailMessage
from pathlib import Path

import requests

from decorators import log_execution
from emailer import (
    DEFAULT_BACKEND_ENV,
    DEFAULT_LOCAL_ENV,
    load_env_file,
    resolve_credentials,
    resolve_report_email,
    send_run_summary_email,
    send_via_gmail,
)
from job_finder import extract_emails

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_NON_WEB_CSV = BASE_DIR / "non_website_businesses.csv"
DEFAULT_NON_WEB_LOG = BASE_DIR / "non_website_sent_log.csv"

SOCIAL_ONLY_DOMAINS = ("facebook.com", "instagram.com", "wa.me", "whatsapp.com", "linktr.ee", "justdial.com")

BUSINESS_TYPES = [
    "boutique shop",
    "dental clinic",
    "restaurant cafe",
    "real estate agency",
    "fitness gym",
    "beauty salon",
    "clothing store",
    "bakery cafe",
    "furniture shop",
    "car detailing shop",
    "jewellery shop",
    "travel agency",
    "pet grooming",
    "interior design studio",
    "electronics store",
    "hardware store",
]

GLOBAL_LOCATIONS = [
    "Kochi India",
    "Bengaluru India",
    "Mumbai India",
    "Hyderabad India",
    "Kozhikode India",
    "Chennai India",
    "Delhi India",
    "Dubai UAE",
    "Abu Dhabi UAE",
    "Riyadh Saudi Arabia",
    "Doha Qatar",
    "Muscat Oman",
    "Kuwait City Kuwait",
    "Manama Bahrain",
    "London UK",
    "Manchester UK",
    "Berlin Germany",
    "Paris France",
    "Amsterdam Netherlands",
    "Madrid Spain",
    "Milan Italy",
    "Dublin Ireland",
    "New York USA",
    "Austin USA",
    "Toronto Canada",
    "Vancouver Canada",
    "Sydney Australia",
    "Melbourne Australia",
    "Auckland New Zealand",
    "Singapore",
    "Kuala Lumpur Malaysia",
    "Bangkok Thailand",
    "Jakarta Indonesia",
    "Johannesburg South Africa",
    "Nairobi Kenya",
    "Sao Paulo Brazil",
]

PLATFORM_EMAIL_QUERIES = [
    '(site:facebook.com OR site:instagram.com) ("boutique" OR "salon" OR "clinic" OR "restaurant" OR "store") "@gmail.com" "DM" OR "order"',
    '(site:justdial.com OR site:indiamart.com OR site:sulekha.com) ("shop" OR "clinic" OR "services") "@gmail.com"',
]


def _is_non_website(website: str) -> bool:
    w = (website or "").strip().lower()
    if not w:
        return True
    return any(dom in w for dom in SOCIAL_ONLY_DOMAINS)


def _find_email_for_place(title: str, address: str, serper_key: str) -> str:
    """Search Google via Serper for a public email of a Maps business that has no website."""
    city = address.split(",")[-2].strip() if "," in address and len(address.split(",")) >= 2 else ""
    query = f'"{title}" {city} "@gmail.com" OR "email" OR "contact@"'
    try:
        resp = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
            json={"q": query, "num": 5},
            timeout=12,
        )
        if not resp.ok:
            return ""
        for item in resp.json().get("organic", []):
            emails = extract_emails(f"{item.get('title', '')} {item.get('snippet', '')}")
            if emails:
                return emails[0]
    except Exception:
        pass
    return ""


@log_execution("Non-Website Business Discovery")
def discover_non_website_businesses(serper_key: str, maps_sample: int = 5) -> list[dict[str, str]]:
    """Find businesses without websites across countries via Serper Maps and social/directory platforms."""
    businesses: list[dict[str, str]] = []
    seen_emails: set[str] = set()
    no_web_places: list[dict[str, str]] = []

    selected_maps = [
        f"{random.choice(BUSINESS_TYPES)} {loc}"
        for loc in random.sample(GLOBAL_LOCATIONS, k=min(maps_sample, len(GLOBAL_LOCATIONS)))
    ]
    for mq in selected_maps:
        try:
            resp = requests.post(
                "https://google.serper.dev/maps",
                headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                json={"q": mq},
                timeout=15,
            )
            if not resp.ok:
                continue
            for place in resp.json().get("places", []):
                if _is_non_website(place.get("website", "")):
                    no_web_places.append(
                        {
                            "business": (place.get("title") or "").strip(),
                            "category": (place.get("category") or "Local Business").strip(),
                            "location": (place.get("address") or mq).strip(),
                            "source": "Google Maps",
                        }
                    )
        except Exception as exc:
            print(f"[WARN] Maps query failed ({mq}): {exc}")

    def _resolve_place(p: dict[str, str]) -> dict[str, str] | None:
        email = _find_email_for_place(p["business"], p["location"], serper_key)
        if not email:
            return None
        return {**p, "email": email}

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_resolve_place, p) for p in no_web_places[:30] if p["business"]]
        for fut in as_completed(futures):
            res = fut.result()
            if res and res["email"] not in seen_emails:
                seen_emails.add(res["email"])
                businesses.append(res)

    for pq in PLATFORM_EMAIL_QUERIES:
        try:
            resp = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                json={"q": pq, "num": 10},
                timeout=15,
            )
            if not resp.ok:
                continue
            for item in resp.json().get("organic", []):
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                for em in extract_emails(f"{title} {snippet}"):
                    if em in seen_emails:
                        continue
                    seen_emails.add(em)
                    name = title.split("-")[0].split("|")[0].strip()[:60] or "Business Owner"
                    businesses.append(
                        {
                            "email": em,
                            "business": name,
                            "category": "Shop / Business",
                            "location": "Global",
                            "source": "Social/Directory",
                        }
                    )
        except Exception as exc:
            print(f"[WARN] Platform query failed: {exc}")

    return businesses


def build_non_website_email(business: str, category: str) -> tuple[str, str]:
    """Build message-only pitch (portfolio + LinkedIn, no CV/GitHub) offering website, app, and AI integration."""
    subject = f"Website, App & AI Automation for {business} – Muhammed Sahal"
    body = (
        f"Hi {business} Team,\n\n"
        f"I came across {business} ({category}) and noticed you don't currently have a dedicated website or mobile app.\n\n"
        f"I'm Muhammed Sahal, a Full-Stack & AI Developer. I help shops and growing businesses get more customers and "
        f"automate daily work with:\n"
        f"- Custom fast websites & online booking/ordering apps\n"
        f"- Mobile apps (iOS & Android) tailored to your business\n"
        f"- AI Integrations (24/7 AI WhatsApp & Instagram auto-reply, smart customer support, and automated lead/order tracking)\n\n"
        f"You can view my portfolio and profile here:\n"
        f"- Portfolio: https://sahal-porfolio.vercel.app\n"
        f"- LinkedIn: https://linkedin.com/in/muhammed-sahal\n\n"
        f"If you'd like to see a quick demo or discuss how a website, app, or AI assistant can help {business} grow, "
        f"feel free to reply to this email.\n\n"
        f"Best regards,\n"
        f"Muhammed Sahal\n"
        f"8921018932 | npmuhammedsahal@gmail.com"
    )
    return subject, body


def load_sent_non_web_emails(log_path: Path) -> set[str]:
    if not log_path.exists():
        return set()
    sent: set[str] = set()
    with log_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "sent":
                sent.add((row.get("email") or "").strip().lower())
    return sent


def append_non_web_log(log_path: Path, email: str, business: str, category: str, status: str, error: str = "") -> None:
    exists = log_path.exists()
    with log_path.open("a", encoding="utf-8", newline="") as f:
        fields = ["email", "business", "category", "status", "error"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow({"email": email, "business": business, "category": category, "status": status, "error": error})


def run_non_website_outreach(
    businesses_csv: Path = DEFAULT_NON_WEB_CSV,
    log_path: Path = DEFAULT_NON_WEB_LOG,
    dry_run: bool = True,
    delay_seconds: float = 15.0,
    max_send: int = 25,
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
        discovered = discover_non_website_businesses(serper_key)
        existing_rows: list[dict[str, str]] = []
        seen_emails: set[str] = set()
        if businesses_csv.exists():
            with businesses_csv.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    existing_rows.append(row)
                    seen_emails.add((row.get("email") or "").strip().lower())
        added = 0
        for b in discovered:
            if b["email"].lower() not in seen_emails:
                seen_emails.add(b["email"].lower())
                existing_rows.append(b)
                added += 1
        fields = ["email", "business", "category", "location", "source"]
        with businesses_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for r in existing_rows:
                writer.writerow({k: r.get(k, "") for k in fields})
        print(f"[NON-WEBSITE DISCOVERY] Found {len(discovered)} businesses with emails, added {added} new.")

    if not businesses_csv.exists():
        print("[NON-WEBSITE] No non_website_businesses.csv found.")
        return {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}, []

    sender = os.environ.get("GMAIL", "sahalnp06@gmail.com").strip()
    app_password = ""
    if not dry_run:
        sender, app_password = resolve_credentials(env_file)

    sent_emails = load_sent_non_web_emails(log_path)
    stats = {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}
    run_results: list[dict[str, str]] = []

    with businesses_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    for idx, row in enumerate(rows):
        if not dry_run and max_send > 0 and stats["sent"] >= max_send:
            print(f"[LIMIT] Reached max_send={max_send} for today.")
            break

        email = (row.get("email") or "").strip()
        business = (row.get("business") or "").strip()
        category = (row.get("category") or "Business").strip()
        if not email or not business:
            stats["skipped"] += 1
            continue
        if email.lower() in sent_emails:
            print(f"[SKIP] Already contacted {email} ({business})")
            stats["skipped"] += 1
            continue

        subject, body = build_non_website_email(business, category)
        if dry_run:
            print(f"[DRY RUN] To: {email} | Business: {business} ({category}) | Portfolio & LinkedIn only")
            stats["previewed"] += 1
            continue

        try:
            msg = EmailMessage()
            msg["From"] = sender
            msg["To"] = email
            msg["Subject"] = subject
            msg.set_content(body)
            send_via_gmail(sender=sender, app_password=app_password, msg=msg)
            append_non_web_log(log_path, email, business, category, status="sent")
            sent_emails.add(email.lower())
            stats["sent"] += 1
            run_results.append(
                {
                    "status": "SENT",
                    "company": business,
                    "role": f"Website/App/AI Pitch ({category})",
                    "email": email,
                    "cv": "Portfolio & LinkedIn only",
                    "error": "",
                }
            )
            print(f"[SENT] {email} | {business}")
            if delay_seconds > 0 and idx < len(rows) - 1:
                time.sleep(delay_seconds)
        except Exception as exc:
            append_non_web_log(log_path, email, business, category, status="failed", error=str(exc))
            stats["failed"] += 1
            run_results.append(
                {
                    "status": "FAILED",
                    "company": business,
                    "role": f"Website/App/AI Pitch ({category})",
                    "email": email,
                    "cv": "Portfolio & LinkedIn only",
                    "error": str(exc),
                }
            )
            print(f"[FAILED] {email} | {business} -> {exc}")

    if not dry_run and notify_self:
        report_to = resolve_report_email(env_file, fallback=sender)
        send_run_summary_email(
            sender,
            app_password,
            stats,
            run_results,
            summary_prefix="[Non Website Company]",
            recipient=report_to,
        )
        print(f"[NOTIFY] Non-website business summary sent to {report_to}")

    return stats, run_results


def main() -> None:
    parser = argparse.ArgumentParser(description="Non-Website Business Discovery & Portfolio/AI Outreach")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--max-send", type=int, default=25, help="Max emails per day/run (default 25)")
    parser.add_argument("--send", action="store_true", help="Actually send emails (omit for dry-run)")
    parser.add_argument("--notify-self", action="store_true", help="Send [Non Website Company] summary to REPORT_EMAIL")
    args = parser.parse_args()

    stats, _ = run_non_website_outreach(
        dry_run=not args.send,
        delay_seconds=args.delay,
        max_send=args.max_send,
        notify_self=args.notify_self,
    )
    print("\nSummary:", stats)


if __name__ == "__main__":
    main()
