"""Cross-platform automation runner for Linux, macOS, and Windows."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "cron.log"


def send_os_notification(title: str, message: str) -> None:
    """Send a best-effort desktop notification on Linux, macOS, or Windows."""
    system = platform.system()
    try:
        if system == "Linux" and shutil.which("notify-send"):
            env = os.environ.copy()
            env.setdefault("DISPLAY", ":0")
            if hasattr(os, "getuid"):
                env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")
            subprocess.run(["notify-send", title, message], env=env, check=False)
        elif system == "Darwin" and shutil.which("osascript"):
            script = f'display notification "{message}" with title "{title}"'
            subprocess.run(["osascript", "-e", script], check=False)
        elif system == "Windows" and shutil.which("powershell"):
            ps_script = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$n = New-Object System.Windows.Forms.NotifyIcon;"
                "$n.Icon = [System.Drawing.SystemIcons]::Information;"
                f"$n.BalloonTipTitle = '{title}';"
                f"$n.BalloonTipText = '{message}';"
                "$n.Visible = $true; $n.ShowBalloonTip(5000);"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=False)
    except Exception:
        pass


def run_step(cmd: list[str], log_file) -> int:
    """Run a subprocess, streaming output to both console and log_file."""
    proc = subprocess.Popen(
        cmd,
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        log_file.write(line)
        log_file.flush()
    return proc.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run job discovery and application emailer")
    parser.add_argument("--delay", type=float, default=15.0, help="Seconds between emails")
    parser.add_argument("--max-send", type=int, default=0, help="Max emails per run (0 for unlimited)")
    parser.add_argument("--dry-run", action="store_true", help="Preview without sending emails")
    args = parser.parse_args()

    py = sys.executable
    with LOG_PATH.open("a", encoding="utf-8") as log_file:
        header = f"=== Automation Run ({platform.system()}): {datetime.now(timezone.utc).isoformat()} ===\n"
        sys.stdout.write(header)
        log_file.write(header)

        rc1 = run_step([py, str(BASE_DIR / "job_finder.py")], log_file)
        email_cmd = [
            py,
            str(BASE_DIR / "emailer.py"),
            "--delay",
            str(args.delay),
            "--max-send",
            str(args.max_send),
        ]
        if not args.dry_run:
            email_cmd.extend(["--send", "--notify-self"])

        rc2 = run_step(email_cmd, log_file)

    if not args.dry_run:
        send_os_notification(
            "Job Emailer Finished",
            "Check your Gmail or job_emailer/cron.log for the run summary.",
        )
    return rc1 or rc2


if __name__ == "__main__":
    raise SystemExit(main())
