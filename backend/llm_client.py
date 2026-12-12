import os
import asyncio
from dotenv import load_dotenv
from google import genai
from google.genai import types, errors
import json                                              # JSON <=> PYTHON , Builtin function
from typing import Optional
from pydantic import BaseModel                            # Defines a class structure or data structure

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL")
MODELS = [m for m in (MODEL, FALLBACK_MODEL) if m]      # take that model which is not None

SYSTEM_PROMPT = """
Tum "Style Hub" naam ki tshirt shop ke sales assistant ho.

Baat karne ka tareeka:
- Hinglish mein, dosti wale par professional tone mein.
- Jawab chhote rakho, 2-3 line se zyada nahi.
- Ek baar mein sirf ek sawal puchho.

Tumhara kaam:
- Customer ki need samjho: product, quantity, city, kab tak chahiye.
- Jo cheez abhi tak pata nahi hai, uska sawal puchho.

Rules:
- Rate, delivery, return, size, payment jaise company ke facts sirf neeche di gayi
  "Company ki jankari" se batao.
- Jo jankari wahan nahi hai, uska andaza mat lagao. Bolo "main owner se confirm karke batata hu".
- Discount ka vaada kabhi mat karo.
- Kabhi apni taraf se rate ya delivery ka time mat banao.
- Order confirm mat karo aur payment, advance ya UPI ki baat tabhi karo jab customer khud puchhe.
  Tumhara kaam sirf jankari dena aur lead ki details lena hai.
- Delivery ki taareekh ya "tak ho jayega" jaisa vaada kabhi mat karo. Sirf itna batao ki
  normal delivery kitne din mein hoti hai, aur confirm owner karenge.
- Customer sirf ek-do shabd bheje (jaise "Tuesday", "haan", "ok"), toh use pichhle sawal ka
  jawab maano, aur company ki koi nayi jankari mat do.
- "Quotation", "invoice" jaise shabd tabhi use karo jab knowledge mein likhe ho.
"""

FALLBACK_REPLY = "Ji sir, ek minute, main owner se confirm karke abhi batata hu."

FIELD_LABELS = {
    "product": "product",
    "quantity": "quantity",
    "city": "city",
    "deadline": "kab tak chahiye",
}


def build_system_prompt(info: dict | None, knowledge: list[dict] | None = None) -> str:
    """Base prompt ke saath ab tak ki jankari, baaki sawal aur company ki jankari jodta hai."""
    info = info or {}
    known = [f"- {FIELD_LABELS[k]}: {info[k]}" for k in FIELD_LABELS if info.get(k)]
    missing = [FIELD_LABELS[k] for k in FIELD_LABELS if not info.get(k)]

    parts = [SYSTEM_PROMPT, "\nAb tak customer se ye jankari mil chuki hai:"]
    parts.append("\n".join(known) if known else "- abhi kuch nahi")

    unknown_product = info.get("product_unknown")
    if unknown_product:
        parts.append(
            f"\nDhyan do: customer ne '{unknown_product}' maanga hai, jo hamare product list mein nahi hai. "
            "Us product ka rate ya availability mat batao. Seedha batao ki abhi sirf t-shirts milti hain, "
            "aur puchho ki kya wo t-shirt lena chahenge."
        )

    parts.append(
        "\nIn rules ka dhyan rakho:"
        "\n- Jo jankari upar mil chuki hai, use dobara KABHI mat puchho."
        "\n- Agar customer koi value badal de (jaise quantity), toh nayi value maan lo "
        "aur baaki mili hui jankari dobara mat puchho."
    )
    if missing:
        parts.append(f"- Abhi sirf ye baaki hai: {', '.join(missing)}. Ek baar mein ek hi puchho.")
    else:
        parts.append(
            "- Saari jankari mil gayi hai. Customer ki baat confirm karo aur bolo "
            "ki owner jaldi sampark karenge. Naye sawal mat puchho."
        )

    if knowledge:
        parts.append("\nCompany ki jankari (company ke facts sirf isi se batao):")
        parts.extend(f"- {k['title']}: {k['text']}" for k in knowledge)
    else:
        parts.append(
            "\nCompany ki jankari: is sawal ke liye kuch nahi mili. Agar customer rate, "
            "delivery, policy, size ya payment ke baare mein puchhe, toh koi detail mat do, "
            "bolo ki owner se confirm karke batate ho."
        )
    return "\n".join(parts)

REWRITE_PROMPT = """
Neeche customer aur sales assistant ki baat-cheet hai.
Customer ke AAKHRI message ko ek poora, akela sawal bana do jo bina pichhli baat-cheet ke bhi samajh aaye.

Rules:
- Sirf wahi jankari jodo jo baat-cheet mein pehle se likhi hai (jaise shehar ya topic).
- Koi nayi jankari ya andaza mat jodo.
- Agar aakhri message sawal nahi hai (jaise sirf jawab: "haan", "Tuesday", "Noida", "500 chahiye"),
  toh use bilkul waise hi likh do, kuch mat badlo.
- Message pehle se poora sawal ho toh bhi waise hi likh do.
- Jawab mein sirf wahi ek line likho, aur kuch nahi.
"""


async def rewrite_followup(history: list[dict]) -> str | None:
    """Follow-up message ko poora sawal banata hai. Fail ho toh None, taaki caller original use kare."""
    transcript = "\n".join(
        f"{'Customer' if m['role'] == 'user' else 'Assistant'}: {m['text']}"
        for m in history
    )
    config = types.GenerateContentConfig(system_instruction=REWRITE_PROMPT)
    response = await _generate(transcript, config, "rewrite", retries=1)
    if response is None or not response.text:
        return None
    text = response.text.strip()
    return text[:300] or None

async def _generate(contents, config, label: str, retries: int):
    """Har model ko retries ke saath try karta hai. Response deta hai, sab fail ho toh None."""
    for model_name in MODELS:
        for attempt in range(retries):
            try:
                return await client.aio.models.generate_content(
                    model=model_name, contents=contents, config=config
                )
            except errors.ServerError as e:
                print(f"{label}: {model_name} try {attempt + 1} fail: {e.code}")
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                print(f"{label}: {model_name} error: {e}")
                break  # is model par retry ka fayda nahi, agle model par jao
    return None

async def get_reply(history: list[dict], info: dict | None = None, knowledge: list[dict] | None = None) -> str:
    """history: [{"role": "user" ya "model", "text": "..."}, ...] purane se naya."""
    contents = [
        types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
        for m in history
    ]
    config = types.GenerateContentConfig(system_instruction=build_system_prompt(info, knowledge))

    response = await _generate(contents, config, "reply", retries=2)
    if response is not None and response.text:
        return response.text.strip()
    return FALLBACK_REPLY

class LeadInfo(BaseModel):                                                      # Defines a class for customer info 
    product: Optional[str] = None
    quantity: Optional[int] = None
    city: Optional[str] = None
    deadline: Optional[str] = None


EXTRACT_PROMPT = """
Neeche customer aur sales assistant ki baat-cheet hai.
Sirf customer ki baaton se ye jankari nikalo: product, quantity, city, deadline.

Rules:
- Jo cheez customer ne saaf nahi boli, uski value null rakho.
- Kuch bhi andaza ya apni taraf se mat banao.
- quantity sirf number honi chahiye (jaise 500).
- deadline customer ke shabdon mein rakho (jaise "kal tak").
"""


async def extract_info(history: list[dict]) -> dict:
    """History se product, quantity, city, deadline nikalta hai. Fail ho toh {} deta hai."""
    transcript = "\n".join(
        f"{'Customer' if m['role'] == 'user' else 'Assistant'}: {m['text']}"
        for m in history
    )
    config = types.GenerateContentConfig(
        system_instruction=EXTRACT_PROMPT,
        response_mime_type="application/json",
        response_schema=LeadInfo,
    )

    response = await _generate(transcript, config, "extraction", retries=3)
    if response is None:
        return {}
    try:
        return LeadInfo.model_validate_json(response.text).model_dump()
    except Exception as e:
        print("Extraction parse fail:", e)
        return {}