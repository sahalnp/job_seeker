"""Discover IT/software companies, inspect their website/stack, tailor Python CV, and send outreach."""

from __future__ import annotations

import argparse
import csv
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from cv_generator import BASE_CV_DATA, html_to_pdf, render_cv_html, tailor_cv_data
from decorators import log_execution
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
DEFAULT_COMPANIES_CSV = BASE_DIR / "companies.csv"
DEFAULT_COMPANY_SENT_LOG = BASE_DIR / "company_sent_log.csv"

DIRECTORY_DOMAINS = (
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "clutch.co",
    "goodfirms.co",
    "crunchbase.com",
    "wellfound.com",
    "tracxn.com",
    "dealroom.co",
    "f6s.com",
    "producthunt.com",
    "startupblink.com",
    "themanifest.com",
    "techbehemoths.com",
    "cutshort.io",
    "instahyre.com",
    "wikipedia.org",
    "glassdoor.",
    "ambitionbox.",
    "infopark.in",
    "technopark.org",
    "cyberparkkerala.org",
    "ycombinator.com",
    "google.com",
    "github.com",
    "reddit.com",
)


def _is_directory_domain(domain: str) -> bool:
    return any(d in domain for d in DIRECTORY_DOMAINS)


def _domain_of(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def _pick_best_email(emails: list[str], domain: str) -> str:
    """Prefer careers/hr/jobs/talent/contact emails, especially on the company's own domain."""
    if not emails:
        return ""
    priority = ("careers@", "career@", "hr@", "jobs@", "talent@", "hiring@", "recruit", "hello@", "info@", "contact@")
    scored: list[tuple[int, str]] = []
    for em in emails:
        score = 100
        if domain and em.endswith(f"@{domain}"):
            score -= 30
        for idx, prefix in enumerate(priority):
            if prefix in em:
                score -= 20 - idx
                break
        scored.append((score, em))
    scored.sort(key=lambda x: x[0])
    return scored[0][1]


def fetch_hunter_emails(domain: str, hunter_key: str) -> list[str]:
    """Optionally query Hunter.io Domain Search for emails on a company domain."""
    if not hunter_key or not domain:
        return []
    try:
        resp = requests.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": domain, "api_key": hunter_key, "limit": 5},
            timeout=15,
        )
        if not resp.ok:
            return []
        return [
            e.get("value", "").strip().lower()
            for e in resp.json().get("data", {}).get("emails", [])
            if e.get("value")
        ]
    except Exception:
        return []


def inspect_company_website(url: str, hunter_key: str = "") -> tuple[str, str]:
    """Visit public company pages to extract a tech/business summary and contact/HR email."""
    domain = _domain_of(url)
    base = f"{urlparse(url).scheme or 'https'}://{urlparse(url).netloc}"
    found_emails: list[str] = []
    texts: list[str] = []

    for path in ("", "/careers", "/contact"):
        target = url if path == "" else f"{base}{path}"
        try:
            resp = requests.get(
                target,
                headers={"User-Agent": "Mozilla/5.0 (compatible; JobSeekerBot/1.0)"},
                timeout=5,
            )
            if not resp.ok or "text/html" not in resp.headers.get("Content-Type", ""):
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                if a["href"].startswith("mailto:"):
                    found_emails.extend(extract_emails(a["href"].replace("mailto:", "")))
            page_text = soup.get_text(" ", strip=True)
            found_emails.extend(extract_emails(page_text))
            if len(texts) < 2 and page_text:
                texts.append(page_text[:1500])
            if any(p in em for em in found_emails for p in ("careers@", "hr@", "jobs@")) and texts:
                break
        except Exception:
            continue

    if hunter_key:
        found_emails.extend(fetch_hunter_emails(domain, hunter_key))

    unique_emails = list(dict.fromkeys(found_emails))
    best_email = _pick_best_email(unique_emails, domain)
    summary = " ".join(texts)[:2500]
    return best_email, summary


def _extract_company_links_from_directory(url: str, limit: int = 25) -> list[str]:
    """Extract outbound company website URLs from a directory/IT-park listing page."""
    links: list[str] = []
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JobSeekerBot/1.0)"},
            timeout=6,
        )
        if not resp.ok or "text/html" not in resp.headers.get("Content-Type", ""):
            return links
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href.startswith("http"):
                continue
            dom = _domain_of(href)
            if not dom or _is_directory_domain(dom):
                continue
            root_url = f"{urlparse(href).scheme}://{urlparse(href).netloc}"
            if root_url not in links:
                links.append(root_url)
            if len(links) >= limit:
                break
    except Exception:
        pass
    return links


@log_execution("IT Company Discovery")
def discover_companies(serper_key: str, custom_company: str = "") -> list[dict[str, str]]:
    """Search Google (via Serper.dev) for real IT/software companies & startups and extract emails/profiles."""
    queries = (
        [f'"{custom_company}" IT software company "careers@" OR "hr@" OR "contact@"']
        if custom_company.strip()
        else [
            '"software company" "Infopark" OR "Technopark" OR "Cyberpark" "careers@" OR "hr@" OR "info@"',
            '"Python" OR "Django" OR "React" "software company" Kerala OR Kochi OR Trivandrum "careers@" OR "hr@"',
            '"software development company" India "careers@" OR "hr@" OR "jobs@" -site:linkedin.com -site:clutch.co',
            '"AI startup" OR "SaaS startup" India OR remote "careers@" OR "jobs@" OR "hello@" Python OR React',
            '(site:infopark.in/companies OR site:technopark.org/company-details) software',
            '"software company" Bangalore OR Bengaluru OR Hyderabad "careers@" OR "hr@" OR "jobs@" -site:linkedin.com',
            '"software company" Pune OR Chennai OR Mumbai "careers@" OR "hr@" OR "jobs@" -site:linkedin.com',
            '"Python" OR "Django" OR "FastAPI" "software company" India contact OR careers -site:linkedin.com -site:clutch.co',
            '"IT company" Kochi OR Calicut OR Kozhikode OR Trivandrum careers OR contact -site:linkedin.com -site:justdial.com',
            '"web development company" OR "app development company" India "info@" OR "hello@" OR "careers@" -site:linkedin.com',
        ]
    )

    companies: list[dict[str, str]] = []
    seen_domains: set[str] = set()
    hunter_key = os.environ.get("HUNTER_API_KEY", "").strip()
    pending_targets: list[tuple[str, str, str, list[str], str]] = []

    for query in queries:
        for page in (1, 2, 3):
            try:
                resp = requests.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                    json={"q": query, "num": 10, "page": page},
                    timeout=15,
                )
                resp.raise_for_status()
                for item in resp.json().get("organic", []):
                    title = item.get("title", "")
                    snippet = item.get("snippet", "")
                    link = item.get("link", "")
                    domain = _domain_of(link)
                    if not domain:
                        continue

                    if _is_directory_domain(domain):
                        for ext_url in _extract_company_links_from_directory(link):
                            ext_dom = _domain_of(ext_url)
                            if ext_dom and ext_dom not in seen_domains:
                                seen_domains.add(ext_dom)
                                pending_targets.append((ext_url, ext_dom, ext_dom.split(".")[0].title(), [], ""))
                    elif domain not in seen_domains:
                        seen_domains.add(domain)
                        clean_name = re.split(r"\s+[-|–|:]\s+", title)[0].strip()[:60] or domain
                        snippet_emails = extract_emails(f"{title} {snippet}")
                        pending_targets.append((link, domain, clean_name, snippet_emails, f"{title}\n{snippet}"))
            except Exception as exc:
                print(f"[WARN] Company search failed (page {page}): {exc}")

    def _process_target(target: tuple[str, str, str, list[str], str]) -> dict[str, str] | None:
        target_url, target_dom, company_name, snippet_emails, base_summary = target
        email = _pick_best_email(
            [e for e in snippet_emails if not _is_directory_domain(e.split("@")[-1])],
            target_dom,
        )
        site_email, scraped_text = inspect_company_website(target_url, hunter_key=hunter_key)
        if site_email and not _is_directory_domain(site_email.split("@")[-1]):
            email = site_email
        if not email:
            return None
        site_summary = f"{base_summary}\n{scraped_text}".strip() if scraped_text else base_summary
        return {
            "email": email,
            "company": company_name,
            "website": target_url,
            "company_summary": site_summary[:2500],
        }

    with ThreadPoolExecutor(max_workers=15) as pool:
        futures = [pool.submit(_process_target, t) for t in pending_targets[:200]]
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                companies.append(res)
    return companies


def generate_python_cv_for_company(company: str, company_summary: str, output_dir: Path) -> Path:
    """Always use Python/Full-Stack CV as base and tailor it to the company's profile."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", company).strip("_").lower()[:50]
    output_pdf = output_dir / f"Muhammed_Sahal_Python_CV_{slug}.pdf"
    # Ensure Python/Full-Stack base CV is used
    data = tailor_cv_data(
        job_description=f"Python / Full-Stack Software Engineer at {company}. Company profile:\n{company_summary}",
        role="Python / Full-Stack Engineer",
        company=company,
    )
    # Keep Python identity grounded
    if "Python" not in data.get("summary", "") and "Django" not in data.get("summary", ""):
        data["summary"] = BASE_CV_DATA["summary"]
    return html_to_pdf(render_cv_html(data), output_pdf)


def load_sent_company_emails(log_path: Path) -> set[str]:
    if not log_path.exists():
        return set()
    sent: set[str] = set()
    with log_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "sent":
                sent.add((row.get("email") or "").strip().lower())
    return sent


def append_company_log(log_path: Path, email: str, company: str, website: str, status: str, error: str = "") -> None:
    exists = log_path.exists()
    with log_path.open("a", encoding="utf-8", newline="") as f:
        fields = ["email", "company", "website", "status", "error"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {"email": email, "company": company, "website": website, "status": status, "error": error}
        )


def build_company_email(company: str) -> tuple[str, str]:
    subject = f"Python / Full-Stack Engineer Inquiry – Muhammed Sahal ({company})"
    body = (
        f"Dear {company} Team,\n\n"
        f"I hope you are doing well. I am Muhammed Sahal, a Full-Stack & Python Engineer (Django, FastAPI, PostgreSQL, "
        f"React/Next.js, Docker, AWS) with 2+ years of production experience building scalable web platforms, "
        f"RESTful APIs, real-time dashboards, and AI/LLM integrations.\n\n"
        f"I came across {company} and would love to explore any Python or Full-Stack engineering opportunities on your team.\n\n"
        f"Key Highlights:\n"
        f"- Built and maintained Django/FastAPI backends and real-time POS & analytics dashboards at GINGR Technologies "
        f"(25% faster dashboard response, 30% lower API latency).\n"
        f"- Designed and deployed GINGR CRM end to end (FastAPI, PostgreSQL, Next.js, LLM integrations, Docker, AWS S3).\n"
        f"- Implemented secure JWT authentication and Role-Based Access Control (RBAC) across multi-role systems.\n\n"
        f"I have attached my tailored Python CV for your review. You can also view my work here:\n"
        f"- GitHub: https://github.com/sahalnp\n"
        f"- LinkedIn: https://linkedin.com/in/muhammed-sahal\n"
        f"- Portfolio: https://sahal-porfolio.vercel.app\n\n"
        f"Best regards,\n"
        f"Muhammed Sahal\n"
        f"8921018932 | npmuhammedsahal@gmail.com"
    )
    return subject, body


def run_outreach(
    companies_csv: Path = DEFAULT_COMPANIES_CSV,
    log_path: Path = DEFAULT_COMPANY_SENT_LOG,
    dry_run: bool = True,
    delay_seconds: float = 15.0,
    notify_self: bool = False,
    custom_company: str = "",
    env_file: Path | None = None,
) -> tuple[dict[str, int], list[dict[str, str]]]:
    if env_file:
        load_env_file(env_file)
    else:
        load_env_file(DEFAULT_LOCAL_ENV)
        load_env_file(DEFAULT_BACKEND_ENV)

    serper_key = os.environ.get("SERPER_API_KEY", "").strip()
    if serper_key:
        discovered = discover_companies(serper_key, custom_company=custom_company)
        existing_rows: list[dict[str, str]] = []
        seen_emails: set[str] = set()
        if companies_csv.exists():
            with companies_csv.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    existing_rows.append(row)
                    seen_emails.add((row.get("email") or "").strip().lower())
        added = 0
        for c in discovered:
            if c["email"].lower() not in seen_emails:
                seen_emails.add(c["email"].lower())
                existing_rows.append(c)
                added += 1
        fields = ["email", "company", "website", "company_summary"]
        with companies_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for r in existing_rows:
                writer.writerow({k: r.get(k, "") for k in fields})
        print(f"[COMPANY DISCOVERY] Found {len(discovered)} companies with emails, added {added} new.")

    if not companies_csv.exists():
        print("[COMPANY] No companies.csv found.")
        return {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}, []

    sender = os.environ.get("GMAIL", "npmuhammedsahal@gmail.com").strip()
    app_password = ""
    if not dry_run:
        sender, app_password = resolve_credentials(env_file)

    sent_emails = load_sent_company_emails(log_path)
    stats = {"sent": 0, "skipped": 0, "failed": 0, "previewed": 0}
    run_results: list[dict[str, str]] = []

    with companies_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    for idx, row in enumerate(rows):
        email = (row.get("email") or "").strip()
        company = (row.get("company") or "").strip()
        website = (row.get("website") or "").strip()
        summary = (row.get("company_summary") or "").strip()
        if not email or not company:
            stats["skipped"] += 1
            continue
        if email.lower() in sent_emails:
            print(f"[SKIP] Already contacted {email} ({company})")
            stats["skipped"] += 1
            continue

        subject, body = build_company_email(company)
        cv_pdf = generate_python_cv_for_company(company, summary, DEFAULT_GENERATED_CVS_DIR)

        if dry_run:
            print(f"[DRY RUN] To: {email} | Company: {company} | CV: {cv_pdf.name}")
            stats["previewed"] += 1
            continue

        try:
            msg = build_message(sender=sender, recipient=email, subject=subject, body=body, cv_path=cv_pdf)
            send_via_gmail(sender=sender, app_password=app_password, msg=msg)
            append_company_log(log_path, email, company, website, status="sent")
            sent_emails.add(email.lower())
            stats["sent"] += 1
            run_results.append(
                {
                    "status": "SENT",
                    "company": company,
                    "role": "Python / Full-Stack Inquiry",
                    "email": email,
                    "cv": cv_pdf.name,
                    "error": "",
                }
            )
            print(f"[SENT] {email} | {company}")
            if delay_seconds > 0 and idx < len(rows) - 1:
                time.sleep(delay_seconds)
        except Exception as exc:
            append_company_log(log_path, email, company, website, status="failed", error=str(exc))
            stats["failed"] += 1
            run_results.append(
                {
                    "status": "FAILED",
                    "company": company,
                    "role": "Python / Full-Stack Inquiry",
                    "email": email,
                    "cv": cv_pdf.name,
                    "error": str(exc),
                }
            )
            print(f"[FAILED] {email} | {company} -> {exc}")

    if not dry_run and notify_self:
        report_to = resolve_report_email(env_file, fallback=sender)
        send_run_summary_email(
            sender,
            app_password,
            stats,
            run_results,
            summary_prefix="[Company Email Sending]",
            recipient=report_to,
            heading="Company CV Send",
        )
        print(f"[NOTIFY] Company outreach summary sent to {report_to}")

    return stats, run_results


def main() -> None:
    parser = argparse.ArgumentParser(description="IT Company Discovery & Python CV Outreach")
    parser.add_argument("--company", default="", help="Optional specific company name to search")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--send", action="store_true", help="Actually send emails (omit for dry-run)")
    parser.add_argument("--notify-self", action="store_true", help="Send HTML table summary to your Gmail")
    args = parser.parse_args()

    stats, _ = run_outreach(
        dry_run=not args.send,
        delay_seconds=args.delay,
        notify_self=args.notify_self,
        custom_company=args.company,
    )
    print("\nSummary:", stats)


if __name__ == "__main__":
    main()
