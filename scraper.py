"""
scraper.py — Scrapes messages from a WhatsApp Web group using Playwright.
Saves raw messages to data/messages.json

Handles DOM virtualization: WA recycles message nodes as you scroll.
We scroll step by step and extract at each position, then deduplicate.
"""
import json
import os
import time
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from config import GROUP_NAME, MESSAGE_LIMIT, DATA_DIR, PHONE_CONFIRM_WAIT

# Use SYSTEM Chrome (not Playwright's old Chromium build)
# This ensures proper phone-banner support for loading old messages
SESSION_DIR = str(DATA_DIR / "wa_session")
OUTPUT_FILE = str(DATA_DIR / "messages.json")


def scrape_messages(group_name: str = GROUP_NAME, limit: int = MESSAGE_LIMIT, full: bool = False) -> list[dict]:
    """Scrape messages from WhatsApp Web.
    
    Args:
        group_name: WhatsApp group name to search for
        limit: Maximum messages to scrape
        full: If True, scrape ALL messages (higher limits, no stale cutoff)
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(SESSION_DIR, exist_ok=True)

    mode = "FULL (all messages)" if full else f"standard (limit={limit})"
    print(f"[scraper] Opening WhatsApp Web... [{mode}]")
    print(f"[scraper] Looking for group: {group_name}")

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=SESSION_DIR,
            headless=False,
            args=["--no-sandbox"],
            viewport={"width": 1200, "height": 800},
        )

        page = browser.pages[0] if browser.pages else browser.new_page()

        # ── IMAGE INTERCEPTION ──
        # Capture WhatsApp's authenticated image responses mid-flight.
        # This bypasses blob URL / CDN auth token issues entirely.
        image_cache = {}  # url -> base64 data URL string
        blob_images = []  # list of (url, data_url) for blob responses — matched by position
        all_response_urls = []  # debug: log ALL image responses

        def on_response(response):
            """Intercept every HTTP response. If it's an image, grab it."""
            url = response.url
            content_type = response.headers.get("content-type", "")
            if "image" in content_type:
                all_response_urls.append(url[:120])
                # Capture ALL images, not just specific domains — we can filter later
                try:
                    body = response.body()
                    if len(body) > 1000:  # skip tiny icons/tracking pixels
                        import base64
                        b64 = base64.b64encode(body).decode("ascii")
                        ext = "png" if "png" in content_type else "jpg"
                        data_url = f"data:image/{ext};base64,{b64}"
                        image_cache[url] = data_url
                        # Track blob images separately for position-based matching
                        if url.startswith("blob:"):
                            blob_images.append((url, data_url, len(body)))
                except Exception:
                    pass  # response body may already be consumed

        page.on("response", on_response)

        page.goto("https://web.whatsapp.com")

        print("[scraper] Waiting for WhatsApp Web to load (scan QR if first time)...")
        try:
            page.wait_for_selector(
                '[data-testid="chat-list-search-container"], div[data-testid="chat-list"]',
                timeout=120000
            )
            print("[scraper] Logged in.")
        except PWTimeout:
            print("[scraper] Login timeout. Please try again.")
            browser.close()
            return []
        time.sleep(3)

        # Close any open chat first, then search
        try:
            page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass

        # Search for the group
        print(f"[scraper] Searching for group: {group_name}")
        try:
            search_container = page.locator('[data-testid="chat-list-search-container"]')
            search_container.wait_for(timeout=10000)
            search_input = search_container.locator('input')
            search_input.wait_for(timeout=5000)
            search_input.click(force=True)
        except Exception as e:
            print(f"[scraper] Search input click failed: {e}")
            print("[scraper] Trying side search...")
            try:
                page.locator('#side input[role="textbox"]').click(force=True)
            except Exception as e2:
                print(f"[scraper] Side search also failed: {e2}")
                page.screenshot(path=str(DATA_DIR / "debug_search_fail.png"))
                browser.close()
                return []
        time.sleep(0.3)
        search_input.fill("")
        search_input.type(group_name, delay=80)
        time.sleep(3)

        # Click the group result
        try:
            # Try exact match first, then partial match
            group_result = page.locator(f'span[title="{group_name}"]').first
            if not group_result.is_visible(timeout=3000):
                # Try partial match (DOM may have extra spaces or truncated title)
                group_result = page.locator(f'span[title*="{group_name[:20]}"]').first
            group_result.wait_for(timeout=8000)
            group_result.click(force=True)
            print(f"[scraper] Found group by title match")
        except PWTimeout:
            print("[scraper] Title match failed, trying first search result...")
            try:
                page.locator('[data-testid="cell-frame-container"], [role="listitem"]').first.click(force=True, timeout=5000)
            except PWTimeout:
                print("[scraper] Could not find group.")
                page.screenshot(path=str(DATA_DIR / "debug_no_group.png"))
                browser.close()
                return []

        print(f"[scraper] Opened group: {group_name}")
        try:
            page.wait_for_selector('#main header', timeout=10000)
        except PWTimeout:
            print("[scraper] Warning: chat header not found")
        time.sleep(2)

        # ── Virtualized scroll + extract ──
        # WA recycles DOM nodes as you scroll, so we extract at every scroll position
        # and deduplicate by text content. Use while loop so we can adapt to
        # scrollHeight increases (more messages loaded as we scroll).

        def get_scroll_height():
            return page.evaluate("""
                () => {
                    const panel = document.querySelector('[data-testid="conversation-panel-messages"]');
                    return panel ? panel.scrollHeight : 0;
                }
            """)

        def scroll_to(pos):
            page.evaluate("""
                (pos) => {
                    const panel = document.querySelector('[data-testid="conversation-panel-messages"]');
                    if (panel) panel.scrollTop = pos;
                }
            """, pos)

        def extract_visible():
            """Extract all visible messages from current DOM using JavaScript.
            Images are matched to intercepted responses by examining img src URLs."""
            return page.evaluate("""
                () => {
                    const results = [];
                    const containers = document.querySelectorAll('[data-testid="msg-container"]');
                    for (const el of containers) {
                        const metaEl = el.querySelector('[data-testid="msg-meta"]');
                        const meta = metaEl ? metaEl.innerText.trim() : '';
                        const authorEl = el.querySelector('[data-testid="author"], [data-testid="msg-author"]');
                        const sender = authorEl ? authorEl.innerText.trim() : '';
                        const isOut = el.classList.contains('message-out') ||
                                      el.closest('.message-out') !== null;

                        // Try to get date (same logic as before)
                        let fullDate = '';
                        if (metaEl) {
                            const title = metaEl.getAttribute('title') || '';
                            if (title && title.length > 8 && /\\d{4}/.test(title)) {
                                fullDate = title;
                            }
                        }
                        if (!fullDate) {
                            const msgBubble = el.querySelector('[data-testid="msg-container"] > div');
                            if (msgBubble) {
                                const prePlain = msgBubble.getAttribute('data-pre-plain-text') || '';
                                const dateMatch = prePlain.match(/\\[\\d{1,2}:\\d{2}(?:\\s*[AP]M)?,\\s*(\\d{1,2}\\/\\d{1,2}\\/\\d{4})/i);
                                if (dateMatch) fullDate = dateMatch[1];
                            }
                        }
                        if (!fullDate) {
                            const allDivs = el.querySelectorAll('div[title]');
                            for (const div of allDivs) {
                                const t = div.getAttribute('title') || '';
                                if (t && /\\d{4}/.test(t) && t.length > 8) { fullDate = t; break; }
                            }
                        }
                        if (!fullDate) fullDate = meta;

                        // ── TEXT MESSAGE ──
                        const textEl = el.querySelector('.selectable-text, [data-testid="selectable-text"]');
                        const text = textEl ? textEl.innerText.trim() : '';

                        // ── IMAGE MESSAGE ──
                        // Just grab the img src URL — actual bytes come from response interception
                        const imgEl = el.querySelector('img[src*="blob:"], img[src*="data:"], img[src*="WhatsApp"], img[src*="mmg."]');
                        let imageSrc = null;
                        let caption = '';

                        if (imgEl && imgEl.src) {
                            imageSrc = imgEl.src;
                            if (text) caption = text;
                        }

                        // Skip empty messages (no text AND no image)
                        if (!text && !imageSrc) continue;
                        // Skip very short text-only messages
                        if (text && text.length < 2 && !imageSrc) continue;

                        results.push({
                            text: text || (caption ? caption : '[image]'),
                            sender: isOut ? 'You' : (sender || 'Unknown'),
                            time: meta,
                            date: fullDate,
                            is_outgoing: isOut,
                            image_src: imageSrc,
                            has_image: !!imageSrc,
                            caption: caption,
                        });
                    }
                    return results;
                }
            """)

        # Step 1: Scroll to bottom first so WA initializes the chat
        print("[scraper] Scrolling to bottom...")
        scroll_to(9999999)
        time.sleep(2)

        # Debug: dump raw DOM attributes of first 3 messages to understand date format
        debug_dump = page.evaluate("""
            () => {
                const results = [];
                const containers = document.querySelectorAll('[data-testid="msg-container"]');
                let count = 0;
                for (const el of containers) {
                    if (count >= 3) break;
                    const textEl = el.querySelector('.selectable-text, [data-testid="selectable-text"]');
                    if (!textEl) continue;

                    const metaEl = el.querySelector('[data-testid="msg-meta"]');
                    const metaTitle = metaEl ? (metaEl.getAttribute('title') || 'NONE') : 'NO_META';
                    const metaText = metaEl ? metaEl.innerText.trim() : 'NO_META';

                    // Check ALL divs in this container for title attributes
                    const divsWithTitle = [];
                    el.querySelectorAll('div[title]').forEach(d => {
                        divsWithTitle.push({
                            tag: d.tagName,
                            title: d.getAttribute('title'),
                            testid: d.getAttribute('data-testid') || '',
                        });
                    });

                    // Check data-pre-plain-text
                    let prePlain = '';
                    const copyable = el.querySelector('div.copyable-text, [data-pre-plain-text]');
                    if (copyable) {
                        prePlain = copyable.getAttribute('data-pre-plain-text') || 'NONE';
                    }

                    results.push({
                        text: textEl.innerText.substring(0, 50),
                        metaTitle: metaTitle,
                        metaText: metaText,
                        prePlain: prePlain,
                        divsWithTitle: divsWithTitle,
                    });
                    count++;
                }
                return results;
            }
        """)
        if debug_dump:
            print("[scraper] DEBUG — first 3 messages DOM attributes:")
            for i, d in enumerate(debug_dump):
                print(f"  MSG {i+1}:")
                print(f"    text: {d['text']}")
                print(f"    meta title attr: {d['metaTitle']}")
                print(f"    meta text: {d['metaText']}")
                print(f"    pre-plain-text: {d['prePlain']}")
                if d['divsWithTitle']:
                    print(f"    divs with title: {d['divsWithTitle']}")
            print()

        total_height = get_scroll_height()
        print(f"[scraper] Initial scroll height: {total_height}px")

        # Step 2: Walk upward using while loop
        step = 800 if full else 500  # pixels per scroll step (faster in full mode)
        seen = {}   # text[:100] -> dict
        scraped_at = datetime.now().isoformat()

        current_pos = total_height  # start at bottom
        stale_steps = 0
        max_iterations = 2000 if full else 500
        max_stale = 150 if full else 30
        last_height = total_height
        first_msg_date = None  # track earliest message date

        print("[scraper] Scrolling up to extract all messages...")
        for iteration in range(max_iterations):
            # ── Try to click "load older messages" banner ──
            # Search for the phone-pause banner FIRST (exact match from WhatsApp)
            phone_banner_clicked = page.evaluate("""
                () => {
                    // The actual phone banner text in current WA Web:
                    // "syncing paused. open whatsapp on your phone to continue sync..."
                    // Search ALL elements for phone-related sync text
                    const phone_keywords = ['syncing paused', 'continue sync', 'open whatsapp on your phone',
                                            'on your phone to continue', 'tap confirm on your phone',
                                            'verbindung unterbrochen', 'handy bestätigen'];
                    const all_elements = document.querySelectorAll('*');
                    for (const el of all_elements) {
                        const text = (el.innerText || '').toLowerCase().trim();
                        if (phone_keywords.some(k => text.includes(k))) {
                            // Find clickable parent or self
                            if (el.tagName === 'BUTTON' || el.tagName === 'A' || el.getAttribute('role') === 'button') {
                                el.click();
                                return true;
                            }
                            const parent = el.closest('div[role="button"], button, a, span[role="button"]');
                            if (parent && parent.offsetParent !== null) {
                                parent.click();
                                return true;
                            }
                            // Click the element itself as last resort
                            if (el.offsetParent !== null) {
                                el.click();
                                return true;
                            }
                        }
                    }
                    return false;
                }
            """)
            if phone_banner_clicked:
                print(f"[scraper] CLICKED PHONE BANNER at iter {iteration+1}")
                print(f"[scraper] >>> Open WhatsApp on your phone and tap CONFIRM <<<")
                print(f"[scraper] Waiting {PHONE_CONFIRM_WAIT}s for phone confirmation...")
                time.sleep(PHONE_CONFIRM_WAIT)
                continue

            # Then check for normal "load older" banners (sync progress, click to load, etc.)
            height_before = get_scroll_height()
            banner_text = page.evaluate("""
                () => {
                    const keywords = ['old messages', 'older messages', 'click here', 'load older',
                                      'ältere nachrichten', 'syncing older', 'click to see',
                                      'click here to update', 'sync', 'nachrichten laden',
                                      'click to load', 'load more', 'more messages',
                                      'nachrichten synchonisieren', 'lade ältere'];
                    const all = document.querySelectorAll('div[role="button"], button, a, span[role="button"]');
                    for (const btn of all) {
                        const text = btn.innerText.toLowerCase();
                        if (keywords.some(k => text.includes(k)) && btn.offsetParent !== null) {
                            btn.click();
                            return text.substring(0, 100);
                        }
                    }
                    return null;
                }
            """)
            if banner_text:
                print(f"[scraper] CLICKED banner: \"{banner_text[:70].strip()}...\"")
                time.sleep(3)
                # Check if content loaded — wrap in try/except because
                # clicking a sync banner might navigate and destroy the context
                try:
                    height_after = get_scroll_height()
                    if height_after > height_before:
                        print(f"[scraper]  Content loaded ({height_before} -> {height_after}px)")
                    else:
                        print(f"[scraper]  No new content yet.")
                except Exception:
                    print(f"[scraper]  Page changed after clicking banner.")
                    time.sleep(5)

            # Scroll up by one step
            new_pos = max(0, current_pos - step)
            scroll_to(new_pos)
            time.sleep(0.8)

            # Extra pause for images to load (interceptor needs time to capture)
            time.sleep(0.5)

            # Extract current visible messages
            visible = extract_visible()
            new_count = 0
            for msg in visible:
                key = msg["text"][:100]
                if key not in seen:
                    seen[key] = msg
                    new_count += 1

            # Check if scroll height increased (new content loaded)
            current_height = get_scroll_height()
            if current_height > last_height:
                gain = current_height - last_height
                print(f"[scraper]  Height grew: {last_height} -> {current_height} (+{gain}px)")
                last_height = current_height
                stale_steps = 0

            if new_count > 0:
                stale_steps = 0
                # Periodic checkpoint every 50 new messages
                if len(seen) % 50 < new_count:
                    checkpoint = {
                        "group_name": group_name,
                        "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "count": len(seen),
                        "messages": list(seen.values()),
                    }
                    checkpoint_path = DATA_DIR / "messages_checkpoint.json"
                    with open(checkpoint_path, "w", encoding="utf-8") as f:
                        json.dump(checkpoint, f, ensure_ascii=False, indent=2)
                    print(f"[scraper]  Checkpoint saved ({len(seen)} msgs)")
            else:
                stale_steps += 1

            # Progress every 10 iterations
            if (iteration + 1) % 10 == 0:
                print(f"[scraper]  Iter {iteration+1}: pos={new_pos}, {len(seen)} unique msgs")

            # Track earliest message date
            if visible:
                for msg in visible:
                    date_str = msg.get("date", "")
                    if date_str and (not first_msg_date or date_str < first_msg_date):
                        first_msg_date = date_str
                if (iteration + 1) % 20 == 0:
                    print(f"[scraper]  Earliest message so far: {first_msg_date or '?'}")

            # Stop conditions
            if len(seen) >= limit:
                print(f"[scraper] Reached limit of {limit} messages.")
                break

            if new_pos == 0 and stale_steps >= 30:
                print(f"[scraper] At top with {stale_steps} stale iterations. Done.")
                break

            if stale_steps >= max_stale:
                print(f"[scraper] No new messages for {stale_steps} iterations. Done.")
                break

            current_pos = new_pos

        messages = list(seen.values())

        # ── IMAGE MATCHING ──
        # Match intercepted blob images to messages by order.
        # Filter out emoji/UI sprites — real message images are >10KB
        real_blob_images = [(u, d, s) for u, d, s in blob_images if s > 10000
                            and "emoji" not in u and "sprite" not in u]
        print(f"[scraper] Intercepted {len(blob_images)} blob images, {len(real_blob_images)} are message images (>10KB, non-emoji)")

        img_count = 0
        blob_idx = 0
        for msg in messages:
            if msg.get("has_image"):
                if blob_idx < len(real_blob_images):
                    url, data_url, size = real_blob_images[blob_idx]
                    msg["image"] = data_url
                    msg["image_size"] = size
                    img_count += 1
                    blob_idx += 1
                elif msg.get("image_src") and msg["image_src"] in image_cache:
                    msg["image"] = image_cache[msg["image_src"]]
                    img_count += 1

        print(f"[scraper] Extracted {len(messages)} unique messages ({img_count} with images)")
        print(f"[scraper] Intercepted {len(blob_images)} blob images, {len(image_cache)} total cached")
        if first_msg_date:
            print(f"[scraper] Date range: {first_msg_date} to {scraped_at[:10]}")

        browser.close()

    # Save
    save_messages(messages, group_name)
    return messages


def save_messages(messages: list[dict], group_name: str = GROUP_NAME):
    """Save messages to JSON file. Extract images to separate files."""
    images_dir = os.path.join(os.path.dirname(OUTPUT_FILE), "images")
    os.makedirs(images_dir, exist_ok=True)

    img_count = 0
    for i, msg in enumerate(messages):
        if msg.get("has_image") and msg.get("image"):
            img_data = msg["image"]
            if img_data.startswith("data:"):
                # base64 data URL — save to file
                import base64
                header, b64 = img_data.split(",", 1)
                ext = "jpg" if "jpeg" in header else "png"
                img_path = os.path.join(images_dir, f"msg_{i}.{ext}")
                with open(img_path, "wb") as f:
                    f.write(base64.b64decode(b64))
                msg["image_file"] = img_path
                img_count += 1
            elif img_data.startswith("blob:") or img_data.startswith("http"):
                # Can't save blob URLs — keep as reference
                msg["image_ref"] = img_data
            # Don't store the full base64 in JSON (too large)
            msg.pop("image", None)

    data = {
        "group_name": group_name,
        "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(messages),
        "image_count": img_count,
        "messages": messages,
    }
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"[scraper] Saved {len(messages)} messages ({img_count} images) to {OUTPUT_FILE}")


if __name__ == "__main__":
    import sys
    group = None
    full = False
    for arg in sys.argv[1:]:
        if arg == "--full":
            full = True
        else:
            group = arg
    if not group:
        group = GROUP_NAME
    scrape_messages(group, full=full)
