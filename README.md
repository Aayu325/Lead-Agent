# Lead Agent: AI Sales Assistant for Indian T-Shirt Sellers (Hinglish)

An AI sales assistant that replies to customer enquiries in **Hinglish** within seconds, collects order details, scores the lead, and calls the owner only when a human is actually needed. It runs on Telegram and is built for small Indian sellers who lose customers because they reply late.

> **Try it live:** Telegram bot [@aayush_lead_agent_bot](https://t.me/aayush_lead_agent_bot) · **Dashboard:** [lead-agent-v92c.onrender.com](https://lead-agent-v92c.onrender.com/) (login needs an API key, so it is not publicly viewable) · **Demo video:** _add link here_

---

## Why this project exists

A small seller gets enquiries all day ("rate kya hai?", "500 piece chahiye"). They are busy, they reply late, and the customer buys from someone else. This bot:

- replies instantly, in the language the customer actually writes,
- asks only for what is still missing (product, quantity, city, deadline),
- decides how serious the lead is (hot / warm / cold),
- stops and asks the owner before talking about discounts, refunds, or very large orders.

## Try it live

1. Open [@aayush_lead_agent_bot](https://t.me/aayush_lead_agent_bot) on Telegram and press **Start**.
2. Chat like a real customer, for example:
   - `bhai tshirt ka rate kya hai?`
   - `delivery kitne din mein hogi?`
   - `500 chahiye, Delhi mein, kal tak`
   - `20% discount do` (this triggers the owner-approval flow)

> The API runs on a free hosting tier that sleeps when idle, so the **first reply can take 1-2 minutes**. Conversations are stored for demo and debugging, so please do not share personal information.

## Why it is T-shirt specific and in Hinglish (on purpose)

This is a deliberate design choice, not a limitation of the code.

**Hinglish.** Indian customers do not write formal English or Hindi in chat. They write romanised Hindi mixed with English: *"bhai 500 tshirts chahiye Delhi mein, kal tak"*. Most chatbots handle this badly. Here, the bot **understands and replies in Hinglish**, and the owner-side messages (alerts, commands) are in Hinglish too, so a seller with no technical background can read and use everything easily.

**One business, one domain.** Instead of a vague "generic chatbot", the project targets a single, realistic case: a t-shirt seller. This keeps the pieces tight and testable:

- a small knowledge base (rate, delivery, returns, sizes, payment) the bot can answer from,
- clear guardrails (discounts, refunds, big orders),
- a fixed product catalog, so the bot can tell "t-shirt" from something the shop does not sell.

**Easy to adapt.** Nothing about the business is hard-coded in the logic. To reuse it for another seller, change two files:

| File | What to change |
|---|---|
| `backend/kb/knowledge.json` | Products, rates, delivery, policies |
| `backend/playbook.yaml` | Escalation words, order limit, canned replies |

## Features

- **Hinglish conversation** with short, friendly replies (Gemini).
- **Grounded answers (RAG).** Rates and policies come from a knowledge base in MongoDB Atlas Vector Search, not from the model's imagination. If the answer is not in the knowledge base, the bot says it will confirm with the owner.
- **Follow-up understanding.** Short messages like *"aur Jaipur ke liye?"* are rewritten into full questions before searching.
- **Structured lead extraction:** product, quantity, city, deadline. Missing information is never guessed.
- **Explainable lead scoring** with plain rules (not an LLM), so every score can be justified and unit-tested.
- **Guardrails before the AI.** Discount requests, refund/complaint words, and large orders are caught by rules in `playbook.yaml`; the message never reaches the LLM.
- **Human approval flow.** The owner gets an alert with a code and answers from Telegram: `/reply <code> <message>`.
- **Hot-lead alerts**, sent exactly once per lead (atomic update, no duplicates).
- **Reliability:** retries with a fallback model, duplicate-update protection, graceful fallback replies when the LLM is down.
- **Dashboard** (React): metrics, leads, live conversations, pending approvals.
- **Audit log:** every guardrail trigger and owner reply is stored with a timestamp.
- **Unknown products are flagged, not guessed.** Anything outside the catalog is stored as `product_unknown` and never counts as a hot lead.

## Architecture

```mermaid
graph TD;
    start([start]) --> extract
    start --> rewrite_query
    rewrite_query --> retrieve
    extract --> guardrail
    retrieve --> guardrail
    guardrail -.->|allow| answer
    guardrail -.->|escalate| escalate
    answer --> score_and_alert
    score_and_alert --> finish([end])
    escalate --> finish
```

`extract` and `rewrite_query → retrieve` run **in parallel**, and `guardrail` waits for both, so the guardrail always sees the latest extracted info.

**Request flow**

1. Telegram sends the message to `POST /telegram/webhook`.
2. The server checks the secret token, ignores a repeated `update_id`, replies `200` immediately, and processes in the background.
3. `process_update` handles owner commands, `/start`, non-text messages, creates or finds the lead, stores the message, and holds the customer in a "waiting for owner" state if an approval is pending.
4. The LangGraph pipeline above decides the reply: normal answer, or escalate to the owner.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| Agent orchestration | LangGraph |
| LLM | Google Gemini (primary + fallback model) |
| Retrieval | Gemini embeddings (768-d) + MongoDB Atlas Vector Search |
| Database | MongoDB Atlas (leads, messages, approvals, audit logs, knowledge chunks) |
| Channel | Telegram Bot API (webhook) |
| Dashboard | React (Vite) |
| Tests | pytest |
| Hosting | Render (API and static dashboard) |

## Example conversation

```
Customer: bhai tshirt ka rate kya hai?
Bot:      Ji sir, standard round neck tshirt Rs 180 per piece hai. Kitne piece chahiye?
Customer: 500, Delhi mein, kal tak
Bot:      Done sir, main owner ko bata deta hu, wo aapse jaldi sampark karenge.

Owner gets:
  🔥 Naya HOT lead!
  Naam: Rahul | Product: tshirt | Quantity: 500 | City: Delhi | Deadline: kal tak
  Score: 100/100
```

```
Customer: 20% discount do
Bot:      Ji sir, ye baat main owner ko bata deta hu, wo jaldi aapse khud baat karenge.

Owner gets:
  ⚠️ Owner ki zaroorat hai!  (wajah: customer ne discount ki baat ki)
  Jawab dene ke liye: /reply a1b2c3 <aapka message>

Owner:    /reply a1b2c3 Ji sir, 500 se zyada par 5% mil jayega
```

## Owner commands (Telegram)

| Command | What it does |
|---|---|
| `/pending` | List customers waiting for the owner |
| `/reply <code> <message>` | Send your answer to that customer |
| `/close <code>` | Close an approval without sending a message |

## Configuration

**`backend/playbook.yaml`** (owner rules, no code change needed)

```yaml
standard_rate: 180
max_order_value: 100000
escalate_keywords: [refund, complaint, legal, scam, fraud]
discount_keywords: [discount, sasta, rate kam, offer]
holding_reply: "Ji sir, ye baat main owner ko bata deta hu, wo jaldi aapse khud baat karenge."
```

**`backend/kb/knowledge.json`** is a list of short, self-contained entries (`id`, `title`, `text`). Edit it, run `python ingest_kb.py`, and the bot uses the new answers immediately.

## Project structure

```
lead-agent/
├── backend/
│   ├── main.py            # FastAPI app, webhook, owner commands
│   ├── bot_graph.py       # LangGraph pipeline
│   ├── llm_client.py      # Gemini: reply, extraction, query rewrite
│   ├── rag.py             # Embeddings, ingest, vector search
│   ├── guardrails.py      # Rule checks from playbook.yaml
│   ├── scoring.py         # Explainable lead scoring
│   ├── products.py        # Product catalog matching
│   ├── alerts.py          # Owner alert texts
│   ├── owner_commands.py  # /pending, /reply, /close parser
│   ├── dashboard.py       # Read-only REST API for the dashboard
│   ├── metrics.py         # Response-time metric
│   ├── telegram.py        # Channel adapter (send message)
│   ├── db.py              # MongoDB connection
│   ├── playbook.yaml
│   ├── kb/knowledge.json
│   ├── evals/             # Accuracy evaluation scripts and test cases
│   └── tests/             # pytest unit tests
└── dashboard/             # React dashboard (Vite)
```

## Run it locally

**Prerequisites:** Python 3.12+, Node.js, a MongoDB Atlas cluster, a Telegram bot token (from @BotFather), a Gemini API key.

```bash
git clone https://github.com/YOUR_USERNAME/lead-agent.git
cd lead-agent/backend
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # then fill in the values
```

**Environment variables (`backend/.env`)**

| Variable | Purpose |
|---|---|
| `MONGO_URI`, `DB_NAME` | MongoDB Atlas connection |
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_WEBHOOK_SECRET` | Random string; Telegram sends it with every request |
| `OWNER_CHAT_ID` | Telegram chat ID that receives alerts and can use `/reply` |
| `GEMINI_API_KEY` | Gemini API key |
| `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Primary and backup chat models |
| `GEMINI_EMBED_MODEL` | Embedding model (`gemini-embedding-001`) |
| `RAG_MIN_SCORE` | Minimum similarity for a chunk to be used |
| `DASHBOARD_API_KEY` | Key the dashboard sends as `X-API-Key` |
| `DASHBOARD_ORIGINS` | Comma-separated dashboard URLs allowed by CORS |

**Create the vector index** (Atlas → Search & Vector Search → Create, "Bring your own embeddings"): database `lead_agent`, collection `kb_chunks`, index name `kb_vector_index`:

```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine" }
  ]
}
```

**Load the knowledge base and start the server**

```bash
python ingest_kb.py
uvicorn main:app --reload
```

**Connect Telegram** (use ngrok for local testing, or your deployed URL):

```bash
python set_webhook.py https://YOUR-PUBLIC-URL
```

**Dashboard**

```bash
cd ../dashboard
npm install
cp .env.example .env           # VITE_API_URL=http://127.0.0.1:8000
npm run dev
```

## Deployment

The API runs as a Render web service (root directory `backend`, start command `uvicorn main:app --host 0.0.0.0 --port $PORT`) and the dashboard as a Render static site (root directory `dashboard`, publish directory `dist`, `VITE_API_URL` set to the API URL). After deploying, run `set_webhook.py` against the API URL and add the dashboard URL to `DASHBOARD_ORIGINS`.

## Testing and evaluation

```bash
python -m pytest                  # unit tests: scoring, guardrails, commands, routing, metrics
python -m evals.run_eval          # extraction, temperature and guardrail accuracy
python -m evals.run_rag_eval      # retrieval, no-answer and follow-up accuracy
```

Results on my own labelled test conversations (labels written by hand, not by AI):

| Metric | Result |
|---|---|
| Extraction, all fields correct | _fill after running_ |
| Lead temperature accuracy | _fill after running_ |
| Guardrail accuracy | _fill after running_ |
| Retrieval top-3 | _fill after running_ |
| No-answer handling | _fill after running_ |
| Follow-up retrieval, without vs with query rewrite | _fill after running_ |
| Average first-response time | about 5 s on the Gemini free tier (measured by the dashboard) |

## Design decisions

- **Rules for scoring, LLM for understanding.** The LLM extracts facts; plain code scores them. Same input always gives the same score, and each point can be explained to the owner.
- **Guardrails run before the model.** "Don't promise discounts" in a prompt is a request; a rule that stops the message from reaching the model is a guarantee.
- **Retrieval with a threshold.** Below the similarity threshold the bot gets no company facts and must say it will confirm with the owner, which reduces made-up rates and policies.
- **Atomic operations.** A unique index on Telegram's `update_id` prevents duplicate replies on retries; a conditional update ensures a hot-lead alert is sent once, and an owner reply can be applied only once.
- **Channel adapter.** Telegram-specific code lives in `telegram.py`, so another channel (for example WhatsApp) means a new adapter, not a rewrite.
- **Why Telegram first.** It needs no business verification and its token does not expire daily, so it is much faster to build and demo. WhatsApp is the natural next channel for real sellers.

## Known limitations

- **Free hosting sleeps.** The first message after a long idle period can take a minute or two. Telegram retries, and duplicate protection keeps replies from doubling.
- **Atlas IP access list is open (`0.0.0.0/0`)** because the free host has changing IPs. Access depends on a strong database password.
- **Dashboard auth is a shared API key** kept in `sessionStorage`; it is not a user-login system. The dashboard is read-only.
- **Order-value guardrail uses a single standard rate**, so it is a rough check, not per-product pricing.
- **Approvals are stored in MongoDB**, not through LangGraph's interrupt/checkpoint mechanism.
- **Gemini free tier** has rate limits and occasional 503s (handled with retries and a fallback model). Free-tier data may be used by Google, so use a paid tier for real customer data.
- Single product category (t-shirts) and a small sample knowledge base.

## Roadmap

- WhatsApp channel adapter
- Reply to customers from the dashboard (authenticated)
- Per-product pricing and a larger catalog
- Hybrid scoring (LLM-detected urgency and intent combined with the rule score)
- Photo/visiting-card lead capture

## Author

Built by **AAYUSH GOYAL** · [GitHub](https://github.com/Aayu325) 
