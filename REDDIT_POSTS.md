# Post 1: r/SideProject (755K)

## Title
I built a free, self-hosted tool that extracts deadlines and lessons from my chaotic WhatsApp study group

## Body
I'm in a WhatsApp study group for German B1 — ~30 people, 200+ messages a day in mixed Darija/French/German/English. The teacher posts homework, topics, and exam dates there. Important stuff gets buried in minutes.

I tried everything: pinning messages, separate groups, manual notes. Nothing stuck.

So I built a Python tool that:

1. Scrapes the WhatsApp group via WhatsApp Web (Playwright)
2. Sends messages through AI (OpenRouter free model) that extracts: deadlines, lessons, events, warnings
3. Generates a dark-themed HTML dashboard with search, topic grouping, and source links
4. Updates every 4 hours automatically
5. Serves on my phone over WiFi

**What makes it different:**
- Every extracted item links back to the original WhatsApp message — you click "View sources" and see exactly which message it came from. No black box.
- Free. No subscription, no API key costs. Uses free-tier AI.
- Self-hosted. Your data stays on your machine.
- Works with mixed languages (Arabic, French, German, English).

**Tech stack:** Python, Playwright, OpenRouter (free), HTML/JS. Runs on Windows (easily portable).

**Looking for:**
- Does this resonate with anyone else in busy WhatsApp groups?
- What would you add or change?
- Anyone else tried solving this?

Screenshot: [attach screenshot of dashboard — deadlines tab + sources expanded]
GitHub: [link after pushing]

---

## Flair: "Built"
## Best time: Saturday 10AM EST or Tuesday 2PM EST


# Post 2: r/AlphaandBetaUsers (37K)

## Title
[Beta] Free WhatsApp group dashboard — extracts deadlines, lessons, events from chat with source verification

## Body
Hey everyone. I built a tool for my own problem: my German B1 study group is 200+ messages/day in mixed languages and I kept missing deadlines and homework topics.

**What it does:**
- Scrapes WhatsApp Web for new messages
- Uses free AI (OpenRouter) to extract: deadlines with urgency, lessons grouped by topic, events with dates, warnings
- Generates a searchable, mobile-friendly HTML dashboard
- Every item has clickable sources — you see the original WhatsApp message
- Auto-updates every 4 hours

**Who it's for:**
- Anyone in busy WhatsApp groups (study groups, class groups, community groups)
- Language learners in WhatsApp groups
- Students drowning in group chat noise

**What's NOT included (yet):**
- Image processing (harder than it looks on free APIs — coming later)
- Cloud sync (self-hosted only for now)
- Telegram/Discord notifications

**Feedback I need:**
1. Does the concept click? Would you use this?
2. What's missing for YOUR use case?
3. Is the UI clear? Confusing parts?

Live demo: http://192.168.11.115:8080 (on same WiFi)
GitHub: [link]

---

## Flair: "Beta"
## Best time: Any time


# Post 3: r/selfhosted (500K+)

## Title
Self-hosted WhatsApp group dashboard that extracts deadlines and lessons via AI — all free, all local

## Body
I built a self-hosted dashboard for my WhatsApp study group (German B1, 30 people, 200+ msg/day). It scrapes WhatsApp Web, runs messages through free-tier AI, and produces a searchable HTML dashboard.

**Stack:**
- Playwright for WhatsApp Web scraping
- OpenRouter free model for text extraction
- Python for the pipeline
- Pure HTML/JS dashboard (no frameworks, no build step)
- WiFi server (serve from laptop, view on phone)

**Key design decisions:**
- **Source verification first:** Every extracted item links back to the original WhatsApp message. You click, you see the exact text. No mystery AI.
- **Free APIs only:** OpenRouter free tier handles text well. No subscription needed.
- **Resumable scraping:** Saves progress, doesn't re-scrape everything on restart.
- **Self-contained:** Single Python script runs the whole pipeline. One `python main.py` does everything.

**Running on:** Windows 11 laptop (should be portable to any Linux box with minimal changes)

**Missing / Roadmap:**
- Docker container
- Multi-group support
- Image/vision processing (Gemini free tier is 20/day — need to figure out batching)

**Questions for the sub:**
- Anyone else scraping WhatsApp? What's your approach?
- Containerization tips for Playwright?
- Any free vision APIs worth trying for image extraction?

GitHub: [link]

---

## Flair: "Project"
## Best time: Weekend mornings


# Post 4: r/languagelearning (1M+)

## Title
If your language study group is chaotic, here's what helped me (and what didn't)

## Body
I'm studying for German B1 and my WhatsApp study group has ~30 people. The teacher posts homework, topics, and exam dates there. But with 200+ messages a day in Darija/French/German/English, I was constantly missing things.

Here's what I tried:

**What didn't work:**
- A separate homework-only group (people wouldn't use it)
- Pinning messages (gets overridden)
- Taking notes manually (too much, unsustainable)

**What worked:**
- Asking the teacher to use a consistent format for homework posts (e.g., "HW: [topic] due [date]")
- **Built a tool** that automatically reads the group and extracts deadlines/lessons into a dashboard with source links (open source, self-hosted, free)
- Checking the dashboard every morning instead of scrolling 200+ messages

**What helped most:** Being able to click any extracted item and see the original WhatsApp message it came from. That trust makes the difference between "AI guess" and "useful assistant."

Not selling anything — genuinely interested if others in language study groups have found good workflows? The tool I built is on GitHub if anyone wants to check it out: [link]

---

## Tip: Don't lead with the tool. Lead with the problem.
## Best time: Any time
