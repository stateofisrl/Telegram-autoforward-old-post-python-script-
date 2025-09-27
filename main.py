from telethon import TelegramClient
from telethon.tl.types import KeyboardButtonUrl
import asyncio
from datetime import datetime
import json
import os
import re

# --- Telegram API credentials ---
API_ID = 24878661
API_HASH = "7fd279b83c40a0d4228b89978685638a"

# --- Channel IDs ---
SOURCE_CHANNEL = "@goldmasterclub"
TARGET_CHANNEL = "@forthgoldtrader"

# --- Replacement Settings ---
REPLACE_WITH = "@aimanagementteambot"  # Replacement for links or @mentions

# --- Progress tracking file ---
PROGRESS_FILE = "copy_progress.json"


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {
        "last_message_id": None,
        "messages_copied": 0,
        "last_rest_time": None
    }


def save_progress(last_message_id, messages_copied, last_rest_time=None):
    progress = {
        "last_message_id": last_message_id,
        "messages_copied": messages_copied,
        "last_rest_time": last_rest_time
    }
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(progress, f)


def clean_text(text):
    """Replace ANY http/https link or @mention with REPLACE_WITH."""
    if not text:
        return text
    text = re.sub(r"@\w+", REPLACE_WITH, text, flags=re.IGNORECASE)
    text = re.sub(r"https?://[^\s)>\]]+", REPLACE_WITH, text, flags=re.IGNORECASE)
    return text


def get_custom_button():
    """Create a custom button like @ControllerBot."""
    return [KeyboardButtonUrl(text="💬 Join Our Bot", url="https://t.me/aimanagementteambot")]


def replace_button_links(reply_markup):
    """Replace http/https links in button URLs and add custom button."""
    custom_button = get_custom_button()
    if not reply_markup:
        return type(reply_markup)(rows=[type(reply_markup.rows[0])(buttons=custom_button)]) if custom_button else None

    try:
        new_rows = []
        for row in reply_markup.rows:
            new_buttons = []
            for button in row.buttons:
                if hasattr(button, 'url') and button.url:
                    new_url = re.sub(r"https?://[^\s)>\]]+", REPLACE_WITH, button.url, flags=re.IGNORECASE)
                    new_buttons.append(KeyboardButtonUrl(text=button.text, url=new_url))
                else:
                    new_buttons.append(button)
            new_rows.append(type(row)(buttons=new_buttons))

        # Add custom button as a new row
        new_rows.append(type(new_rows[0])(buttons=custom_button))
        return type(reply_markup)(rows=new_rows)

    except Exception as e:
        print(f"⚠️ Error replacing button links: {e}")
        return reply_markup


client = TelegramClient("user_session", API_ID, API_HASH)


async def main():
    print("🚀 Starting to copy old posts...")
    progress = load_progress()
    messages_copied = progress["messages_copied"]
    last_message_id = progress["last_message_id"]

    print(f"📊 Progress: {messages_copied} messages copied so far")
    if last_message_id:
        print(f"🔄 Resuming from message ID {last_message_id}")

    try:
        print("📡 Connecting to channels...")
        source_entity = await client.get_entity(SOURCE_CHANNEL)
        target_entity = await client.get_entity(TARGET_CHANNEL)
        print(f"✅ Connected to source: {getattr(source_entity, 'title', SOURCE_CHANNEL)}")
        print(f"✅ Connected to target: {getattr(target_entity, 'title', TARGET_CHANNEL)}")
    except Exception as e:
        print(f"❌ Error connecting to channels: {e}")
        return

    skip_until_resume = last_message_id is not None
    batch_count = 0

    async for message in client.iter_messages(source_entity, reverse=True):
        if skip_until_resume:
            if message.id == last_message_id:
                skip_until_resume = False
                continue
            else:
                continue

        try:
            reply_markup = replace_button_links(message.reply_markup) if message.reply_markup else None
            text_content = clean_text(message.text or message.message or message.raw_text)

            if message.grouped_id:
                media_group = [message]
                async for m in client.iter_messages(source_entity, reverse=True, offset_id=message.id):
                    if m.grouped_id == message.grouped_id:
                        media_group.append(m)
                    else:
                        break
                media_group = sorted(media_group, key=lambda x: x.id)
                files = [m.media for m in media_group if m.media]
                await client.send_file(target_entity, files, caption=text_content or "", buttons=reply_markup)

            elif message.media:
                await client.send_file(
                    target_entity,
                    message.media,
                    caption=text_content or "",
                    buttons=reply_markup
                )

            elif text_content:
                await client.send_message(
                    target_entity,
                    text_content,
                    buttons=reply_markup
                )

            elif reply_markup:
                await client.send_message(
                    target_entity,
                    "📢",
                    buttons=reply_markup
                )

            messages_copied += 1
            batch_count += 1
            print(f"✅ Copied message ID {message.id} (Total: {messages_copied})")

            if messages_copied % 10 == 0:
                save_progress(message.id, messages_copied)

            if batch_count >= 4000:
                print("😴 Resting for 3 hours...")
                save_progress(message.id, messages_copied, datetime.now().isoformat())
                await asyncio.sleep(10800)
                batch_count = 0

            await asyncio.sleep(0)

        except Exception as e:
            print(f"⚠️ Error copying message {message.id}: {e}")
            save_progress(message.id, messages_copied)
            if "wait of" in str(e).lower():
                print("⏳ Rate limit hit, waiting 60 seconds...")
                await asyncio.sleep(60)

    print(f"🎉 All messages copied successfully! Total: {messages_copied}")
    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)


with client:
    client.loop.run_until_complete(main())
