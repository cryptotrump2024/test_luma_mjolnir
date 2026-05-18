"""
Luma DealFlow — Pydantic Models
All data schemas used across the system.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


# ============================================================
# Enums
# ============================================================

class LeadType(str, Enum):
    PROJECT = "project"
    COUNTERPARTY = "counterparty"
    FUND = "fund"


class DealType(str, Enum):
    TOKEN_SALE = "token_sale"
    FUNDRAISE = "fundraise"
    PARTNERSHIP = "partnership"
    AIRDROP = "airdrop"
    GRANT = "grant"


class DealStatus(str, Enum):
    NEW = "new"
    ENRICHING = "enriching"
    SCORED = "scored"
    ROUTING = "routing"
    ARCHIVED = "archived"
    EXCLUDED = "excluded"


class UrgencySignal(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RoundStage(str, Enum):
    PRE_SEED = "pre-seed"
    SEED = "seed"
    SERIES_A = "series_a"
    STRATEGIC = "strategic"
    PUBLIC = "public"


class PillarTag(str, Enum):
    OTC = "otc"
    LENDING = "lending"
    MM = "mm"
    LIQUIDATION = "liquidation"
    PRIMARY = "primary"
    SECONDARIES = "secondaries"


class EnrichmentStatus(str, Enum):
    PENDING = "pending"
    PARTIAL = "partial"
    COMPLETE = "complete"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class OutreachStatus(str, Enum):
    NOT_SENT = "not_sent"
    SEQUENCED = "sequenced"
    REPLIED = "replied"
    OPTED_OUT = "opted_out"
    NONE = "none"
    DRAFTED = "drafted"
    SENT = "sent"
    BOUNCED = "bounced"


class OutreachVariant(str, Enum):
    PROJECT = "project"
    COUNTERPARTY = "counterparty"
    FUND = "fund"


class ExclusionReason(str, Enum):
    PSEUDONYMOUS_NO_TRACK_RECORD = "pseudonymous_no_track_record"
    RAISE_TOO_SMALL = "raise_too_small"
    NO_PILLAR_FIT = "no_pillar_fit"
    SANCTIONED_JURISDICTION = "sanctioned_jurisdiction"
    RUG_HISTORY = "rug_history"
    RECENTLY_CLOSED_LOST = "recently_closed_lost"
    TOKEN_SECURITY_FAIL = "token_security_fail"
    WALLET_PROVENANCE_FAIL = "wallet_provenance_fail"
    UNVERIFIABLE_FUND = "unverifiable_fund"
    BAD_FAITH = "bad_faith"


class ContactRole(str, Enum):
    FOUNDER = "founder"
    CEO = "ceo"
    BD = "bd"
    PARTNERSHIPS = "partnerships"
    TREASURY = "treasury"
    TOKEN = "token"
    OTHER = "other"


class SourceChannel(str, Enum):
    TELEGRAM_GROUP = "telegram_group"
    TELEGRAM_DM = "telegram_dm"
    EMAIL = "email"
    TWITTER = "twitter"
    LINKEDIN = "linkedin"
    WEB_FORM = "web_form"
    MANUAL_PASTE = "manual_paste"
    OUTBOUND = "outbound"


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    OPT_OUT = "opt-out"


# ============================================================
# Classification Output
# ============================================================

class ClassificationResult(BaseModel):
    lead_type: Optional[str] = "project"  # project | counterparty | fund
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    signal_keywords: List[str] = Field(default_factory=list)
    reasoning: str = ""


# ============================================================
# Extraction Output
# ============================================================

class ExtractedFields(BaseModel):
    project_name: Optional[str] = None
    ticker_symbol: Optional[str] = None
    website_url: Optional[str] = None
    twitter_handle: Optional[str] = None
    telegram_handle: Optional[str] = None
    raise_size_usd: Optional[int] = None
    valuation_usd: Optional[int] = None
    round_stage: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_email: Optional[str] = None
    contact_telegram: Optional[str] = None
    urgency_signal: Optional[str] = None
    pillar_tags: List[str] = Field(default_factory=list)
    position_size_usd: Optional[int] = None
    token_to_move: Optional[str] = None
    fund_aum_usd: Optional[int] = None
    mandate_summary: Optional[str] = None
    raw_summary: str = ""


# ============================================================
# Decision Maker
# ============================================================

class DecisionMaker(BaseModel):
    full_name: str
    role: str = "other"
    priority_rank: int = Field(default=1, ge=1)
    reachability_score: float = Field(default=0.0, ge=0.0, le=10.0)
    reachability_rationale: str = ""
    best_channel: str = "email"  # telegram | twitter_dm | email | linkedin
    linkedin_url: Optional[str] = None
    twitter_handle: Optional[str] = None
    telegram_handle: Optional[str] = None
    email: Optional[str] = None
    email_source: Optional[str] = None  # apollo | hunter | manual


class DecisionMakerResult(BaseModel):
    decision_makers: List[DecisionMaker] = Field(default_factory=list)


# ============================================================
# PLOS Scoring
# ============================================================

class ScoreBreakdownProject(BaseModel):
    team_credibility: float = Field(default=0.0, ge=0.0, le=2.0)
    traction: float = Field(default=0.0, ge=0.0, le=2.0)
    partner_fit: float = Field(default=0.0, ge=0.0, le=2.5)
    token_cap_health: float = Field(default=0.0, ge=0.0, le=1.5)
    urgency: float = Field(default=0.0, ge=0.0, le=2.0)


class ScoreBreakdownCounterparty(BaseModel):
    position_size: float = Field(default=0.0, ge=0.0, le=2.0)
    token_quality: float = Field(default=0.0, ge=0.0, le=2.0)
    buyer_fit: float = Field(default=0.0, ge=0.0, le=2.5)
    liquidity_impact: float = Field(default=0.0, ge=0.0, le=1.5)
    execution: float = Field(default=0.0, ge=0.0, le=2.0)


class ScoreBreakdownFund(BaseModel):
    aum_size: float = Field(default=0.0, ge=0.0, le=2.0)
    mandate_clarity: float = Field(default=0.0, ge=0.0, le=2.0)
    recency: float = Field(default=0.0, ge=0.0, le=2.0)
    pillar_match: float = Field(default=0.0, ge=0.0, le=2.5)
    relationship: float = Field(default=0.0, ge=0.0, le=1.5)


class PLOSScoreResult(BaseModel):
    exclusion_flag: bool = False
    exclusion_reason: Optional[str] = None
    plos_score: float = Field(default=0.0, ge=0.0, le=10.0)
    score_breakdown: Dict[str, float] = Field(default_factory=dict)
    partner_fit_list: List[str] = Field(default_factory=list)
    plos_rationale: str = ""


# ============================================================
# Enrichment Data
# ============================================================

class RootDataEnrichment(BaseModel):
    project_id: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    sub_category: Optional[str] = None
    team: List[Dict[str, Any]] = Field(default_factory=list)
    investors: List[str] = Field(default_factory=list)
    fundraising_rounds: List[Dict[str, Any]] = Field(default_factory=list)
    token_data: Dict[str, Any] = Field(default_factory=dict)
    social_links: Dict[str, str] = Field(default_factory=dict)
    total_raised_usd: Optional[int] = None


class DefiLlamaEnrichment(BaseModel):
    tvl_usd: Optional[float] = None
    tvl_change_30d: Optional[float] = None
    treasury_usd: Optional[float] = None
    fees_30d: Optional[float] = None
    revenue_30d: Optional[float] = None
    unlock_schedule: List[Dict[str, Any]] = Field(default_factory=list)
    next_unlock_date: Optional[str] = None
    next_unlock_size: Optional[float] = None


class CoinGeckoEnrichment(BaseModel):
    market_cap_usd: Optional[float] = None
    fdv_usd: Optional[float] = None
    current_price: Optional[float] = None
    volume_24h: Optional[float] = None
    price_change_30d: Optional[float] = None
    circulating_supply: Optional[float] = None
    total_supply: Optional[float] = None
    max_supply: Optional[float] = None
    ath: Optional[float] = None
    exchange_count: Optional[int] = None
    coin_id: Optional[str] = None


class TwitterEnrichment(BaseModel):
    follower_count: Optional[int] = None
    recent_tweet_count: Optional[int] = None
    last_active: Optional[str] = None
    mentions_count: Optional[int] = None
    narrative_keywords: List[str] = Field(default_factory=list)


class ApolloEnrichment(BaseModel):
    contacts: List[Dict[str, Any]] = Field(default_factory=list)
    organization: Optional[Dict[str, Any]] = None


class HunterEnrichment(BaseModel):
    email_pattern: Optional[str] = None
    candidate_emails: List[str] = Field(default_factory=list)
    deliverability_score: Optional[float] = None


class EnrichmentRecord(BaseModel):
    rootdata: Optional[RootDataEnrichment] = None
    defillama: Optional[DefiLlamaEnrichment] = None
    coingecko: Optional[CoinGeckoEnrichment] = None
    twitter: Optional[TwitterEnrichment] = None
    apollo: Optional[ApolloEnrichment] = None
    hunter: Optional[HunterEnrichment] = None
    sources_hit: List[str] = Field(default_factory=list)
    enrichment_status: str = "pending"
    enrichment_errors: List[str] = Field(default_factory=list)


# ============================================================
# Outreach
# ============================================================

class OutreachSequence(BaseModel):
    variant: str = "project"
    subject_1: str = ""
    body_1: str = ""
    subject_2: str = ""
    body_2: str = ""
    subject_3: str = ""
    body_3: str = ""
    telegram_opener: str = ""


class ReplyClassification(BaseModel):
    sentiment: str = "neutral"  # positive | neutral | negative | opt-out
    reasoning: str = ""
    suggested_action: str = ""  # principal_notify | follow_up | suppress | mark_opted_out


# ============================================================
# Opportunity (Main Record)
# ============================================================

class Opportunity(BaseModel):
    airtable_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    source_channel: str = "manual_paste"
    raw_text: str = ""
    captured_at: datetime = Field(default_factory=datetime.utcnow)

    # Classification
    lead_type: Optional[str] = None
    classification_confidence: float = 0.0

    # Extraction
    project_name: Optional[str] = None
    ticker_symbol: Optional[str] = None
    website_url: Optional[str] = None
    twitter_handle: Optional[str] = None
    telegram_handle: Optional[str] = None
    raise_size_usd: Optional[int] = None
    valuation_usd: Optional[int] = None
    round_stage: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_email: Optional[str] = None
    contact_telegram: Optional[str] = None
    urgency_signal: Optional[str] = None
    pillar_tags: List[str] = Field(default_factory=list)
    position_size_usd: Optional[int] = None
    token_to_move: Optional[str] = None
    fund_aum_usd: Optional[int] = None
    mandate_summary: Optional[str] = None
    raw_summary: Optional[str] = None

    # Enrichment
    enrichment_status: str = "pending"
    enrichment_sources: List[str] = Field(default_factory=list)
    market_cap_usd: Optional[float] = None
    fdv_usd: Optional[float] = None
    tvl_usd: Optional[float] = None
    tvl_change_30d: Optional[float] = None
    raise_total_usd: Optional[float] = None
    last_round_size_usd: Optional[float] = None
    last_round_date: Optional[str] = None
    unlock_next_date: Optional[str] = None

    # Decision makers
    decision_makers: List[Dict[str, Any]] = Field(default_factory=list)

    # Scoring
    plos_score: Optional[float] = None
    plos_rationale: Optional[str] = None
    score_breakdown: Dict[str, float] = Field(default_factory=dict)
    exclusion_flag: bool = False
    exclusion_reason: Optional[str] = None
    partner_fit: List[str] = Field(default_factory=list)

    # Outreach
    outreach_status: str = "not_sent"
    outreach_variant: Optional[str] = None
    draft_opener: Optional[str] = None
    sequence_subject_1: Optional[str] = None
    sequence_body_1: Optional[str] = None
    sequence_subject_2: Optional[str] = None
    sequence_body_2: Optional[str] = None
    sequence_subject_3: Optional[str] = None
    sequence_body_3: Optional[str] = None
    telegram_opener: Optional[str] = None

    # Assignment & Workflow
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    assigned_to: Optional[str] = None
    status: Optional[str] = None  # new | screening | due_diligence | term_sheet | closed_won | closed_lost | paused
    priority: Optional[str] = None  # high | medium | low
    tags: List[str] = Field(default_factory=list)

    # Routing
    route: Optional[str] = None  # principal | triage | archive

    class Config:
        from_attributes = True

    def to_airtable_fields(self) -> Dict[str, Any]:
        """Flatten to Airtable field dict."""
        fields: Dict[str, Any] = {}
        if self.lead_type:
            fields["lead_type"] = self.lead_type
        if self.plos_score is not None:
            fields["plos_score"] = self.plos_score
        if self.plos_rationale:
            fields["plos_rationale"] = self.plos_rationale
        if self.exclusion_flag:
            fields["exclusion_flag"] = True
        if self.exclusion_reason:
            fields["exclusion_reason"] = self.exclusion_reason
        if self.enrichment_status:
            fields["enrichment_status"] = self.enrichment_status
        if self.enrichment_sources:
            fields["enrichment_sources"] = self.enrichment_sources
        if self.market_cap_usd:
            fields["market_cap_usd"] = self.market_cap_usd
        if self.fdv_usd:
            fields["fdv_usd"] = self.fdv_usd
        if self.tvl_usd:
            fields["tvl_usd"] = self.tvl_usd
        if self.tvl_change_30d:
            fields["tvl_change_30d"] = self.tvl_change_30d
        if self.raise_total_usd:
            fields["raise_total_usd"] = self.raise_total_usd
        if self.last_round_size_usd:
            fields["last_round_size_usd"] = self.last_round_size_usd
        if self.last_round_date:
            fields["last_round_date"] = self.last_round_date
        if self.unlock_next_date:
            fields["unlock_next_date"] = self.unlock_next_date
        if self.project_name:
            fields["project_name"] = self.project_name
        if self.ticker_symbol:
            fields["ticker_symbol"] = self.ticker_symbol
        if self.website_url:
            fields["website_url"] = self.website_url
        if self.twitter_handle:
            fields["twitter_handle"] = self.twitter_handle
        if self.telegram_handle:
            fields["telegram_handle"] = self.telegram_handle
        if self.contact_email:
            fields["contact_email"] = self.contact_email
        if self.contact_telegram:
            fields["contact_telegram"] = self.contact_telegram
        if self.raise_size_usd:
            fields["raise_size_usd"] = self.raise_size_usd
        if self.valuation_usd:
            fields["valuation_usd"] = self.valuation_usd
        if self.round_stage:
            fields["round_stage"] = self.round_stage
        if self.contact_name:
            fields["contact_name"] = self.contact_name
        if self.urgency_signal:
            fields["urgency_signal"] = self.urgency_signal
        if self.pillar_tags:
            fields["pillar_tags"] = self.pillar_tags
        if self.raw_summary:
            fields["raw_summary"] = self.raw_summary
        if self.outreach_status:
            fields["outreach_status"] = self.outreach_status
        if self.outreach_variant:
            fields["outreach_variant"] = self.outreach_variant
        if self.draft_opener:
            fields["draft_opener"] = self.draft_opener
        if self.route:
            fields["route"] = self.route
        if self.source_channel:
            fields["source_channel"] = self.source_channel
        if self.raw_text:
            fields["raw_text"] = self.raw_text
        if self.classification_confidence:
            fields["classification_confidence"] = self.classification_confidence
        if self.created_by:
            fields["created_by"] = self.created_by
        if self.updated_by:
            fields["updated_by"] = self.updated_by
        if self.assigned_to:
            fields["assigned_to"] = self.assigned_to
        if self.status:
            fields["status"] = self.status
        if self.priority:
            fields["priority"] = self.priority
        if self.tags:
            fields["tags"] = self.tags
        if self.contact_role:
            fields["contact_role"] = self.contact_role
        if self.position_size_usd:
            fields["position_size_usd"] = self.position_size_usd
        if self.token_to_move:
            fields["token_to_move"] = self.token_to_move
        if self.fund_aum_usd:
            fields["fund_aum_usd"] = self.fund_aum_usd
        if self.decision_makers:
            fields["decision_makers"] = self.decision_makers
        if self.partner_fit:
            fields["partner_fit"] = self.partner_fit
        if self.sequence_subject_1:
            fields["sequence_subject_1"] = self.sequence_subject_1
        if self.sequence_body_1:
            fields["sequence_body_1"] = self.sequence_body_1
        if self.sequence_subject_2:
            fields["sequence_subject_2"] = self.sequence_subject_2
        if self.sequence_body_2:
            fields["sequence_body_2"] = self.sequence_body_2
        if self.sequence_subject_3:
            fields["sequence_subject_3"] = self.sequence_subject_3
        if self.sequence_body_3:
            fields["sequence_body_3"] = self.sequence_body_3
        if self.telegram_opener:
            fields["telegram_opener"] = self.telegram_opener
        if self.captured_at:
            fields["captured_at"] = self.captured_at.isoformat() if isinstance(self.captured_at, datetime) else str(self.captured_at)
        return fields


# ============================================================
# API Request/Response Models (for dashboard compatibility)
# ============================================================

class TimestampMixin(BaseModel):
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class DealBase(BaseModel):
    project_name: str = ""
    ticker: Optional[str] = None
    deal_type: str = "fundraise"
    source: str = ""
    raw_text: Optional[str] = None
    url: Optional[str] = None
    submitter_email: Optional[str] = None


class DealCreate(DealBase):
    pass


class DealUpdate(BaseModel):
    project_name: Optional[str] = None
    ticker: Optional[str] = None
    deal_type: Optional[str] = None
    status: Optional[str] = None
    enrichment_status: Optional[str] = None
    outreach_status: Optional[str] = None
    plos_score: Optional[float] = None
    route: Optional[str] = None
    raw_text: Optional[str] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    enrichment_data: Optional[Dict[str, Any]] = None
    score_breakdown: Optional[Dict[str, float]] = None
    contacts: Optional[List[Dict[str, str]]] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = None
    tags: Optional[List[str]] = None


class Deal(DealBase, TimestampMixin):
    id: str = ""
    status: str = "new"
    enrichment_status: str = "pending"
    outreach_status: str = "none"
    plos_score: Optional[float] = None
    route: Optional[str] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    enrichment_data: Optional[Dict[str, Any]] = None
    score_breakdown: Optional[Dict[str, float]] = None
    contacts: Optional[List[Dict[str, str]]] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = None
    tags: Optional[List[str]] = None

    class Config:
        from_attributes = True


class ScoreBreakdown(BaseModel):
    team_quality: float = Field(default=0.0, ge=0, le=10)
    market_opportunity: float = Field(default=0.0, ge=0, le=10)
    tokenomics: float = Field(default=0.0, ge=0, le=10)
    community: float = Field(default=0.0, ge=0, le=10)
    technical: float = Field(default=0.0, ge=0, le=10)
    timing: float = Field(default=0.0, ge=0, le=10)


class ScoreRequest(BaseModel):
    deal_id: str = ""
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    enrichment_data: Dict[str, Any] = Field(default_factory=dict)


class ScoreResponse(BaseModel):
    deal_id: str = ""
    plos_score: float = 0.0
    breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    reasoning: str = ""
    route: str = ""


class EnrichmentRequest(BaseModel):
    deal_id: str = ""
    project_name: str = ""
    ticker: Optional[str] = None


class EnrichmentResponse(BaseModel):
    deal_id: str = ""
    results: List[Any] = Field(default_factory=list)
    total_sources: int = 0
    hits: int = 0
    runtime_ms: int = 0


class OutreachDraftRequest(BaseModel):
    deal_id: str = ""
    contact_email: str = ""
    contact_name: Optional[str] = None
    variant: str = "project"


class OutreachDraftResponse(BaseModel):
    deal_id: str = ""
    subject: str = ""
    body: str = ""
    variant: str = ""


class OutreachSendRequest(BaseModel):
    deal_id: str = ""
    contact_email: str = ""
    subject: str = ""
    body: str = ""


class OutreachSendResponse(BaseModel):
    deal_id: str = ""
    message_id: str = ""
    status: str = ""


class WebhookPayload(BaseModel):
    event: str = ""
    data: Dict[str, Any] = Field(default_factory=dict)
    timestamp: Optional[datetime] = None
    signature: Optional[str] = None


class WebhookResponse(BaseModel):
    received: bool = False
    event: str = ""
    message: str = ""
    processed_id: Optional[str] = None
