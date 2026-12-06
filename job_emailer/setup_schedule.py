"""Cross-platform schedule installer for Linux (cron), macOS (launchd/cron), and Windows (Task Scheduler)."""

from __future__ import annotations

import argparse
import platform
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RUNNER_PATH = BASE_DIR / "run_automation.py"


def normalize_os(choice: str) -> str:
    val = choice.strip().lower()
    if val == "auto":
        sys_name = platform.system().lower()
        if sys_name == "darwin":
            return "macos"
        if sys_name in ("linux", "windows"):
            return sys_name
        raise ValueError(f"Unsupported OS: {platform.system()}")
    if val in ("linux", "macos", "windows"):
        return val
    raise ValueError("OS must be one of: auto, linux, macos, windows")


def build_schedule_commands(target_os: str, times: list[str], python_exe: str | None = None) -> list[str]:
    """Return human-readable/executable scheduling commands for the selected OS."""
    py = python_exe or sys.executable
    if target_os in ("linux", "macos"):
        hours = ",".join(str(int(t.split(":")[0])) for t in times)
        minute = str(int(times[0].split(":")[1]))
        return [f'{minute} {hours} * * * "{py}" "{RUNNER_PATH}"']

    # Windows Task Scheduler commands
    cmds: list[str] = []
    for idx, t in enumerate(times, start=1):
        task_name = f"JobEmailer_{idx}"
        cmds.append(
            f'schtasks /Create /F /SC DAILY /TN "{task_name}" '
            f'/TR "\\"{py}\\" \\"{RUNNER_PATH}\\"" /ST {t}'
        )
    return cmds


def install_schedule(target_os: str, times: list[str]) -> None:
    cmds = build_schedule_commands(target_os, times)
    if target_os in ("linux", "macos"):
        existing = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        lines = [
            ln for ln in (existing.stdout.splitlines() if existing.returncode == 0 else [])
            if str(RUNNER_PATH) not in ln and "run_nightly.sh" not in ln
        ]
        lines.extend(cmds)
        subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)
        print(f"[OK] Installed {target_os} cron schedule:")
        for c in cmds:
            print(" ", c)
    else:
        for c in cmds:
            subprocess.run(c, shell=True, check=True)
        print("[OK] Installed Windows Task Scheduler tasks:")
        for c in cmds:
            print(" ", c)


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up automatic job emailer schedule for your OS")
    parser.add_argument(
        "--os",
        dest="target_os",
        choices=["auto", "linux", "macos", "windows"],
        default="auto",
        help="Target OS (defaults to auto-detect)",
    )
    parser.add_argument(
        "--times",
        default="10:00,22:00",
        help="Comma-separated 24h HH:MM times to run daily (default: 10:00,22:00)",
    )
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="Print the schedule commands without installing them",
    )
    args = parser.parse_args()

    resolved_os = normalize_os(args.target_os)
    times = [t.strip() for t in args.times.split(",") if t.strip()]

    if args.print_only:
        print(f"Detected/Selected OS: {resolved_os}")
        for cmd in build_schedule_commands(resolved_os, times):
            print(cmd)
    else:
        install_schedule(resolved_os, times)


if __name__ == "__main__":
    main()
