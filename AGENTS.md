<!-- From: c:\Users\Sky2\Desktop\Luma_DealFlow\AGENTS.md -->
# AGENTS.md — Luma DealFlow

This file contains project-specific guidance for AI coding agents working on the Luma DealFlow codebase. Read this first before making any changes.

---

## Project Overview

**Luma DealFlow** is a Web3 capital solutions deal flow automation system. It is based on the Mjolnir Capital v2.0 specification. The system operates a two-pipeline architecture:

- **Inbound Capture** (event-driven): raw leads arrive from Telegram, email, Twitter, web forms, or manual entry. They are classified, have structured fields extracted, are enriched in parallel from external data sources, scored with a proprietary PLOS rubric (0–10), and routed to principal / triage / archive queues.
- **Outbound Hunting** (weekly batch): discovers high-signal Web3 opportunities from external data sources, enriches and scores them, then sequences cold outreach.

The system uses **Claude (Anthropic)** as its AI layer for classification, extraction, scoring, decision-maker inference, and outreach drafting. **Airtable** is the primary database, with an in-memory fallback when unconfigured.

---

## Technology Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.11+ |
| Web Framework | FastAPI ≥0.109 + Uvicorn |
| Data Validation | Pydantic v2 + pydantic-settings |
| HTTP Clients | httpx ≥0.26 |
| AI | anthropic ≥0.18 (AsyncAnthropic) |
| Database | Airtable via pyairtable ≥2.2 |
| Auth | bcrypt + starlette SessionMiddleware |
| Templates | Jinja2 ≥3.1 (dashboard pages) |
| Scheduling | aiocron (optional) or asyncio.sleep fallback |
| Resilience | tenacity ≥8.2 (retry decorators) |
| Env Config | python-dotenv ≥1.0 |

There is **no pyproject.toml, setup.py, or test suite** in this project. Dependencies are declared in `requirements.txt`.

---

## Project Structure

```
luma-dealflow/
  start.py              # One-command startup script
  requirements.txt      # pip dependencies
  .env.example          # Template for environment variables
  app/
    main.py             # FastAPI app entry point + dashboard page routes + auth routes
    core/
      config.py         # Pydantic-settings based config (reads .env)
      auth.py           # Session-based auth with bcrypt + role-based access control
      airtable_client.py # All DB ops with retry + fallback
      partners.py       # T1/T2/T3 partner registry with mandate matching
      partners.json     # Editable partner list
      user_profiles.py  # Team of up to 5 users with roles/outreach config
      users.json        # Editable team member profiles (also holds auth credentials)
    models/
      schemas.py        # All Pydantic models (Opportunity, scores, enrichment, etc.)
    prompts/
      claude_prompts.py # All 7 Claude prompts (spec verbatim)
    services/
      claude_service.py # AI layer singleton (classify, extract, score, draft)
      agentmail_client.py # Email integration client
    capture/
      pipeline.py       # Core capture pipeline (classify → extract → write)
      telegram_bot.py   # Telegram userbot (optional)
      webhook_handlers.py # Webhook routes for external sources
    enrichment/
      *_client.py       # 6 API clients (RootData, DefiLlama, CoinGecko, Twitter, Apollo, Hunter)
      enrichment_orchestrator.py # Parallel asyncio.gather fan-out
    scoring/
      engine.py         # PLOS scoring + hard exclusions + routing + Telegram notifications
    outreach/
      smartlead_client.py # Email campaign API
      sequences.py      # 9 email templates (3 variants × 3 touches)
      reply_handler.py  # Reply processing and sentiment classification
      outbound_hunter.py # Weekly batch builder
    workflows/
      orchestrator.py   # Full pipeline orchestration + scheduled jobs + inline enrichment
    api/
      routes.py         # REST API endpoints
    dashboard/
      templates/        # 7 Jinja2 HTML pages (dashboard, opportunities, enrichment, outreach, login, etc.)
  docs/
    AIRTABLE_SETUP.md   # Step-by-step Airtable guide
    FREE_API_SETUP.md   # How to get all free API keys
```

---

## Build and Run Commands

### Quick Start (recommended)
```bash
python start.py
```
This will:
1. Check for `.env` (copies from `.env.example` if missing)
2. Check/install dependencies from `requirements.txt`
3. Validate Airtable and Claude configuration
4. Start uvicorn with `--reload` on `http://localhost:8000`

### Manual Start
```bash
pip install -r requirements.txt
cp .env.example .env    # Edit with your keys
uvicorn app.main:app --reload
```

### Access Points
- Dashboard: `http://localhost:8000/`
- API docs (Swagger): `http://localhost:8000/docs`
- Health check: `GET /health` (main) or `GET /api/v1/health` (API router)

---

## Configuration

All configuration lives in `.env` and is loaded via `app.core.config.Settings` (pydantic-settings). Key required variables:

| Variable | Required? | Purpose |
|----------|-----------|---------|
| `ANTHROPIC_API_KEY` | **Yes** | Claude AI — the only paid requirement (~$3–60/mo) |
| `AIRTABLE_API_KEY` | Recommended | Database. Falls back to in-memory storage if missing |
| `AIRTABLE_BASE_ID` | Recommended | Airtable base identifier |
| `AUTH_ENABLED` | Optional | Set `true` to enable session-based dashboard/API auth |
| `SESSION_SECRET_KEY` | Optional | Required when `AUTH_ENABLED=true` |
| `TELEGRAM_*` | Optional | Telegram bot for principal notifications |
| `ROOTDATA_API_KEY` | Optional | Free tier 50 calls/day |
| `COINGECKO_API_KEY` | Optional | Free tier 10K calls/month |
| `APOLLO_API_KEY` | Optional | Free tier 10K credits/month |
| `HUNTER_API_KEY` | Optional | Free tier 25 searches/month |
| `SMARTLEAD_API_KEY` | Optional | Cold outreach campaigns |
| `AGENTMAIL_API_KEY` | Optional | Alternative email sender (free 3K emails/mo) |

See `docs/FREE_API_SETUP.md` for how to obtain all free API keys.

---

## Authentication & Authorization

`app/core/auth.py` implements session-based authentication using `starlette.middleware.sessions.SessionMiddleware` and bcrypt-hashed passwords stored in `app/core/users.json`.

- **Roles**: `admin`, `editor`, `viewer`
- **Method guards**: `DELETE` is restricted to `admin` only
- **API vs page behavior**: Unauthenticated API requests return `401`; unauthenticated page requests redirect to `/login`
- **Backward compatibility**: When auth is disabled (default), the system behaves as an anonymous admin
- FastAPI dependencies: `require_auth`, `require_admin`, `require_editor_or_admin`

To enable auth, set `AUTH_ENABLED=true` and `SESSION_SECRET_KEY=<strong-secret>` in `.env`, then add `password_hash` and `access_role` fields to entries in `users.json`.

---

## Code Style and Conventions

### Module Organization
- Every module starts with a docstring explaining its purpose.
- Use `logger = logging.getLogger(__name__)` in every module.
- Logging format: `%(asctime)s — %(name)s — %(levelname)s — %(message)s`.
- Use type hints throughout (`from __future__ import annotations` where needed).

### Singleton Pattern
Services use module-level singletons accessed via `get_*()` functions:
```python
_claude_service: Optional[ClaudeService] = None

def get_claude_service() -> ClaudeService:
    global _claude_service
    if _claude_service is None:
        _claude_service = ClaudeService()
    return _claude_service
```
Do **not** instantiate service classes directly in business logic.

### Retry Pattern
All external API calls use `tenacity` retry decorators:
```python
@retry(
    retry=retry_if_exception_type((Exception,)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)
```

### Naming Conventions
- Functions/variables: `snake_case`
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE`
- Private helpers: `_leading_underscore`
- Mock data generators: `_mock_*` prefix

### Error Handling
- Catch specific exceptions, log with `logger.error()` or `logger.exception()`.
- Never let an enrichment source failure crash the whole pipeline — use `asyncio.gather(..., return_exceptions=True)`.
- Airtable has an in-memory fallback when unconfigured; code should not assume Airtable is always available.

---

## Architecture Patterns

### Inbound Pipeline (per lead)
1. **Capture** — raw text arrives via any source channel
2. **Classify** — Claude determines lead type (project / counterparty / fund)
3. **Extract** — Claude pulls structured fields (raise size, contacts, pillars, etc.)
4. **Enrich** — parallel calls to RootData, DefiLlama, CoinGecko, Twitter, Apollo, Hunter
5. **Score** — PLOS rubric (0–10) with hard exclusions applied FIRST
6. **Route** — `≥7` → principal, `4–7` → triage, `<4` or excluded → archive
7. **Draft Outreach** — 3-touch email sequence + Telegram opener (if qualified)

### PLOS Scoring
Hard exclusion rules (in `app/scoring/engine.py`) are evaluated **before** any AI scoring:
- Pseudonymous founder + no track record
- Raise size below desk minimum
- No pillar fit
- Sanctioned jurisdiction
- Documented rug/exit scam history
- Recently closed-lost (<90 days) with no material change
- Token contract security fail
- Wallet provenance fail (counterparty)
- Unverifiable fund AUM (fund)
- Bad-faith behavior in CRM (fund)

### Enrichment Parallelism
All enrichment sources run concurrently via `asyncio.gather`. Target runtime: <60 seconds total. Individual source timeout is configurable via `ENRICHMENT_TIMEOUT_SECONDS` (default 30s).

**Note**: The `WorkflowOrchestrator` in `app/workflows/orchestrator.py` currently implements inline enrichment helpers (`_enrich_rootdata`, `_enrich_coingecko`, `_enrich_defillama`, etc.) as the primary enrichment path. Twitter and Apollo enrichment are placeholders (`return None`) awaiting API credentials. The standalone `app/enrichment/` clients exist for future extraction.

### Dashboard
The dashboard in `app/main.py` fetches real opportunity data from Airtable when configured; otherwise it falls back to empty state. Page routes serve Jinja2 templates from `app/dashboard/templates/`. All dashboard pages require authentication when `AUTH_ENABLED=true`.

---

## Key Data Models

All models are in `app/models/schemas.py` and use Pydantic v2. Important models:

- `Opportunity` — the central record spanning capture → enrichment → scoring → outreach
- `PLOSScoreResult` — score, breakdown dict, exclusion flag, partner fit list
- `ExtractedFields` — structured fields from Claude extraction
- `ClassificationResult` — lead type + confidence
- `EnrichmentRecord` — aggregated enrichment from all sources
- `OutreachSequence` — 3-touch email + Telegram opener

The `Opportunity.to_airtable_fields()` method flattens the model for Airtable writes.

---

## API Endpoints

Routers are registered in `app/main.py`:
- `/api/v1/*` — `app.api.routes`
- `/webhooks/*` — `app.capture.webhook_handlers`

Key endpoints:
- `POST /api/v1/capture` — Generic lead capture
- `GET /api/v1/opportunities` — List with queue filtering
- `POST /api/v1/opportunities` — Manual create (bypasses Claude pipeline)
- `GET /api/v1/opportunities/{id}` — Single record
- `PATCH /api/v1/opportunities/{id}` — Update fields
- `DELETE /api/v1/opportunities/{id}` — Delete (admin only)
- `POST /api/v1/opportunities/{id}/enrich` — Trigger enrichment
- `POST /api/v1/opportunities/{id}/score` — Run PLOS scoring
- `POST /api/v1/opportunities/{id}/route` — Manual route override
- `POST /api/v1/opportunities/{id}/reprocess` — Re-run capture pipeline on raw text
- `GET /api/v1/opportunities/{id}/contacts` — Linked contacts
- `GET /api/v1/stats` — Dashboard statistics
- `GET /api/v1/health` — System health check (deep)
- `GET /health` — Basic health check (main app)

---

## Testing

**There is currently no test suite in this project.** If you add tests:
- Create a `tests/` directory at the project root.
- Use `pytest`.
- Mock external API calls (Claude, Airtable, enrichment sources) rather than hitting live services.
- Consider adding tests for the scoring engine's hard exclusion rules and the capture pipeline's classification/extraction flow.

---

## Deployment Notes

- The project is designed to run as a single Python process with uvicorn.
- For production, disable `--reload` and use a proper ASGI server configuration.
- Scheduled jobs (weekly outbound, monthly recalibration) are started via `WorkflowOrchestrator.start_scheduler()` and run inside the same process using `aiocron` or an asyncio.sleep fallback.
- There is no Dockerfile or docker-compose in the repo yet (the README mentions they are "for later").

---

## Security Considerations

- **Never commit `.env`** — it contains API keys. `.gitignore` already excludes it.
- The `SECRET_KEY` setting exists but is not actively used for session/auth. Use `SESSION_SECRET_KEY` when enabling auth.
- Hard exclusion rules include sanctioned jurisdiction checks (`EXCLUDED_JURISDICTIONS`, `SANCTIONED_REGIONS` in `app/scoring/engine.py`).
- Email/webhook endpoints accept arbitrary JSON — validate `source` against known `SourceChannel` values before processing.
- Claude API calls include timeout wrappers to prevent indefinite hangs.
- Dashboard auth uses signed starlette sessions with `same_site="lax"`. Set `https_only=True` in production.

---

## Adding a New Enrichment Source

1. Create `app/enrichment/{source}_client.py` with an async `enrich()` method.
2. Add the client to `EnrichmentOrchestrator.__init__` and `enrich_lead()` in `app/enrichment/enrichment_orchestrator.py`.
3. Add corresponding Pydantic model in `app/models/schemas.py` under the "Enrichment Data" section.
4. Map the new data to Airtable fields in `WorkflowOrchestrator._run_parallel_enrichment()`.
5. Add the source name to `ALL_SOURCES` and update dashboard enrichment stats.

---

## Adding a New Capture Source

1. Add the source identifier to `SourceChannel` enum in `app/models/schemas.py`.
2. If it needs a webhook, add a handler in `app/capture/webhook_handlers.py`.
3. All sources must call `CapturePipeline.process(raw_text, source, ...)` — never write to Airtable directly from a capture source.
4. Update `docs/FREE_API_SETUP.md` if the source requires API credentials.

---

## Modifying Prompts

All Claude prompts live in `app/prompts/claude_prompts.py`. They are copied verbatim from the Mjolnir Capital specification. If you change a prompt:
- Keep the JSON output schema contract unchanged (models in `app/models/schemas.py` depend on it).
- Update the corresponding system prompt constant AND the user prompt template function.
- Test with actual Claude calls to verify JSON parseability.

---

## File to Edit for Common Tasks

| Task | File |
|------|------|
| Add env variable | `.env.example` + `app/core/config.py` |
| Change scoring thresholds | `.env` (`PLOS_THRESHOLD_*`) or `app/core/config.py` defaults |
| Change hard exclusion rules | `app/scoring/engine.py` |
| Add partner | Edit `app/core/partners.json` or use env vars |
| Add team member | Edit `app/core/users.json` |
| Change email templates | `app/outreach/sequences.py` |
| Change dashboard UI | `app/dashboard/templates/*.html` |
| Add API endpoint | `app/api/routes.py` or `app/capture/webhook_handlers.py` |
| Change Claude model | `.env` (`ANTHROPIC_MODEL_*`) |
| Change service pillars | `.env` (`PILLARS`) |
| Enable/disable auth | `.env` (`AUTH_ENABLED`, `SESSION_SECRET_KEY`) |
| Change auth roles / guards | `app/core/auth.py` |
