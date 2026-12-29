"""Cross-platform runner for freelance website/app lead outreach (scheduled at 10:30 AM & 10:30 PM)."""

from __future__ import annotations

import argparse
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from run_automation import run_step, send_os_notification

BASE_DIR = Path(__file__).resolve().parent
FREELANCE_LOG_PATH = BASE_DIR / "freelance_cron.log"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run freelance website/app lead discovery & outreach")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending")
    args = parser.parse_args()

    cmd = [sys.executable, str(BASE_DIR / "freelance_outreach.py"), "--delay", str(args.delay)]
    if not args.dry_run:
        cmd.extend(["--send", "--notify-self"])

    with FREELANCE_LOG_PATH.open("a", encoding="utf-8") as log_file:
        header = f"=== Freelance Outreach Run ({platform.system()}): {datetime.now(timezone.utc).isoformat()} ===\n"
        sys.stdout.write(header)
        log_file.write(header)
        rc = run_step(cmd, log_file)

    if not args.dry_run:
        send_os_notification(
            "Freelance Outreach Finished",
            "Check your Gmail summary table or job_emailer/freelance_cron.log.",
        )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
