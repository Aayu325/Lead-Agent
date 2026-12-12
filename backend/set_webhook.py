import os
import sys
import httpx
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET")

if len(sys.argv) != 2:
    sys.exit("Use: python set_webhook.py https://tumhara-ngrok-url")
if not TOKEN:
    sys.exit("TELEGRAM_BOT_TOKEN .env mein nahi mila")

base = sys.argv[1].rstrip("/")
api = f"https://api.telegram.org/bot{TOKEN}"

payload = {
    "url": f"{base}/telegram/webhook",
    "drop_pending_updates": True,
}
if SECRET:
    payload["secret_token"] = SECRET

print("setWebhook:", httpx.post(f"{api}/setWebhook", json=payload).json())

info = httpx.get(f"{api}/getWebhookInfo").json().get("result", {})
print("url:", info.get("url"))
print("last_error:", info.get("last_error_message"))
print("pending:", info.get("pending_update_count"))