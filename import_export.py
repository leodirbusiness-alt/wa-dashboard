"""
import_export.py — Converts WhatsApp exported chat (.txt) into messages.json
so the existing processor + dashboard pipeline works unchanged.

Usage:
  python import_export.py path/to/_chat.txt

Then:
  python main.py --process
"""
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

# ── Config ──
DATA_DIR = Path(__file__).parent / "data"
INPUT_TXT = sys.argv[1] if len(sys.argv) > 1 else str(DATA_DIR / "_chat.txt")
OUTPUT_JSON = DATA_DIR / "messages.json"

# WhatsApp export line format:
#   28/06/2026, 14:32 - Sender Name: Message text
PATTERN = re.compile(
    r"^(\d{2}/\d{2}/\d{4}), (\d{2}:\d{2}) - ([^:]+): (.+)$"
)


def parse_export(filepath: str) -> list[dict]:
    """Parse WhatsApp export .txt into messages list matching processor schema."""
    messages = []
    current = None

    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            m = PATTERN.match(line)
            if m:
                # Save previous message
                if current:
                    messages.append(current)

                date_str, time_str, sender, text = m.groups()

                # Convert date to DD.MM.YYYY format like scraper uses
                try:
                    dt = datetime.strptime(date_str, "%d/%m/%Y")
                    inferred_date = dt.strftime("%d.%m.%Y")
                except ValueError:
                    inferred_date = date_str

                current = {
                    "text": text,
                    "sender": sender.strip(),
                    "time": time_str,
                    # Store full date for reference
                    "_inferred_date": inferred_date,
                    "date": date_str,
                }
            elif current and line:
                # Continuation of multi-line message
                current["text"] += "\n" + line

    if current:
        messages.append(current)

    return messages


def main():
    input_path = Path(INPUT_TXT)
    if not input_path.exists():
        print(f"[import_export] File not found: {input_path}")
        print(f"[import_export] Export from WhatsApp Web: ⋮ → More → Export chat → Without media")
        sys.exit(1)

    print(f"[import_export] Reading: {input_path}")
    messages = parse_export(str(input_path))
    print(f"[import_export] Parsed {len(messages)} messages")

    # Wrap in same format as scraper's messages.json
    data = {
        "group_name": "Deutsch mit frau khaoula vorbereitung B1",
        "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(messages),
        "messages": messages,
    }

    DATA_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[import_export] Saved {len(messages)} messages → {OUTPUT_JSON}")
    print()
    print(f"   Next step: python main.py --process")
    print(f"   (--process skips scraping, runs Gemini + dashboard)")


if __name__ == "__main__":
    main()
