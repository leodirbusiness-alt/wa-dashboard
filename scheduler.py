"""
scheduler.py — Runs the WA dashboard pipeline on a schedule.
Default: every 4 hours. Runs scraper, processor, and dashboard.

Usage:
  python scheduler.py              # Every 4 hours
  python scheduler.py --interval 2 # Every 2 hours
"""
import subprocess
import sys
import time
import os
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
MAIN_PY = SCRIPT_DIR / "main.py"
LOG_FILE = SCRIPT_DIR / "data" / "scheduler.log"


def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    LOG_FILE.parent.mkdir(exist_ok=True)
    with open(str(LOG_FILE), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_pipeline():
    """Run the full scrape + process + dashboard pipeline."""
    log("Starting pipeline...")
    try:
        result = subprocess.run(
            [sys.executable, str(MAIN_PY), "--full"],
            capture_output=True,
            text=True,
            timeout=600,
            cwd=str(SCRIPT_DIR),
        )
        output = result.stdout + result.stderr
        # Log key lines
        for line in output.splitlines():
            if any(kw in line for kw in ["DONE", "Final:", "Saved", "ERROR", "failed"]):
                log("  " + line.strip())
        if result.returncode == 0:
            log("Pipeline completed successfully.")
        else:
            log(f"Pipeline failed with code {result.returncode}")
    except subprocess.TimeoutExpired:
        log("Pipeline timed out after 10 minutes.")
    except Exception as e:
        log(f"Pipeline error: {e}")


def main():
    interval_hours = 4
    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--interval" and i + 2 <= len(sys.argv):
            interval_hours = int(sys.argv[i + 2])

    interval_seconds = interval_hours * 3600
    log(f"Scheduler started. Interval: {interval_hours} hours ({interval_seconds}s)")
    log(f"Pipeline: {MAIN_PY}")
    log(f"Log: {LOG_FILE}")

    while True:
        run_pipeline()
        next_run = datetime.now().replace(
            hour=(datetime.now().hour + interval_hours) % 24
        )
        log(f"Next run at {next_run.strftime('%H:%M')} (sleeping {interval_hours}h)")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    main()
