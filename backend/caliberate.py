import asyncio
from db import db
from rag import retrieve

# Wo sawal jinka jawab tumhare knowledge.json mein HAI (apni entries ke hisaab se badlo)
SHOULD_ANSWER = [
    "kitne din lagenge pahunchne mein",
    "agar piece kharab nikla toh?",
    "paise kaise dene hain",
    "tshirt ka rate kya hai",
    "kaunse size milte hain",
]

# Wo sawal jinka jawab knowledge.json mein NAHI hai
SHOULD_NOT = [
    "aaj mausam kaisa hai",
    "cricket ka score kya hai",
    "AC ka price kya hai",
    "owner ka naam kya hai",
    "namaste",
    "Tuesday",
    "haan",
    "ok",
    "theek hai",
    "Noida",
]


async def top_score(query: str) -> float:
    results = await retrieve(db, query, k=1)
    await asyncio.sleep(1)
    return results[0]["score"] if results else 0.0


async def main():
    good, bad = [], []
    for q in SHOULD_ANSWER:
        s = await top_score(q)
        good.append(s)
        print(f"ANSWER     {s:.3f}  {q}")
    for q in SHOULD_NOT:
        s = await top_score(q)
        bad.append(s)
        print(f"NA-ANSWER  {s:.3f}  {q}")

    print(f"\nANSWER wale sawalon ka sabse kam score:   {min(good):.3f}")
    print(f"NA-ANSWER wale sawalon ka sabse zyada score: {max(bad):.3f}")
    if min(good) > max(bad):
        print(f"Dono ke beech ka number rakho, jaise {(min(good) + max(bad)) / 2:.2f}")
    else:
        print("Dono overlap kar rahe hain. Knowledge entries behtar likho ya sawal badlo.")


asyncio.run(main())