import os
from bson import ObjectId      # extract document's id from mongodb
from bson.errors import InvalidId     # to tackle error if wrogng id is given
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import APIKeyHeader

from db import db
from metrics import average_response_time

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False) # jab api request iss header se aayegi tto hi dashboard open hoga ya acess milega


def verify_key(key: str | None = Depends(api_key_header)): #Depends() ka kaam hai kisi function ya service ka result automatically doosre function ko provide karna.
    expected = os.getenv("DASHBOARD_API_KEY")
    if not expected or key != expected:
        raise HTTPException(status_code=401, detail="Invalid API key")


router = APIRouter(prefix="/api", dependencies=[Depends(verify_key)]) #Iska matlab is router ke har endpoint ke URL ke aage /api lag jayega.


def serialize(doc: dict) -> dict:
    """Mongo document ko JSON-safe banata hai (ObjectId ko text mein badalta hai)."""
    out = {}
    for key, value in doc.items():
        if isinstance(value, ObjectId):         # agar value objeectid mai hai tto str mai
            out[key] = str(value)
        elif isinstance(value, dict):
            out[key] = serialize(value)          # agar nested dictionary hai tto recursion
        else:
            out[key] = value                      # nahi tto same valu
    return out


@router.get("/leads")
async def list_leads(temperature: str | None = None, limit: int = Query(50, le=200)):
    query = {"temperature": temperature} if temperature else {}
    cursor = db.leads.find(query).sort("last_message_at", -1).limit(limit)
    leads = await cursor.to_list(length=limit)
    return [serialize(lead) for lead in leads]


@router.get("/leads/{lead_id}/messages")
async def lead_messages(lead_id: str):
    try:
        oid = ObjectId(lead_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid lead id")

    lead = await db.leads.find_one({"_id": oid})
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    cursor = db.messages.find({"lead_id": oid}).sort("created_at", 1)
    messages = await cursor.to_list(length=500)
    return {"lead": serialize(lead), "messages": [serialize(m) for m in messages]}


@router.get("/approvals/pending")
async def pending_approvals():
    cursor = db.approvals.find({"status": "pending"}).sort("created_at", 1)
    items = await cursor.to_list(length=100)
    return [serialize(a) for a in items]


@router.get("/metrics")
async def get_metrics():
    total = await db.leads.count_documents({})
    by_temperature = {}
    for temp in ("hot", "warm", "cold"):
        by_temperature[temp] = await db.leads.count_documents({"temperature": temp})
    by_temperature["unscored"] = total - sum(by_temperature.values())

    inbound = await db.messages.count_documents({"direction": "inbound"})
    outbound = await db.messages.count_documents({"direction": "outbound"})
    pending = await db.approvals.count_documents({"status": "pending"})

    cursor = db.messages.find({}).sort("created_at", -1).limit(500)
    recent = await cursor.to_list(length=500)
    recent.reverse()

    return {
        "total_leads": total,
        "leads_by_temperature": by_temperature,
        "messages": {"inbound": inbound, "outbound": outbound},
        "pending_approvals": pending,
        "avg_response_seconds": average_response_time(recent),
    }