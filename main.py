"""
main.py — WA School Dashboard orchestrator

Pipeline: scrape -> text processing (OpenRouter) -> dashboard.
No image processing — purely text-based message organization.

Usage:
  python main.py                    # Full pipeline (scrape -> text -> dash)
  python main.py --full             # Full scrape (ALL messages)
  python main.py --process          # Skip scrape, reprocess existing text
  python main.py --dash             # Skip everything, just regenerate HTML
  python main.py --import path.txt  # Import WhatsApp .txt export
"""
import sys
import time
from pathlib import Path

# Import config paths
sys.path.insert(0, str(Path(__file__).parent))
from config import DASHBOARD_HTML, STRUCTURED_JSON


def run_scrape(group_name=None, full=False):
    """Run the WhatsApp scraper."""
    print("\n" + "=" * 50)
    print("STEP 1: SCRAPING" + (" [FULL MODE]" if full else ""))
    print("=" * 50)
    from scraper import scrape_messages
    if group_name:
        msgs = scrape_messages(group_name, full=full)
    else:
        msgs = scrape_messages(full=full)
    return msgs


def run_import(txt_path):
    """Import a WhatsApp .txt export file."""
    print("\n" + "=" * 50)
    print(f"STEP 1: IMPORTING from {txt_path}")
    print("=" * 50)
    from import_export import parse_export
    from config import MESSAGES_JSON
    import json

    input_path = Path(txt_path)
    if not input_path.exists():
        print(f"[import] File not found: {input_path}")
        print(f"[import] Export from WhatsApp: ... -> More -> Export chat -> Without media")
        return None

    print(f"[import] Reading: {input_path}")
    messages = parse_export(str(input_path))
    print(f"[import] Parsed {len(messages)} messages")

    data = {
        "group_name": "WhatsApp Group",
        "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(messages),
        "messages": messages,
    }

    MESSAGES_JSON.parent.mkdir(exist_ok=True)
    with open(str(MESSAGES_JSON), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[import] Saved {len(messages)} messages -> {MESSAGES_JSON}")
    return messages


def run_process():
    """Run the LLM text processor (OpenRouter)."""
    print("\n" + "=" * 50)
    print("STEP 2: TEXT PROCESSING (OpenRouter)")
    print("=" * 50)
    from processor import extract_structured
    return extract_structured()


def run_dashboard():
    """Generate the HTML dashboard."""
    print("\n" + "=" * 50)
    print("STEP 3: DASHBOARD")
    print("=" * 50)
    from dashboard import generate_dashboard
    return generate_dashboard()


def main():
    args = sys.argv[1:]
    group_name = None
    import_path = None

    # Parse flags
    full_mode = "--full" in args
    skip_scrape = "--process" in args or "--dash" in args
    skip_process = "--dash" in args

    # Parse --group flag
    if "--group" in args:
        idx = args.index("--group")
        if idx + 1 < len(args):
            group_name = args[idx + 1]
            args = args[:idx] + args[idx + 2:]

    # Parse --import flag
    if "--import" in args:
        idx = args.index("--import")
        if idx + 1 < len(args):
            import_path = args[idx + 1]
            args = args[:idx] + args[idx + 2:]
            skip_scrape = True

    start = time.time()
    print(f"[main] WA School Dashboard - {time.strftime('%Y-%m-%d %H:%M:%S')}")

    # Step 1: Import or Scrape
    if import_path:
        result = run_import(import_path)
        if not result:
            print("[main] Import failed. Exiting.")
            return
    elif not skip_scrape:
        run_scrape(group_name, full=full_mode)
    else:
        print("\n[main] Skipping scrape (--process or --dash flag)")

    # Step 2: Process text with LLM
    if not skip_process:
        result = run_process()
        if not result:
            print("[main] Processing failed. Dashboard will use existing data if available.")
    else:
        print("\n[main] Skipping LLM processing (--dash flag)")

    # Step 3: Generate dashboard
    if DASHBOARD_HTML.exists() or STRUCTURED_JSON.exists():
        output = run_dashboard()
    else:
        print("\n[main] No data to generate dashboard. Run full pipeline first.")
        output = None

    elapsed = time.time() - start
    print(f"\n{'=' * 50}")
    print(f"DONE in {elapsed:.1f}s")
    print(f"Dashboard: {output}")
    print(f"{'=' * 50}")

    # Try to open in browser
    try:
        import webbrowser
        webbrowser.open(f"file:///{output}")
        print("[main] Opened in browser.")
    except Exception:
        print(f"[main] Open {output} in your browser to view.")


if __name__ == "__main__":
    main()
