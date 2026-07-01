# WA Dashboard — WhatsApp Group Organizer

Extract deadlines, lessons, events, and warnings from your WhatsApp study groups automatically. Free, self-hosted, with source verification.

![Dashboard screenshot](screenshot.png)

## What it does

1. **Scrapes** your WhatsApp group via WhatsApp Web
2. **Extracts** structured data using free AI (OpenRouter): deadlines with urgency, lessons grouped by topic, events with dates, warnings
3. **Generates** a dark-themed, mobile-responsive HTML dashboard
4. **Auto-updates** every 4 hours
5. **Serves** on your local WiFi for phone access

### Key feature: Source verification

Every extracted item links back to the original WhatsApp message. Click "View sources" and see exactly which message the information came from. No black box AI.

## Quick start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the full pipeline
python main.py

# Or just generate the dashboard from sample data
copy data\sample.json data\structured.json
python main.py --dash
```

Then open `http://localhost:8080` in your browser.

## Dashboard features

- **Dark theme** — easy on the eyes
- **Search** — real-time filtering across all items
- **Topic grouping** — lessons collapse by subject
- **Tabs** — Deadlines / Lessons / Events / Warnings
- **Urgency colors** — red (HIGH), yellow (MEDIUM), green (LOW)
- **Source verification** — click to see original messages
- **Mobile-responsive** — works on phone

## Requirements

- Python 3.10+
- Windows (easily portable to Linux)
- WhatsApp account (for scraping)

## Project structure

```
wa-dashboard/
  main.py        # Pipeline orchestrator
  scraper.py     # WhatsApp Web scraper (Playwright)
  processor.py   # AI text extraction (OpenRouter)
  dashboard.py   # HTML dashboard generator
  serve.py       # Local WiFi server
  scheduler.py   # 4-hour auto-update loop
  config.py      # Settings and API keys
  data/
    sample.json  # Demo data (replace with your own)
```

## Tech stack

- **Python** — entire pipeline
- **Playwright** — WhatsApp Web scraping
- **OpenRouter** (free tier) — AI text extraction
- **Pure HTML/JS** — dashboard client (no frameworks)
- **Windows Task Scheduler** — 4-hour auto-updates

## Roadmap

- Image/vision processing (Gemini free tier = 20/day, need to figure out batching)
- Multi-group support
- Docker container
- Telegram/Discord notifications

## License

MIT
