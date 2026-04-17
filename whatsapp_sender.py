import asyncio
import sys
from pathlib import Path
from urllib.parse import quote
from playwright.async_api import async_playwright

class DuplicateMessage(Exception):
    pass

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

async def has_similar_outgoing_message(page, message: str) -> bool:
    normalized = message.strip().replace('\r', '')
    candidates = await get_recent_outgoing_messages(page)
    for candidate in candidates:
        if candidate.strip().replace('\r', '') == normalized:
            return True
    return False

async def send_whatsapp_message(profile_dir: str, phone: str, message: str):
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
                    duplicate = await has_similar_outgoing_message(page, message)
                    if duplicate:
                        print(f"Duplicate outgoing message detected for {phone}; skipping send.")
                        raise DuplicateMessage("DUPLICATE_MESSAGE")
                except DuplicateMessage:
                    raise
                except Exception as exc:
                    print(f"Warning: duplicate message check failed for {phone}: {exc}")
                
                # Explicitly wait for send button now that we passed the dialog check
                await page.wait_for_selector('button[aria-label="Send"]', timeout=30000)
            except Exception as e:
                # Fallback check before throwing timeout
                body_text = await page.inner_text("body")
                if "isn't on WhatsApp" in body_text or "invalid" in body_text.lower() or "jovalid" in body_text.lower():
                    raise Exception("INVALID_NUMBER")
                raise Exception(f"Timeout waiting for WhatsApp to load: {e}")

            # Click the send button
            try:
                await page.click('button[aria-label="Send"]', timeout=5000)
                print(f"Clicked send button for {phone}")
            except Exception:
                print(f"Click failed, trying Enter key for {phone}...")
                await page.focus('div[contenteditable="true"][data-tab="10"]')
                await page.keyboard.press("Enter")
                
            print(f"Message sent to {phone}!")
            
            # Wait a bit to ensure the message is transmitted
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Failed to send message to {phone}: {e}")
            raise e
        finally:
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
