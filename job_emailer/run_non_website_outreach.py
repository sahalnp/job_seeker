"""Cross-platform runner for non-website business outreach (scheduled once daily, up to 25/day)."""

from __future__ import annotations

import argparse
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from run_automation import run_step, send_os_notification

BASE_DIR = Path(__file__).resolve().parent
NON_WEB_LOG_PATH = BASE_DIR / "non_website_cron.log"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run non-website business outreach")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--max-send", type=int, default=25, help="Max emails per day")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    args = parser.parse_args()

    cmd = [
        sys.executable,
        str(BASE_DIR / "non_website_business_outreach.py"),
        "--delay",
        str(args.delay),
        "--max-send",
        str(args.max_send),
    ]
    if not args.dry_run:
        cmd.extend(["--send", "--notify-self"])

    with NON_WEB_LOG_PATH.open("a", encoding="utf-8") as log_file:
        header = f"=== Non Website Company Run ({platform.system()}): {datetime.now(timezone.utc).isoformat()} ===\n"
        sys.stdout.write(header)
        log_file.write(header)
        rc = run_step(cmd, log_file)

    if not args.dry_run:
        send_os_notification(
            "Non Website Company Outreach Finished",
            "Check your Gmail [Non Website Company] summary or non_website_cron.log.",
        )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
