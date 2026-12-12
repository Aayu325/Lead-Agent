import os
import json
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = 768                                                                # model har text ko 768 numbers
INDEX_NAME = "kb_vector_index"
MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.70"))
KB_FILE = Path(__file__).parent / "kb" / "knowledge.json"


async def embed(texts: list[str], task: str) -> list[list[float]]:
    """Texts ko vectors mein badalta hai. task: RETRIEVAL_DOCUMENT ya RETRIEVAL_QUERY."""
    result = await client.aio.models.embed_content(
        model=EMBED_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task, output_dimensionality=EMBED_DIM),
    )
    return [e.values for e in result.embeddings]


async def ingest(db) -> int:
    """knowledge.json ko embed karke kb_chunks mein save karta hai. Dobara chalane par duplicate nahi banta.ye function knowledge ko MongoDB mein upload/update karta hai, customer ke question ka answer nahi deta."""
    chunks = json.loads(KB_FILE.read_text(encoding="utf-8"))             # kb_File -> JSON
    vectors = await embed(
        [f"{c['title']}: {c['text']}" for c in chunks], "RETRIEVAL_DOCUMENT"     # Tile and text combnined.
    )

    for chunk, vector in zip(chunks, vectors):    #zip() dono lists ke corresponding elements ko pair karta hai
        doc = {
            "chunk_id": chunk["id"],
            "title": chunk["title"],
            "text": chunk["text"],
            "embedding": vector,
        }
        await db.kb_chunks.replace_one({"chunk_id": chunk["id"]}, doc, upsert=True)

    ids = [c["id"] for c in chunks]
    await db.kb_chunks.delete_many({"chunk_id": {"$nin": ids}})
    return len(chunks)


async def retrieve(db, query: str, k: int = 3) -> list[dict]:
    """Sawal se milte-julte top k chunks deta hai, score ke saath."""
    query_vector = (await embed([query], "RETRIEVAL_QUERY"))[0]
    pipeline = [
        {
            "$vectorSearch": {                            # relevant chunks search karega.
                "index": INDEX_NAME,
                "path": "embedding",
                "queryVector": query_vector,
                "numCandidates": 50,                      # MongoDB ko approximately 50 candidate documents consider karne ke liye kehta hai.
                "limit": k,
            }
        },
        {
            "$project": {                              # result mein kaunse fields return karne hain, decide karega.
                "_id": 0,                                
                "chunk_id": 1,                         # 0 - Nahi dikhana and 1 - dikhana
                "title": 1,
                "text": 1,
                "score": {"$meta": "vectorSearchScore"},   #Ye MongoDB ko bolta hai ki is document ka Vector Search score bhi result mein include karo.
            }
        },
    ]
    return await db.kb_chunks.aggregate(pipeline).to_list(length=k)

async def retrieve_relevant(db, query: str, k: int = 3, min_score: float | None = None) -> list[dict]:
    """Threshold se upar ke chunks deta hai. Search fail ho toh bot ko girne nahi deta, khali list deta hai."""
    threshold = MIN_SCORE if min_score is None else min_score
    try:
        results = await retrieve(db, query, k)
    except Exception as e:
        print("RAG retrieve fail:", e)
        return []
    return [r for r in results if r["score"] >= threshold]