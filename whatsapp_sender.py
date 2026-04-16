import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

async def send_whatsapp_message(profile_dir: str, phone: str, message: str):
    async with async_playwright() as p:
        try:
            # Try to connect to an existing Chrome instance first (Remote Debugging)
            print("Attempting to connect to existing Chrome on port 9222...")
            browser = await p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0]
            print("Connected to existing Chrome instance.")
        except Exception:
            print("No existing Chrome found on port 9222. Launching new instance...")
            # Fallback: Launch browser with the specified profile
            browser = await p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=False,
                args=[
                    "--no-sandbox", 
                    "--disable-setuid-sandbox"
                ]
            )
            context = browser
        
        page = await context.new_page()
        
        # WhatsApp Web direct send URL
        url = f"https://web.whatsapp.com/send?phone={phone}&text={message}"
        await page.goto(url)
        
        try:
            # Wait for the send button to be available
            # Or for the "invalid number" modal
            send_button_selector = 'span[data-icon="send"]'
            invalid_modal_selector = 'div[role="dialog"]'
            
            # WhatsApp takes time to load the chat
            print(f"Waiting for WhatsApp to load chat for {phone}...")
            
            # Use wait_for_selector with a race condition or just check both
            # Actually, we can wait for either the send button OR the dialog
            try:
                # Wait for either the send button or an error dialog
                result = await asyncio.wait_for(
                    asyncio.gather(
                        page.wait_for_selector(send_button_selector),
                        page.wait_for_selector(invalid_modal_selector)
                    ),
                    timeout=60
                )
            except asyncio.TimeoutError:
                raise Exception("Timeout waiting for WhatsApp to load.")

            # Check if the "invalid" modal is present
            if await page.query_selector(invalid_modal_selector):
                modal_text = await page.inner_text(invalid_modal_selector)
                if "isn't on WhatsApp" in modal_text or "invalid" in modal_text.lower():
                    print(f"Detected invalid number for {phone}")
                    raise Exception("INVALID_NUMBER")

            # Click the send button
            await page.click(send_button_selector)
            print(f"Message sent to {phone}!")
            
            # Wait a bit to ensure the message is transmitted
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Failed to send message to {phone}: {e}")
            raise e
        finally:
            await browser.close()

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python whatsapp_sender.py <profile_dir> <phone> <message>")
        sys.exit(1)
    
    profile = sys.argv[1]
    phone_num = sys.argv[2]
    msg_text = sys.argv[3]
    
    asyncio.run(send_whatsapp_message(profile, phone_num, msg_text))
