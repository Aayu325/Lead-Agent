import functools
import os
import secrets
import time
from datetime import datetime, timezone
from typing import Any, TypedDict

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph  # helps in worflow grph formation

from alerts import build_alert_text, build_escalation_text
from db import db
from guardrails import check_guardrails, drop_repeat_order_escalation, load_playbook
from llm_client import extract_info, get_reply, rewrite_followup
from rag import retrieve_relevant
from scoring import calculate_score
from telegram import send_message
from products import normalize_product

load_dotenv()

PLAYBOOK = load_playbook()
OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID")


class BotState(TypedDict, total=False):
    # process_update se aata hai
    lead_id: Any
    chat_id: int
    name: str
    text: str
    history: list[dict]
    known_info: dict
    t0: float
    # nodes banate hain
    info: dict
    search_query: str
    knowledge: list[dict]
    guard: dict
    reply: str
    outcome: str
    score: int
    temperature: str

#time calculate karne ka purpose hai pata lagana ki tumhare chatbot ka kaunsa step slow chal raha hai. Isse performance monitoring aur debugging hoti hai.

def timed(fn):                                   # fn -> that func whose time to be measure.
    """Har node ka time print karta hai."""
    @functools.wraps(fn)
    async def wrapper(state):
        start = time.perf_counter()               # perf_counter() high-precision timer hai.
        result = await fn(state)
        print(f"[node] {fn.__name__}: {time.perf_counter() - start:.2f}s")
        return result
    return wrapper


def needs_rewrite(text: str, history: list[dict]) -> bool:
    """Rewrite tabhi jab pichhli baat-cheet ho aur message 2 se 6 shabd ka (follow-up jaisa) ho."""
    return len(history) > 1 and 2 <= len(text.split()) <= 6


def route_after_guardrail(state: BotState) -> str:
    """Guardrail ke baad kahan jana hai."""
    return "escalate" if state["guard"]["action"] == "escalate" else "answer"


@timed
async def extract(state: BotState) -> dict:
    """Info nikalo, product normalize karo, DB mein save karo, purani info ke saath mila do."""
    new = await extract_info(state["history"])
    found = {k: v for k, v in new.items() if v is not None}

    unset = {}
    raw_product = found.pop("product", None)
    if raw_product:
        canonical = normalize_product(raw_product, PLAYBOOK.get("products", []))
        if canonical:
            found["product"] = canonical
            unset["info.product_unknown"] = ""
        else:
            found["product_unknown"] = raw_product

    merged = {**state.get("known_info", {}), **found}
    if unset:
        merged.pop("product_unknown", None)

    update = {}
    if found:
        update["$set"] = {f"info.{k}": v for k, v in found.items()}
    if unset:
        update["$unset"] = unset
    if update:
        await db.leads.update_one({"_id": state["lead_id"]}, update)

    return {"info": merged}


@timed
async def rewrite_query(state: BotState) -> dict:
    """Follow-up sawal ko poora sawal banao, taaki RAG sahi chunk dhundhe."""
    query = state["text"]
    if needs_rewrite(state["text"], state["history"]):
        query = await rewrite_followup(state["history"]) or state["text"]
    print("Search query:", query)
    return {"search_query": query}


@timed
async def retrieve(state: BotState) -> dict:
    """Knowledge base se kaam ke chunks dhundo."""
    knowledge = await retrieve_relevant(db, state["search_query"])
    return {"knowledge": knowledge}


@timed
async def guardrail(state: BotState) -> dict:
    """Taaza info ke saath rules check karo. Ek hi order par baar-baar escalate nahi."""
    guard = check_guardrails(state["text"], state["info"], PLAYBOOK)
    if guard.get("rule") == "high_order_value":
        handled = await db.approvals.distinct(
            "quantity", {"lead_id": state["lead_id"], "rule": "high_order_value"}
        )
        guard = drop_repeat_order_escalation(guard, state["info"].get("quantity"), handled)
    return {"guard": guard}


@timed
async def escalate(state: BotState) -> dict:
    """Approval banao, customer ko holding reply do, owner ko alert bhejo."""
    guard = state["guard"]
    code = secrets.token_hex(3)
    now = datetime.now(timezone.utc)

    await db.approvals.insert_one({
        "code": code,
        "lead_id": state["lead_id"],
        "chat_id": state["chat_id"],
        "customer_name": state["name"],
        "customer_text": state["text"],
        "quantity": state["info"].get("quantity"),
        "rule": guard["rule"],
        "reason": guard["reason"],
        "status": "pending",
        "created_at": now,
    })

    reply_text = PLAYBOOK["holding_reply"]
    await send_message(state["chat_id"], reply_text)

    await db.messages.insert_one({
        "lead_id": state["lead_id"],
        "text": reply_text,
        "direction": "outbound",
        "created_at": datetime.now(timezone.utc),
    })
    await db.audit_logs.insert_one({
        "lead_id": state["lead_id"],
        "event": "guardrail_triggered",
        "rule": guard["rule"],
        "reason": guard["reason"],
        "message_text": state["text"],
        "created_at": datetime.now(timezone.utc),
    })
    if OWNER_CHAT_ID:
        await send_message(
            int(OWNER_CHAT_ID),
            build_escalation_text(state["name"], state["text"], guard["reason"], code),
        )
    print("Guardrail:", guard["rule"])
    return {"reply": reply_text, "outcome": "escalated"}


@timed
async def answer(state: BotState) -> dict:
    """AI se reply likhwao, customer ko bhejo, save karo."""
    knowledge = state.get("knowledge", [])
    reply_text = await get_reply(state["history"], state["info"], knowledge)
    await send_message(state["chat_id"], reply_text)
    if state.get("t0") is not None:
        print(f"Reply latency (customer ko gaya): {time.perf_counter() - state['t0']:.2f}s")

    await db.messages.insert_one({
        "lead_id": state["lead_id"],
        "text": reply_text,
        "direction": "outbound",
        "sources": [k["chunk_id"] for k in knowledge],
        "created_at": datetime.now(timezone.utc),
    })
    return {"reply": reply_text, "outcome": "replied"}


@timed
async def score_and_alert(state: BotState) -> dict:
    """Reply ke baad: lead ka score nikalo, hot ho toh owner ko ek baar alert."""
    info = state.get("info") or {}
    if not info:
        return {}

    score, temperature = calculate_score(info)
    await db.leads.update_one(
        {"_id": state["lead_id"]},
        {"$set": {"score": score, "temperature": temperature}},
    )
    print(f"Score: {score} ({temperature}), info: {info}")

    if temperature == "hot" and OWNER_CHAT_ID:
        claim = await db.leads.update_one(
            {"_id": state["lead_id"], "alerted": {"$ne": True}},
            {"$set": {"alerted": True}},
        )
        if claim.modified_count == 1:
            lead = {"name": state["name"], "info": info}
            await send_message(int(OWNER_CHAT_ID), build_alert_text(lead, score))
            print("Owner ko alert bheja")

    return {"score": score, "temperature": temperature}


builder = StateGraph(BotState)

builder.add_node("extract", extract)
builder.add_node("rewrite_query", rewrite_query)
builder.add_node("retrieve", retrieve)
builder.add_node("guardrail", guardrail)
builder.add_node("escalate", escalate)
builder.add_node("answer", answer)
builder.add_node("score_and_alert", score_and_alert)

# Do raaste ek saath shuru
builder.add_edge(START, "extract")
builder.add_edge(START, "rewrite_query")
builder.add_edge("rewrite_query", "retrieve")

# Dono khatam hone par hi guardrail chalega
builder.add_edge(["extract", "retrieve"], "guardrail")

builder.add_conditional_edges(
    "guardrail",
    route_after_guardrail,
    {"escalate": "escalate", "answer": "answer"},
)
builder.add_edge("escalate", END)
builder.add_edge("answer", "score_and_alert")
builder.add_edge("score_and_alert", END)

graph = builder.compile()