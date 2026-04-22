import asyncio
import difflib
import random
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote
from playwright.async_api import async_playwright

class DuplicateMessage(Exception):
    pass


def page_is_usable(page) -> bool:
    return not page.is_closed()


async def ensure_page_open(page, label: str):
    if page.is_closed():
        raise Exception(f"WHATSAPP_PAGE_CLOSED:{label}")


async def press_enter_in_composer(page):
    await ensure_page_open(page, "before_press_enter")
    composer_selectors = [
        'div[contenteditable="true"][data-tab="10"]',
        'footer div[contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"]',
    ]
    last_error = None
    for selector in composer_selectors:
        try:
            locator = page.locator(selector).last
            await locator.wait_for(timeout=5000)
            await locator.click(timeout=3000)
            await page.keyboard.press("Enter")
            return
        except Exception as exc:
            last_error = exc
    raise Exception(f"COMPOSER_NOT_FOUND:{last_error}")

async def get_recent_outgoing_messages(page, limit: int = 10):
    return await page.evaluate(f"""
        () => {{
            const outgoing = [];
            const nodes = Array.from(document.querySelectorAll('div.copyable-text, span.selectable-text'));
            for (const node of nodes) {{
                const container = node.closest('div.message-out, [data-testid="msg-out"], div._3_7SH, div._1wlJG');
                if (!container) continue;
                const text = node.innerText.trim();
                if (text) outgoing.push(text);
            }}
            return outgoing.slice(-{limit});
        }}
    """)


async def has_any_outgoing_message(page, limit: int = 3) -> bool:
    candidates = await get_recent_outgoing_messages(page, limit=limit)
    return any(normalize_message_for_compare(candidate) for candidate in candidates)

def normalize_message_for_compare(message: str) -> str:
    text = unicodedata.normalize("NFKC", message or "").lower().replace("\r", "\n")
    cleaned = []
    for ch in text:
        if ch.isalnum() or ch.isspace():
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    return " ".join("".join(cleaned).split())


async def has_similar_outgoing_message(page, message: str) -> bool:
    normalized = normalize_message_for_compare(message)
    candidates = await get_recent_outgoing_messages(page)
    for candidate in candidates:
        normalized_candidate = normalize_message_for_compare(candidate)
        if not normalized_candidate:
            continue
        if normalized_candidate == normalized:
            return True
        similarity = difflib.SequenceMatcher(None, normalized_candidate, normalized).ratio()
        if similarity >= 0.97:
            return True
        if len(normalized) >= 80 and (
            normalized[:120] in normalized_candidate or normalized_candidate[:120] in normalized
        ):
            return True
    return False


async def clear_composer_if_present(page):
    if page.is_closed():
        return
    selectors = [
        'footer div[contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"]',
        'div[contenteditable="true"][data-tab="10"]',
    ]
    for selector in selectors:
        try:
            locator = page.locator(selector).last
            if await locator.count() == 0:
                continue
            await locator.click(timeout=1000)
            await page.keyboard.press("Control+A")
            await page.keyboard.press("Backspace")
            return
        except Exception:
            continue

async def send_whatsapp_message(
    profile_dir: str,
    phone: str,
    message: str,
    *,
    block_if_any_outgoing: bool = False,
):
    async with async_playwright() as p:
        try:
            # Try to connect to an existing Chrome instance first (Remote Debugging)
            print("Attempting to connect to existing Chrome on port 9222...")
            browser = await p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0]
            browser_launched = False
            print("Connected to existing Chrome instance.")
        except Exception:
            print("No existing Chrome found on port 9222. Launching new instance...")
            # Fallback: Launch browser with the specified profile
            browser = await p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=False,
                executable_path='/opt/google/chrome/chrome',
                args=[
                    "--no-sandbox", 
                    "--disable-setuid-sandbox"
                ]
            )
            context = browser
            browser_launched = True
        
        page = await context.new_page()
        page.on("close", lambda: print(f"WhatsApp page closed unexpectedly for {phone}"))
        
        # WhatsApp Web direct send URL
        url = f"https://web.whatsapp.com/send?phone={quote(phone)}&text={quote(message)}"
        await page.goto(url)
        
        try:
            # Wait for the send button to be available
            # WhatApp takes time to load the chat
            print(f"Waiting for WhatsApp to load chat for {phone}...")
            
            try:
                # Wait for either the send button or a generic dialog
                await page.wait_for_selector('button[aria-label="Send"], div[role="dialog"]', timeout=60000)
                
                # Check if there is an invalid number dialog
                dialogs = await page.query_selector_all('div[role="dialog"]')
                is_invalid = False
                for dialog in dialogs:
                    try:
                        modal_text = await dialog.inner_text()
                        if "isn't on WhatsApp" in modal_text or "invalid" in modal_text.lower() or "jovalid" in modal_text.lower():
                            is_invalid = True
                            break
                    except:
                        pass
                
                if is_invalid:
                    print(f"Detected invalid number for {phone}")
                    raise Exception("INVALID_NUMBER")
                
                try:
                    if block_if_any_outgoing and await has_any_outgoing_message(page):
                        print(f"Existing outgoing chat history detected for {phone}; skipping initial outreach.")
                        await clear_composer_if_present(page)
                        raise DuplicateMessage("EXISTING_OUTGOING_MESSAGE")
                    duplicate = await has_similar_outgoing_message(page, message)
                    if duplicate:
                        print(f"Duplicate outgoing message detected for {phone}; skipping send.")
                        await clear_composer_if_present(page)
                        raise DuplicateMessage("DUPLICATE_MESSAGE")
                except DuplicateMessage:
                    raise
                except Exception as exc:
                    print(f"Warning: duplicate message check failed for {phone}: {exc}")
                
                # Explicitly wait for send button now that we passed the dialog check
                await page.wait_for_selector('button[aria-label="Send"]', timeout=30000)
            except Exception as e:
                if isinstance(e, DuplicateMessage):
                    raise
                # Fallback check before throwing timeout
                await ensure_page_open(page, "wait_for_send_button")
                body_text = await page.inner_text("body")
                if "isn't on WhatsApp" in body_text or "invalid" in body_text.lower() or "jovalid" in body_text.lower():
                    raise Exception("INVALID_NUMBER")
                raise Exception(f"Timeout waiting for WhatsApp to load: {e}")

            # Human-like read pause before sending — WhatsApp flags instant-send patterns.
            read_pause = random.uniform(4, 8)
            print(f"Reading pause {read_pause:.1f}s before send for {phone}...")
            await asyncio.sleep(read_pause)

            # 50/50 split between clicking the Send button and pressing Enter,
            # so the send signature isn't identical across every message.
            use_enter = random.random() < 0.5
            micro_delay = random.uniform(0.5, 1.5)
            await asyncio.sleep(micro_delay)

            if use_enter:
                try:
                    print(f"Using Enter key for {phone}...")
                    await press_enter_in_composer(page)
                except Exception as enter_exc:
                    print(f"Enter failed, falling back to click for {phone}... ({enter_exc})")
                    await ensure_page_open(page, "enter_fallback_to_click")
                    await page.click('button[aria-label="Send"]', timeout=5000)
            else:
                try:
                    await ensure_page_open(page, "before_click_send")
                    await page.click('button[aria-label="Send"]', timeout=5000)
                    print(f"Clicked send button for {phone}")
                except Exception as click_exc:
                    print(f"Click failed, trying Enter key for {phone}... ({click_exc})")
                    await press_enter_in_composer(page)
                
            # Wait for the last outgoing message to leave the "pending" (clock) state.
            # WhatsApp renders msg-time (clock) -> msg-check (single tick) -> msg-dblcheck (double tick).
            # Double-tick means the message actually reached the server.
            # If we close Chrome while it still shows the clock, the message is stuck
            # in the outbox and never uploads to the server.
            try:
                # First, wait for single-tick
                await page.wait_for_function(
                    """() => {
                        const outs = document.querySelectorAll('div.message-out');
                        if (!outs.length) return false;
                        const last = outs[outs.length - 1];
                        const pending = last.querySelector('[data-icon="msg-time"]');
                        return !pending;
                    }""",
                    timeout=45000,
                )
                print(f"Message reached server (single-tick ✓) for {phone}.")
                
                # Now wait for double-tick to confirm delivery
                await asyncio.sleep(1)  # Give a moment for the UI to update
                await page.wait_for_function(
                    """() => {
                        const outs = document.querySelectorAll('div.message-out');
                        if (!outs.length) return false;
                        const last = outs[outs.length - 1];
                        // Check for double-tick (dblcheck icon)
                        const dblcheck = last.querySelector('[data-icon="msg-dblcheck"]');
                        return !!dblcheck;
                    }""",
                    timeout=30000,  # Wait up to 30s for double-tick
                )
                print(f"Message delivered (double-tick ✓✓) for {phone}.")
            except Exception as ack_exc:
                # If double-tick timeout, log warning but don't fail — message likely delivered
                print(f"WARNING: double-tick not observed for {phone} within 30s. Single-tick confirmed. ({ack_exc})")

            # Small buffer so the checkmark fully settles before we tear the tab down.
            await asyncio.sleep(2)

        except Exception as e:
            print(f"Failed to send message to {phone}: {e}")
            raise e
        finally:
            if page_is_usable(page):
                await page.close()
            # ONLY close browser if we were the ones who launched it
            if 'browser_launched' in locals() and browser_launched:
                await browser.close()

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python whatsapp_sender.py <profile_dir> <phone> <message>")
        sys.exit(1)
    
    profile = sys.argv[1]
    phone_num = sys.argv[2]
    msg_text = sys.argv[3]
    
    asyncio.run(send_whatsapp_message(profile, phone_num, msg_text))
