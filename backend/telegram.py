import os                                   # Environment variables read karna
import httpx                                 # 	API requests bhejna
from dotenv import load_dotenv                   #	.env file se variables load karna

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


async def send_message(chat_id: int, text: str) -> dict:
    async with httpx.AsyncClient() as client:              # Telegram API ko asynchronous HTTP request bhej sakte hain.
        response = await client.post(                      # telegram seerver par data bhejna 
            f"{API_URL}/sendMessage",                       # Telegram ka sendMessage endpoint call ho raha hai.
            json={"chat_id": chat_id, "text": text},
        )
    return response.json()