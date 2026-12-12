import os
import secrets                                    # built-in module. Iska use secure random values generate karne ke liye hota hai.
from contextlib import asynccontextmanager
from datetime import datetime, timezone     # Python built-in module. No need to dwnload 

from bot_graph import graph
import time

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import DuplicateKeyError

from alerts import build_alert_text, build_escalation_text
from dashboard import router as dashboard_router
from db import db                           # Import from db.py
from guardrails import load_playbook, check_guardrails
from llm_client import get_reply, extract_info            # Import from llm_client.py
from owner_commands import parse_owner_command
from rag import retrieve_relevant
from scoring import calculate_score
from telegram import send_message           # Import from telegram.py

load_dotenv()

PLAYBOOK = load_playbook()

DASHBOARD_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("DASHBOARD_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]

OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID")
TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET")


OWNER_ID = int(OWNER_CHAT_ID) if OWNER_CHAT_ID else None

HELP_TEXT = (
    "Commands:\n"                                   #Ye ek string variable hai jisme Telegram bot ke commands ki information rakhi gayi hai.
    "/pending - pending customers\n"                  #Bot owner ko pending customers ki list dikhata hai.
    "/close <code> - bina message bheje band karo\n"
    "/reply <code> <message> - customer ko jawab bhejo"
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.processed_updates.create_index("update_id", unique=True)
    await db.processed_updates.create_index("created_at", expireAfterSeconds=86400)
    yield


app = FastAPI(title="Lead Agent", lifespan=lifespan)


app.include_router(dashboard_router)     #Iska matlab hai: dashboard_router ke andar jitne API endpoints banaye hain, un sabko main FastAPI application (app) ke saath register kar do.

app.add_middleware(
    CORSMiddleware,                           #CORS = Cross-Origin Resource Sharing ,
    allow_origins=DASHBOARD_ORIGINS,           # .env/Render se aaye origins allow karo
    allow_methods=["GET"],                                 # get request hi allow karo
    allow_headers=["*"],                                 # koi bhi header allow karo
)


@app.get("/")
def home():                                             # Home page to check server is running
    return {"message": "Server chal raha hai"}

async def handle_owner_command(owner_chat_id: int, text: str) -> dict:
    cmd = parse_owner_command(text)

    if cmd is None:
        await send_message(owner_chat_id, HELP_TEXT)
        return {"status": "owner_help"}                         # agar owner ne kuch ni bheja tto help text bhejo owner ko

    if cmd["cmd"] == "pending":
        pending = await db.approvals.find({"status": "pending"}).sort("created_at", 1).to_list(length=20)    #approvals mai check karo kon pending status ka hai
        if not pending:
            await send_message(owner_chat_id, "Koi pending customer nahi hai.")                   #agar koi pending ni hai tto send text.
        else:
            lines = [f"{a['code']} | {a['customer_name']}: {a['customer_text'][:50]}" for a in pending]
            await send_message(owner_chat_id, "Pending:\n" + "\n".join(lines))                                 # else send pending list
        return {"status": "owner_pending"}
    
    if cmd["cmd"] == "close":
        closed = await db.approvals.find_one_and_update(
            {"code": cmd["code"], "status": "pending"},
            {"$set": {"status": "closed", "resolved_at": datetime.now(timezone.utc)}},
        )
        if closed is None:
            await send_message(owner_chat_id, "Is code ka koi pending customer nahi mila.")
        else:
            await send_message(owner_chat_id, "✅ Band kar diya. Bot ab customer se normal baat karega.")
        return {"status": "owner_closed"}

    # /reply
    now = datetime.now(timezone.utc)
    approval = await db.approvals.find_one_and_update(
        {"code": cmd["code"], "status": "pending"},
        {"$set": {"status": "replied", "owner_reply": cmd["text"], "resolved_at": now}},
    )
    if approval is None:
        await send_message(owner_chat_id, "Is code ka koi pending customer nahi mila.")
        return {"status": "owner_not_found"}

    await send_message(approval["chat_id"], cmd["text"])
    await db.messages.insert_one({
        "lead_id": approval["lead_id"],
        "text": cmd["text"],
        "direction": "outbound",
        "sent_by": "owner",
        "created_at": now,
    })
    await db.audit_logs.insert_one({
        "lead_id": approval["lead_id"],
        "event": "owner_replied",
        "code": cmd["code"],
        "message_text": cmd["text"],
        "created_at": now,
    })
    await send_message(owner_chat_id, "✅ Customer ko bhej diya.")
    return {"status": "owner_replied"}

async def process_update(body: dict):
    try:
        message = body.get("message")
        if not message:
            return
        chat_id = message["chat"]["id"]

        if "text" not in message:
            # photo, sticker, voice: sirf private chat mein jawab do (group events ko ignore)
            if message["chat"].get("type") == "private":
                await send_message(chat_id, PLAYBOOK.get("non_text_reply", "Kripya text mein likh ke bhejiye."))
            return                                        
        name = message.get("from", {}).get("first_name", "Unknown")
        text = message["text"]
        now = datetime.now(timezone.utc)                                    # Time of msg
    
        # Owner ka command hai? Toh customer wala flow mat chalao
        if OWNER_ID and chat_id == OWNER_ID and text.startswith("/"):
            return await handle_owner_command(chat_id, text)
        # Customer ne bot kholkar /start dabaya
        if text.strip().lower().startswith("/start"):
            await send_message(chat_id, PLAYBOOK.get("welcome_reply", "Namaste ji! Aap kya dhundh rahe hain?"))
            return
        
        # 1. Lead dhundo ya banao
        lead = await db.leads.find_one({"chat_id": chat_id})
        if lead is None:
            result = await db.leads.insert_one({
                "chat_id": chat_id,
                "channel": "telegram",
                "name": name,
                "status": "new",
                "score": 0,
                "created_at": now,
                "last_message_at": now,
            })
            lead_id = result.inserted_id                                   # db inserted_id = lead_id
            print("Nayi lead bani")
        else:
            lead_id = lead["_id"]
            await db.leads.update_one(
                {"_id": lead_id}, {"$set": {"last_message_at": now}}        # now = datetime.now(timezone.utc)
            )
            print("Purani lead mili")
    
        # 2. Customer ka message save karo
        await db.messages.insert_one({
            "lead_id": lead_id,
            "text": text,
            "direction": "inbound",                                      # inbound : Customer sends to bot
            "created_at": now,
        })

        # Owner ka jawab pending hai? Toh AI chup, sirf holding reply
        pending = await db.approvals.find_one({"lead_id": lead_id, "status": "pending"})
        if pending:
            await db.approvals.update_one(
                {"_id": pending["_id"]}, {"$push": {"followups": text}}
            )
            reply_text = PLAYBOOK.get("pending_reply", "Ji sir, owner jaldi jawab denge.")
            await send_message(chat_id, reply_text)
            await db.messages.insert_one({
                "lead_id": lead_id,
                "text": reply_text,
                "direction": "outbound",
                "created_at": datetime.now(timezone.utc),
            })
            print("Pending approval hai, AI skip")
            return

        
    
        # 3. History nikalo (aakhri 10 messages)
        cursor = db.messages.find({"lead_id": lead_id}).sort("created_at", -1).limit(10)  # -1 = Descending order (Newest first)
        recent = await cursor.to_list(length=10)
        recent.reverse()  # naya pehle aaya tha, ab purane se naya
    
        history = [
            {
                "role": "user" if m["direction"] == "inbound" else "model",
                "text": m["text"],
            }
            for m in recent                              # m is variable in history msg list
        ]
    
        # Gemini history user ke message se shuru honi chahiye
        while history and history[0]["role"] == "model":
            history.pop(0)

        # Pura dimaag ab graph mein: extract → guardrail → escalate ya respond
        final = await graph.ainvoke({
            "lead_id": lead_id,
            "chat_id": chat_id,
            "name": name,
            "text": text,
            "history": history,
            "known_info": (lead or {}).get("info", {}),
            "t0": time.perf_counter(),
        })
        print("Graph outcome:", final.get("outcome"))
       
    except Exception as e:
        print("process_update error:", repr(e))

@app.post("/telegram/webhook")
async def telegram_webhook(
    body: dict,
    background_tasks: BackgroundTasks,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    if TELEGRAM_WEBHOOK_SECRET:
        received = (x_telegram_bot_api_secret_token or "").encode()
        if not secrets.compare_digest(received, TELEGRAM_WEBHOOK_SECRET.encode()):
            raise HTTPException(status_code=403, detail="Forbidden")

    update_id = body.get("update_id")
    if update_id is not None:
        try:
            await db.processed_updates.insert_one(
                {"update_id": update_id, "created_at": datetime.now(timezone.utc)}
            )
        except DuplicateKeyError:
            print("Duplicate update ignore:", update_id)
            return {"status": "duplicate"}

    background_tasks.add_task(process_update, body)
    return {"status": "ok"}

    

@app.get("/db-check")
async def db_check():
    await db.command("ping")
    return {"db": "connected"}