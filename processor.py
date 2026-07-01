"""
processor.py — Reads raw messages.json, sends to LLM,
extracts structured data (deadlines, lessons, events) into structured.json

Handles mixed Darija/French/German/English messages.
Supports Gemini, Groq, and OpenRouter providers.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from config import (
    LLM_PROVIDER, GROQ_API_KEY, GROQ_MODEL,
    OPENROUTER_API_KEY, OPENROUTER_MODEL,
    GEMINI_API_KEY, GEMINI_MODEL,
    MESSAGES_JSON, STRUCTURED_JSON
)

# Try importing Gemini SDK (optional — only needed for Gemini provider)
try:
    import google.generativeai as genai
    _HAS_GEMINI = True
except ImportError:
    _HAS_GEMINI = False

# ── LLM config ──
# Configure the selected provider
if LLM_PROVIDER == "gemini":
    if not _HAS_GEMINI:
        print("[processor] google-generativeai not installed. Run: pip install google-generativeai")
        print("[processor] Falling back to OpenRouter.")
        LLM_PROVIDER = "openrouter"
    elif not GEMINI_API_KEY:
        print("[processor] GEMINI_API_KEY not set. Falling back to OpenRouter.")
        LLM_PROVIDER = "openrouter"
    else:
        genai.configure(api_key=GEMINI_API_KEY)
        LLM_MODEL = GEMINI_MODEL
        print(f"[processor] Using Gemini / {LLM_MODEL}")

if LLM_PROVIDER == "openrouter":
    LLM_API_KEY = OPENROUTER_API_KEY or os.environ.get("OPENROUTER_API_KEY", "")
    LLM_API_URL = "https://openrouter.ai/api/v1/chat/completions"
    LLM_MODEL = OPENROUTER_MODEL
    if not LLM_API_KEY:
        print("[processor] OPENROUTER_API_KEY not set. Falling back to Groq.")
        LLM_PROVIDER = "groq"
    else:
        print(f"[processor] Using OpenRouter / {LLM_MODEL}")

if LLM_PROVIDER not in ("gemini", "openrouter"):
    # Default to Groq
    LLM_PROVIDER = "groq"
    LLM_API_KEY = GROQ_API_KEY
    LLM_API_URL = "https://api.groq.com/openai/v1/chat/completions"
    LLM_MODEL = GROQ_MODEL
    print(f"[processor] Using Groq / {LLM_MODEL}")

# Always configure Gemini for vision (even when text uses Groq)
if _HAS_GEMINI and GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    if LLM_PROVIDER != "gemini":
        print(f"[processor] Gemini configured for vision ({GEMINI_MODEL})")

SYSTEM_PROMPT = """
You are a school assistant helping a student organize messages from a WhatsApp study group for German B1 (Deutsch mit frau khaoula vorbereitung B1).
Messages are in a mix of Darija (Moroccan Arabic in Latin script), French, German, and English.
Your job is to extract ALL useful information as structured JSON.

Each message starts with [MSG-N] where N is the message number. When you extract an item,
include the source_ids array with the MSG numbers of the messages that support it —
so the user can verify the original text.

CRITICAL: Never use "unspecified", "?" or "unknown" for any field. If a date isn't explicitly
mentioned, infer it from context: look at surrounding messages, use relative clues
("diese Woche", "nächste Woche", "demain", "aujourd'hui", "morgen", etc.), or
use the message timestamp to make a reasonable guess. It's better to give
an approximate date than "unspecified".

Return ONLY a valid JSON object with this exact structure, no explanation, no markdown:

{
  "deadlines": [
    {
      "source_ids": [1, 5, 12],
      "subject": "Deutsch B1 | Grammatik | Sprechen | Schreiben | Lesen | Hören | Prüfung | Hausaufgabe",
      "title": "short description of the task/exam/submission",
      "due_date": "date or approximate date — NEVER 'unspecified'",
      "details": "extra context",
      "urgency": "high | medium | low"
    }
  ],
  "lessons": [
    {
      "source_ids": [3, 7],
      "subject": "Deutsch B1 | Grammatik | Sprechen | Schreiben | Lesen | Hören | Thema ...",
      "topic": "what was taught or assigned to study — be specific, include Thema number if mentioned",
      "date": "date or approximate date — NEVER 'unspecified'",
      "details": "extra info, grammar points, vocabulary"
    }
  ],
  "events": [
    {
      "source_ids": [8],
      "subject": "Deutsch B1 | Aktivität | Ausflug | Feier | Unterricht",
      "title": "event name or description",
      "date": "date or approximate date — NEVER 'unspecified'",
      "location": "where it takes place, if mentioned",
      "details": "what, where, any conditions"
    }
  ],
  "warnings": [
    {
      "source_ids": [10, 15],
      "message": "things the student might be behind on or missing — be specific",
      "subject": "Deutsch B1 | Grammatik | etc.",
      "urgency": "high | medium | low"
    }
  ]
}

Rules:
- If a message is casual chat (greetings, jokes, reactions, "d'acc", "ok", thanks), skip it entirely.
- Include source_ids pointing to the original [MSG-N] numbers that support each item. Be precise — only include messages that actually contain the information.
- Always include a subject field — categorize into: Deutsch B1, Grammatik, Sprechen, Schreiben, Lesen, Hören, Prüfung, Hausaufgabe, Thema, Aktivität, etc.
- For 'due_date' and 'date': extract exact dates (DD/MM/YYYY) if available. Otherwise use relative: "morgen", "diese Woche", "nächste Woche", "Montag", "Dienstag", etc.
  If the message itself gives no date clue, use the message timestamp to assign a reasonable date.
- For deadlines: due_date is WHEN IT'S DUE, not when it was announced.
- Urgency: HIGH = due within 3 days or explicitly marked urgent. MEDIUM = due within a week. LOW = everything else.
- Keep titles/topics in the original language — do not translate.
- If nothing found for a category, return empty array [].
"""


def call_llm(prompt: str) -> str | None:
    """Call the configured LLM (Gemini, Groq, or OpenRouter)."""
    if LLM_PROVIDER == "gemini":
        try:
            model = genai.GenerativeModel(
                LLM_MODEL,
                system_instruction=SYSTEM_PROMPT.strip(),
            )
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            print(f"[processor] Gemini call failed: {e}")
            return None

    # OpenAI-compatible API (Groq / OpenRouter)
    data = json.dumps({
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT.strip()},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 8192,
    }).encode()

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "WADashboard/1.0",
    }
    if LLM_PROVIDER == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/wa-dashboard"
        headers["X-Title"] = "WA Dashboard"

    # Retry with backoff on rate limit (429)
    for attempt in range(3):
        req = urllib.request.Request(LLM_API_URL, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                result = json.loads(resp.read())
                return result["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code == 429:
                wait = 30 * (attempt + 1)
                print(f"[processor] Rate limited (429), waiting {wait}s... (attempt {attempt+1}/3)")
                time.sleep(wait)
                continue
            print(f"[processor] LLM API error {e.code}: {body[:300]}")
            return None
        except Exception as e:
            print(f"[processor] LLM call failed: {e}")
            return None

    print(f"[processor] LLM failed after 3 retries (rate limit)")
    return None


IMAGE_PROMPT = """
You are a school assistant. This is an image from a WhatsApp study group for German B1.
The image may contain: handwritten notes, exam schedules, homework instructions, textbook pages,
whiteboard photos, or any other educational content.

Extract ALL useful information from this image as structured JSON. Read any text visible in the image,
including handwriting, printed text, dates, times, names, topics, and instructions.

Return ONLY a valid JSON object with this exact structure, no explanation, no markdown:
{
  "extracted_text": "all text you can read from the image",
  "deadlines": [{"title": "...", "due_date": "...", "subject": "Deutsch B1 | ...", "urgency": "high|medium|low", "details": "..."}],
  "lessons": [{"topic": "...", "date": "...", "subject": "Deutsch B1 | ...", "details": "..."}],
  "events": [{"title": "...", "date": "...", "location": "...", "subject": "Deutsch B1 | ...", "details": "..."}],
  "warnings": [{"message": "...", "subject": "Deutsch B1 | ...", "urgency": "high|medium|low"}]
}

Rules:
- Read ALL text in the image, even partial or blurry text
- If you can read a date, include it. If not, use "unspecified"
- Keep text in the original language (German, French, Darija, etc.)
- If the image is just a selfie or irrelevant photo, return all empty arrays
- If nothing useful is found, return all empty arrays
"""


def call_llm_vision(image_path: str, retries: int = 3) -> str | None:
    """Call Gemini with an image for vision extraction. Retries on rate limit."""
    if not GEMINI_API_KEY:
        print("[processor] No Gemini API key for vision")
        return None

    try:
        import PIL.Image
        img = PIL.Image.open(image_path)
        model = genai.GenerativeModel(
            GEMINI_MODEL,
            system_instruction=IMAGE_PROMPT.strip(),
        )

        for attempt in range(retries):
            try:
                response = model.generate_content([IMAGE_PROMPT, img])
                return response.text
            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "quota" in err_str.lower():
                    wait = 60 * (attempt + 1)
                    print(f"[processor]   Rate limited, waiting {wait}s (attempt {attempt+1}/{retries})...")
                    time.sleep(wait)
                else:
                    print(f"[processor]   Gemini vision error: {e}")
                    return None

        print(f"[processor]   Failed after {retries} retries")
        return None

    except ImportError:
        print("[processor] PIL not installed. Run: pip install Pillow")
        return None
    except Exception as e:
        print(f"[processor] Gemini vision call failed: {e}")
        return None


def extract_from_images(messages: list) -> dict:
    """Process image messages through Gemini Vision.

    Uses a separate Gemini provider setting so text can go through Groq
    while images use Gemini Vision (the only free vision API).
    """
    # Always use Gemini for vision (Groq/OpenRouter don't support images)
    if not GEMINI_API_KEY:
        print("[processor] Skipping image extraction (no Gemini API key)")
        return {"deadlines": [], "lessons": [], "events": [], "warnings": []}

    # Find messages with images (skip tiny files < 1KB — broken blob URL saves)
    image_msgs = []
    skipped = 0
    for i, msg in enumerate(messages):
        if msg.get("image_file") and os.path.exists(msg["image_file"]):
            fsize = os.path.getsize(msg["image_file"])
            if fsize < 1024:
                skipped += 1
                continue
            image_msgs.append((i, msg))

    if skipped:
        print(f"[processor] Skipped {skipped} broken images (<1KB)")
    if not image_msgs:
        print("[processor] No valid images found to process")
        return {"deadlines": [], "lessons": [], "events": [], "warnings": []}

    print(f"[processor] Processing {len(image_msgs)} images through Gemini Vision...")

    merged = {"deadlines": [], "lessons": [], "events": [], "warnings": []}
    processed = 0

    for msg_idx, msg in image_msgs:
        img_path = msg["image_file"]
        sender = msg.get("sender", "Unknown")
        date = msg.get("date", "")
        caption = msg.get("caption", "")

        safe_sender = sender.encode("ascii", "replace").decode("ascii")
        print(f"[processor] Image {processed+1}/{len(image_msgs)}: {img_path} (from {safe_sender})")

        response = call_llm_vision(img_path)
        if not response:
            print(f"[processor]   Failed to process image")
            continue

        # Parse JSON response
        clean = response.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        clean = clean.strip().rstrip("```").strip()

        try:
            result = json.loads(clean)
        except json.JSONDecodeError:
            print(f"[processor]   Failed to parse JSON from image")
            continue

        # Add source info and merge
        for category in ["deadlines", "lessons", "events", "warnings"]:
            for item in result.get(category, []):
                # Add image source reference
                item["sources"] = [{
                    "text": caption or result.get("extracted_text", "[image]")[:200],
                    "meta": f"[{date}] {sender} [image]",
                    "id": str(msg_idx),
                }]
                if not item.get("date") and date:
                    item["date"] = date
                if not item.get("due_date") and date and category == "deadlines":
                    item["due_date"] = date

            merged[category].extend(result.get(category, []))

        processed += 1
        # Rate limit: Gemini free tier = 5 requests/min for vision
        # Wait 15s between images to stay under limit
        if processed < len(image_msgs):
            time.sleep(15)

    print(f"[processor] Image extraction: {len(merged['deadlines'])} deadlines, "
          f"{len(merged['lessons'])} lessons, {len(merged['events'])} events, "
          f"{len(merged['warnings'])} warnings")

    return merged


def parse_wa_time(time_str: str) -> tuple | None:
    """Parse WA time string like '1:40 AM', '10:01 PM', 'Edited1:16 AM' into (hour_24, minute)."""
    t = time_str.strip()
    if t.lower().startswith("edited"):
        t = t[len("edited"):].strip()
    import re
    m = re.match(r'(\d{1,2}):(\d{2})\s*(AM|PM|am|pm)?', t)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2))
    ampm = (m.group(3) or "AM").upper()
    if ampm == "PM" and hour != 12:
        hour += 12
    elif ampm == "AM" and hour == 12:
        hour = 0
    return (hour, minute)


def infer_message_dates(messages: list, scraped_at_str: str):
    """Infer dates for each message based on time rollovers and scrape timestamp.
    Modifies messages in-place, adding '_inferred_date' key.
    """
    import datetime

    try:
        now = datetime.datetime.strptime(scraped_at_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        now = datetime.datetime.now()

    # Parse times for all messages
    parsed = []
    for i, msg in enumerate(messages):
        pt = parse_wa_time(msg.get("time", ""))
        if pt:
            parsed.append((i, pt[0], pt[1]))
        else:
            parsed.append((i, None, None))

    # Walk from newest (index 0) to oldest (end). Assign dates going backwards.
    dates = [None] * len(messages)
    dates[0] = now.date()

    for i in range(1, len(messages)):
        prev_h, prev_m = parsed[i - 1][1], parsed[i - 1][2]
        curr_h, curr_m = parsed[i][1], parsed[i][2]

        if prev_h is None or curr_h is None:
            dates[i] = dates[i - 1]
            continue

        prev_total = prev_h * 60 + prev_m
        curr_total = curr_h * 60 + curr_m

        # Detect day boundary:
        # 1. PM -> AM transition (prev >= 6PM, curr <= 6AM)
        # 2. curr time >= 6h AFTER prev time (wraparound)
        if curr_total - prev_total >= 360:  # 6h gap -> prev day
            dates[i] = dates[i - 1] - datetime.timedelta(days=1)
        elif prev_total >= 660 and curr_total <= 120:  # 11PM-2AM range
            dates[i] = dates[i - 1]
        elif curr_total > prev_total:
            dates[i] = dates[i - 1]
        else:
            dates[i] = dates[i - 1]

    # Store inferred dates
    date_count = 0
    for i, msg in enumerate(messages):
        if dates[i]:
            msg["_inferred_date"] = dates[i].strftime("%d.%m.%Y")
            date_count += 1
        else:
            msg["_inferred_date"] = ""

    print(f"[processor] Inferred dates for {date_count} messages")
    # Log unique dates found
    unique_dates = sorted(set(
        dates[i].strftime("%d.%m.%Y") for i in range(len(dates))
        if dates[i]
    ))
    print(f"[processor] Date range: {unique_dates[0] if unique_dates else '?'} to {unique_dates[-1] if unique_dates else '?'} ({len(unique_dates)} days)")


def extract_structured(messages_file=None) -> dict | None:
    """Read messages.json and send to Groq for extraction."""
    src = messages_file or MESSAGES_JSON
    print(f"[processor] Reading messages from {src}")

    if not os.path.exists(str(src)):
        print(f"[processor] No messages file found at {src}")
        return None

    with open(str(src), "r", encoding="utf-8") as f:
        data = json.load(f)

    messages = data.get("messages", [])
    if not messages:
        print("[processor] No messages to process.")
        return None

    # ── Infer dates for each message from time + scrape timestamp ──
    scraped_at_str = data.get("scraped_at", time.strftime("%Y-%m-%d %H:%M:%S"))
    
    # Check if messages already have dates (from import_export.py)
    has_dates = any(msg.get("_inferred_date") for msg in messages[:5])
    if has_dates:
        print(f"[processor] Messages already have dates — skipping inference")
    else:
        infer_message_dates(messages, scraped_at_str)

    # Format messages with MSG IDs for source tracing
    formatted = []
    msg_map = {}  # msg_id -> {text, meta, id}
    msg_counter = 0
    for msg in messages:
        sender = msg.get("sender", "Unknown")
        text = msg.get("text", "")
        time_str = msg.get("time", "")
        # Use inferred date if available
        inferred_date = msg.get("_inferred_date", "")
        if text:
            msg_counter += 1
            prefix = f"[MSG-{msg_counter}]"
            timestamp = f"{inferred_date} {time_str}" if inferred_date else time_str
            formatted.append(f"{prefix} [{timestamp}] {sender}: {text}")
            msg_map[msg_counter] = {
                "text": text,
                "meta": f"[{timestamp}]" if not inferred_date else f"[{timestamp}] {sender}",
                "id": str(msg_counter),
            }
            # Store sender in meta too
            msg_map[msg_counter]["meta"] = f"[{timestamp}] {sender}"

    # Gemini has 1M token context — no batching needed.
    # Groq/OpenRouter free tier: ~12000 TPM limit, so batch ~70.
    total = len(formatted)
    print(f"[processor] {total} messages to process")

    if LLM_PROVIDER == "gemini":
        # Single batch — Gemini handles everything
        batches = [formatted]
        print(f"[processor] Gemini: single batch ({total} msgs)")
    else:
        BATCH_SIZE = 70
        MAX_BATCHES = 5
        if total <= BATCH_SIZE:
            batches = [formatted]
        else:
            batches = []
            for i in range(total, 0, -BATCH_SIZE):
                start = max(0, i - BATCH_SIZE)
                batch = formatted[start:i]
                batches.append(batch)
            if len(batches) > MAX_BATCHES:
                print(f"[processor] Capping to {MAX_BATCHES} newest batches")
                batches = batches[:MAX_BATCHES]
            print(f"[processor] Split into {len(batches)} batches of ~{BATCH_SIZE} each")

    # Process each batch
    merged = {"deadlines": [], "lessons": [], "events": [], "warnings": []}

    for batch_idx, batch in enumerate(batches):
        is_last = (batch_idx == len(batches) - 1)
        direction = " (most recent)" if batch_idx == 0 else " (older)"
        print(f"[processor] Batch {batch_idx + 1}/{len(batches)}: {len(batch)} msgs{direction}")

        messages_block = "\n---\n".join(batch)
        prompt = messages_block + "\n\nExtract and return the structured JSON now."

        response = call_llm(prompt)
        if not response:
            print(f"[processor] Batch {batch_idx + 1} failed, skipping.")
            continue

        # Rate limit safeguard: wait between batches (only needed for Groq/OpenRouter)
        if batch_idx < len(batches) - 1:
            print(f"[processor] Waiting 45s for rate limit cooldown...")
            time.sleep(45)

        # Parse JSON from response — strip any markdown fences
        clean = response.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        clean = clean.strip().rstrip("```").strip()

        try:
            batch_result = json.loads(clean)
        except json.JSONDecodeError as e:
            print(f"[processor] Failed to parse JSON for batch {batch_idx + 1}: {e}")
            print(f"[processor] Raw: {response[:500]}")
            continue

        # Post-process: map source_ids to actual source text/meta
        for category in ["deadlines", "lessons", "events", "warnings"]:
            for item in batch_result.get(category, []):
                src_ids = item.pop("source_ids", [])
                sources = []
                for sid in src_ids:
                    if sid in msg_map:
                        sources.append(dict(msg_map[sid]))
                if sources:
                    item["sources"] = sources

        # Merge: extend lists, deduplicate by title+date+text similarity
        for key in ["deadlines", "lessons", "events", "warnings"]:
            items = batch_result.get(key, [])
            merged[key].extend(items)
            print(f"[processor]   -> +{len(items)} {key}")

    # Deduplicate merged results
    for key in ["deadlines", "lessons", "events"]:
        seen = set()
        unique = []
        for item in merged[key]:
            t = item.get("title", item.get("topic", item.get("message", "")))
            # Try multiple date field names
            d = item.get("due_date", item.get("date", item.get("details", "")))
            s = item.get("subject", "")
            k = f"{s[:40]}|{t[:60]}|{d[:40]}"
            if k not in seen:
                seen.add(k)
                unique.append(item)
        merged[key] = unique

    # Warnings: dedup by first 80 chars
    seen_w = set()
    unique_w = []
    for w in merged.get("warnings", []):
        k = (w.get("message", "") or "")[:80]
        if k not in seen_w:
            seen_w.add(k)
            unique_w.append(w)
    merged["warnings"] = unique_w

    print(f"[processor] Final (text): {len(merged.get('deadlines',[]))} deadlines, "
          f"{len(merged.get('lessons',[]))} lessons, "
          f"{len(merged.get('events',[]))} events, "
          f"{len(merged.get('warnings',[]))} warnings")

    # ── STEP 2.5: Process images through Gemini Vision ──
    image_results = extract_from_images(messages)

    # Merge image results with text results
    for key in ["deadlines", "lessons", "events", "warnings"]:
        merged[key].extend(image_results.get(key, []))

    # Re-deduplicate after merging image results
    for key in ["deadlines", "lessons", "events"]:
        seen = set()
        unique = []
        for item in merged[key]:
            t = item.get("title", item.get("topic", item.get("message", "")))
            d = item.get("due_date", item.get("date", item.get("details", "")))
            s = item.get("subject", "")
            k = f"{s[:40]}|{t[:60]}|{d[:40]}"
            if k not in seen:
                seen.add(k)
                unique.append(item)
        merged[key] = unique

    seen_w2 = set()
    unique_w2 = []
    for w in merged.get("warnings", []):
        k = (w.get("message", "") or "")[:80]
        if k not in seen_w2:
            seen_w2.add(k)
            unique_w2.append(w)
    merged["warnings"] = unique_w2

    print(f"[processor] Final (text+images): {len(merged.get('deadlines',[]))} deadlines, "
          f"{len(merged.get('lessons',[]))} lessons, "
          f"{len(merged.get('events',[]))} events, "
          f"{len(merged.get('warnings',[]))} warnings")

    # Safety: if Groq returned nothing but we had previous data, keep it
    total_new = sum(len(merged.get(k, [])) for k in ["deadlines","lessons","events","warnings"])
    if total_new == 0 and os.path.exists(str(STRUCTURED_JSON)):
        with open(str(STRUCTURED_JSON), "r", encoding="utf-8") as f:
            prev = json.load(f)
        prev_total = sum(len(prev.get(k, [])) for k in ["deadlines","lessons","events","warnings"])
        if prev_total > 0:
            print(f"[processor] Groq returned empty — keeping previous data ({prev_total} items)")
            return prev

    # Add metadata
    merged["_meta"] = {
        "group_name": data.get("group_name", ""),
        "processed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "message_count": total,
        "model": LLM_MODEL,
    }

    # If completely empty (no previous data and no Groq), at least show raw messages
    if total_new == 0 and formatted:
        print(f"[processor] Building fallback from raw messages ({len(formatted)} msgs)")
        uncategorized = []
        for fp in formatted:
            # fp is like "[MSG-1] [01.06.2026 1:40 AM] Sender: text"
            uncategorized.append({"text": fp, "sources": []})
        merged["uncategorized"] = uncategorized

    # Save
    os.makedirs(os.path.dirname(str(STRUCTURED_JSON)), exist_ok=True)
    with open(str(STRUCTURED_JSON), "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    print(f"[processor] Saved to {STRUCTURED_JSON}")
    return merged


if __name__ == "__main__":
    extract_structured()
