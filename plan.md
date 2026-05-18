# Luma DealFlow — Build Plan

## Overview
Build a complete, operational deal flow automation system called **Luma DealFlow** based on the Mjolnir Capital specification (v2.0) and Luis's architecture playbook. Two-system architecture: Inbound Capture & Qualification (System A) + Outbound Origination (System B).

## Tech Stack Decision
- **Backend**: Python 3.11+ with FastAPI (async, modern, replaceable)
- **Orchestration**: Custom Python workflow engine (n8n-compatible webhooks, but built in code for reliability and testability)
- **Storage**: Airtable (primary), SQLite (local cache/fallback)
- **AI Layer**: Claude API (Anthropic) — Sonnet for extraction/classification, Opus for scoring
- **Enrichment**: Parallel async HTTP clients to RootData, DefiLlama, CoinGecko, TwitterAPI.io, Apollo, Hunter.io
- **Outreach**: Smartlead API integration
- **Capture**: python-telegram-bot (Telegram), webhook handlers (email, forms, manual)
- **Dashboard**: React frontend (built later) OR FastAPI Jinja2 templates for Phase 1
- **Deployment**: Docker containerized, deploy-anywhere

## Architecture Principles (from spec)
1. Every component swap-out viable within 30 days
2. Every workflow readable by non-engineer in 15 minutes
3. Failure mode is recoverable without specialist intervention
4. Parallel enrichment, not sequential
5. Two-model AI architecture (Sonnet for extraction, Opus for scoring)
6. Capture is high-recall, qualification is high-precision

## Build Sequence

### Phase 1: Project Foundation & Airtable Schema (Week 1)
- Project scaffolding, Docker, config management
- Airtable base design with all tables and fields
- Airtable Python client with schema validation
- Environment configuration system (API keys, credentials)
- Logging, error handling, health checks

### Phase 2: Inbound Capture System (Week 1-2)
- Telegram userbot (read-only, keyword-filtered, forwards to webhook)
- Webhook endpoint for all capture sources (unified schema)
- Claude classifier prompt + API integration
- Claude extractor prompt + API integration
- Write structured records to Airtable
- Confidence routing (low confidence → manual review)

### Phase 3: Enrichment Pipeline (Week 2-3)
- Parallel enrichment engine (async fan-out)
- RootData API client
- DefiLlama API client
- CoinGecko API client
- TwitterAPI.io client
- Apollo API client
- Hunter.io client
- Decision-maker inference (Claude prompt)
- Merge/dedupe/upsert to Airtable
- Target: <60s runtime per lead, >80% complete rate

### Phase 4: Scoring & Routing (Week 3-4)
- PLOS scoring with all 3 type-aware rubrics (project, counterparty, fund)
- Hard exclusion rules (applied before scoring)
- Score breakdown tracking
- Routing by PLOS threshold:
  - ≥7: Principal Telegram notification
  - 4-7: Triage queue
  - <4: Archive
- Monthly recalibration workflow

### Phase 5: Outreach Automation (Week 4-6)
- Smartlead API integration
- 3-touch sequence templates (3 variants × 3 touches)
- Outreach drafter (Claude prompt)
- Reply intake webhook + sentiment analysis
- Telegram manual layer (draft opener generation)
- Deliverability moat checks

### Phase 6: Outbound Hunting System (Week 6-8)
- Weekly batch signal pulling
- Target list building with filters
- Cohort management
- PLOS filtering before sequencing
- Principal notification of cohort

### Phase 7: Dashboard & UI (Week 8-10)
- Web dashboard (FastAPI + htmx for speed, or React)
- Deal queues (Principal, Triage, Archive)
- Enrichment status monitoring
- Outreach performance metrics
- Monthly recalibration report view

### Phase 8: Deployment & Operations (Week 10-12)
- Docker containerization
- Docker Compose for full stack
- Health checks and monitoring
- Documentation
- Operational checklists

## File Structure
```
/luma-dealflow/
  /app
    /api                 # FastAPI routes
    /capture             # Telegram bot, webhook handlers
    /enrichment          # External API clients
    /scoring             # PLOS scoring engine
    /outreach            # Smartlead, sequences
    /outbound            # Weekly batch builder
    /dashboard           # Web UI
    /core                # Config, logging, Airtable client
    /prompts             # Claude prompt templates
    /models              # Pydantic schemas
    /workflows           # Workflow definitions
    main.py              # FastAPI app entry point
  /docker
  /docs
  docker-compose.yml
  Dockerfile
  requirements.txt
  .env.example
```

## Skill Loading
- Phase 1-6: `vibecoding-general-swarm` (Python backend build)
- Phase 7: `vibecoding-webapp-swarm` (dashboard UI)
- Final artifact: deployment package

## Key Constraints
- No shortcuts, no AI slop
- Every integration must be real and tested
- All prompts from spec implemented verbatim
- All scoring rubrics implemented exactly
- Parallel enrichment mandatory
- Hard exclusion rules mandatory
- Routing thresholds exact
