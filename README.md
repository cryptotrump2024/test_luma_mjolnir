# Luma DealFlow

**Deal flow automation for Web3 capital desks.** Based on the Mjolnir Capital v2.0 specification.

Two-system architecture: **Inbound Capture** (event-driven) + **Outbound Hunting** (weekly batch). AI scoring, parallel enrichment, automated outreach.

---

## Quick Start (2 minutes)

```bash
# 1. Clone the repo
cd luma-dealflow

# 2. Start (one command)
python start.py
```

That's it. Opens at http://localhost:8000. Dashboard, API docs, everything.

---

## Manual Start (if you prefer)

```bash
pip install -r requirements.txt
cp .env.example .env    # Edit with your keys
uvicorn app.main:app --reload
```

---

## What You Need to Get Running

| Requirement | Status | Where to get it |
|---|---|---|
| Python 3.11+ | Required | python.org |
| Claude API key | **Critical** — scoring won't work without this | [console.anthropic.com](https://console.anthropic.com) — add $5-10 credit |
| Airtable | Recommended | Free account — [setup guide](docs/AIRTABLE_SETUP.md) |
| Other APIs | Optional | [Free API guide](docs/FREE_API_SETUP.md) — all free tiers |

**With just the Claude key, the system works.** Everything else is a bonus.

---

## Architecture

```
INBOUND (System A)                           OUTBOUND (System B)
Telegram / Email / Twitter / Manual   -->    RootData / CryptoRank / DefiLlama / Twitter
            |                                         |
            v                                         v
    [Capture Pipeline]                        [Target List Builder]
    - Classify (Claude Sonnet)                - Filter (>$2M, pillar fit)
    - Extract (structured fields)             - Enrich (parallel x6)
    - Write to Airtable                       - Score (Claude Opus)
            |                                 - Sequence (Smartlead/AgentMail)
            v                                         |
    [Enrichment — Parallel x6]                       v
    - RootData (team, raises)             [Principal closes]
    - DefiLlama (TVL, fees)   ========>>
    - CoinGecko (market cap)  ========>>   ROUTING
    - Twitter (narrative)     ========>>   PLOS >= 7  --> Principal (manual TG)
    - Apollo (contacts)       ========>>   PLOS 4-7   --> Triage queue
    - Hunter (emails)         ========>>   PLOS < 4   --> Archive
            |
            v
    [Scoring — PLOS 0-10]
    - Hard exclusions first
    - Type-aware rubric (project/counterparty/fund)
    - Partner fit matching
            |
            v
    [Outreach Drafting]
    - 3-touch email sequences
    - Telegram opener (manual layer)
```

---

## API Endpoints

| Method | Path | What it does |
|---|---|---|
| `POST` | `/api/v1/capture` | Capture a lead from any source |
| `GET` | `/api/v1/opportunities` | List opportunities (filter by queue) |
| `GET` | `/api/v1/opportunities/{id}` | Get single opportunity |
| `POST` | `/api/v1/opportunities/{id}/enrich` | Trigger enrichment |
| `POST` | `/api/v1/opportunities/{id}/score` | Run PLOS scoring |
| `POST` | `/api/v1/opportunities/{id}/route` | Manual route override |
| `GET` | `/api/v1/stats` | Dashboard statistics |
| `POST` | `/webhooks/email` | Email webhook |
| `POST` | `/webhooks/{source}` | Generic source webhook |
| `GET` | `/` | Dashboard |
| `GET` | `/health` | Health check |

Full docs at http://localhost:8000/docs

---

## Project Structure

```
luma-dealflow/
  start.py              # One-command startup
  .env.example          # Copy to .env, fill in keys
  requirements.txt      # pip install -r requirements.txt
  app/
    main.py             # FastAPI app entry point
    core/
      config.py         # Settings (env vars)
      airtable_client.py # Database operations
      partners.py       # T1/T2/T3 partner registry
      partners.json     # Your partner list
      user_profiles.py  # Team of 5 config
      users.json        # Team member profiles
    models/
      schemas.py        # All data models
    prompts/
      claude_prompts.py # All 7 Claude prompts (spec verbatim)
    services/
      claude_service.py # AI layer (classify, extract, score, draft)
      agentmail_client.py # Email integration
    capture/
      pipeline.py       # Core capture pipeline
      telegram_bot.py   # Telegram userbot (optional)
      webhook_handlers.py # Webhook routes
    enrichment/
      *_client.py       # 6 API clients (RootData, DefiLlama, etc.)
      enrichment_orchestrator.py # Parallel fan-out
    scoring/
      engine.py         # PLOS scoring + routing
    outreach/
      smartlead_client.py # Email campaign API
      sequences.py      # 9 email templates (3 variants x 3 touches)
      reply_handler.py  # Reply processing
      outbound_hunter.py # Weekly batch builder
    workflows/
      orchestrator.py   # Full pipeline orchestration
    api/
      routes.py         # REST API endpoints
    dashboard/
      templates/        # 6 HTML dashboard pages
  docs/
    AIRTABLE_SETUP.md   # Step-by-step Airtable guide
    FREE_API_SETUP.md   # How to get all free API keys
```

---

## Monthly Cost (All Free Tiers)

| Service | Cost | Data |
|---|---|---|
| DefiLlama | **$0** | Unlimited — TVL, fees, treasury |
| CoinGecko | **$0** | 10K calls/mo — market cap, price |
| RootData | **$0** | 50 calls/day — team, raises |
| Apollo | **$0** | 10K credits/mo — contacts |
| Hunter | **$0** | 25 searches/mo — emails |
| AgentMail | **$0** | 3K emails/mo — outreach |
| Claude | **~$3-60** | Pay per use — *only paid requirement* |
| **TOTAL** | **$3-60/mo** | |

---

## Six Service Pillars

1. **OTC Block Trades** — Large token block trades
2. **Token-Backed Lending** — Loans collateralized by tokens
3. **Market Making Introductions** — MM partner connections
4. **Structured Liquidation** — Orderly token liquidation
5. **Primary Capital Formation** — Early-stage capital raises
6. **Secondaries Placement** — Secondary market deals

Edit in `.env`: `PILLARS=...`

---

## Docker (Optional — for later)

The `Dockerfile` and `docker-compose.yml` are there if you want to deploy to a server later. For local development, `python start.py` is all you need.

---

## License

Internal — Confidential.
