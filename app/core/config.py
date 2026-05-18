"""
Luma DealFlow — Configuration Management
All settings loaded from environment variables with sensible defaults.
"""

from functools import lru_cache
from typing import Any, List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = Field(default="LumaDealFlow", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=False, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    secret_key: str = Field(default="change-me", alias="SECRET_KEY")

    # Auth
    auth_enabled: bool = Field(default=False, alias="AUTH_ENABLED")
    session_secret_key: str = Field(default="", alias="SESSION_SECRET_KEY")

    # Server
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    webhook_base_url: str = Field(default="http://localhost:8000", alias="WEBHOOK_BASE_URL")

    # Airtable
    airtable_api_key: str = Field(default="", alias="AIRTABLE_API_KEY")
    airtable_base_id: str = Field(default="", alias="AIRTABLE_BASE_ID")
    airtable_opportunities_table: str = Field(default="Opportunities", alias="AIRTABLE_OPPORTUNITIES_TABLE")
    airtable_contacts_table: str = Field(default="Contacts", alias="AIRTABLE_CONTACTS_TABLE")

    # Anthropic / Claude
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model_extractor: str = Field(default="claude-sonnet-4-20250514", alias="ANTHROPIC_MODEL_EXTRACTOR")
    anthropic_model_scorer: str = Field(default="claude-opus-4-20250514", alias="ANTHROPIC_MODEL_SCORER")
    anthropic_model_drafter: str = Field(default="claude-sonnet-4-20250514", alias="ANTHROPIC_MODEL_DRAFTER")

    # Telegram
    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_api_id: int = Field(default=0, alias="TELEGRAM_API_ID")
    telegram_api_hash: str = Field(default="", alias="TELEGRAM_API_HASH")
    telegram_phone: str = Field(default="", alias="TELEGRAM_PHONE")
    telegram_session_name: str = Field(default="luma_session", alias="TELEGRAM_SESSION_NAME")
    telegram_keywords: str = Field(
        default="raise,funding,round,OTC,token sale,valuation,seeking capital,private sale,strategic,allocation",
        alias="TELEGRAM_KEYWORDS",
    )
    telegram_principal_chat_id: str = Field(default="", alias="TELEGRAM_PRINCIPAL_CHAT_ID")

    # RootData
    rootdata_api_key: str = Field(default="", alias="ROOTDATA_API_KEY")

    # DefiLlama
    defillama_api_key: str = Field(default="", alias="DEFILLAMA_API_KEY")

    # CoinGecko
    coingecko_api_key: str = Field(default="", alias="COINGECKO_API_KEY")

    # Twitter
    twitter_api_key: str = Field(default="", alias="TWITTER_API_KEY")

    # Apollo
    apollo_api_key: str = Field(default="", alias="APOLLO_API_KEY")

    # Hunter.io
    hunter_api_key: str = Field(default="", alias="HUNTER_API_KEY")

    # Smartlead
    smartlead_api_key: str = Field(default="", alias="SMARTLEAD_API_KEY")
    smartlead_base_url: str = Field(default="https://server.smartlead.ai/api/v1", alias="SMARTLEAD_BASE_URL")

    # AgentMail.to (alternative to Smartlead for email)
    agentmail_api_key: str = Field(default="", alias="AGENTMAIL_API_KEY")
    agentmail_enabled: bool = Field(default=True, alias="AGENTMAIL_ENABLED")

    # Outbound
    outbound_domain: str = Field(default="lumadesk.com", alias="OUTBOUND_DOMAIN")
    outbound_from_name: str = Field(default="Luma Capital", alias="OUTBOUND_FROM_NAME")
    outbound_calendar_link: str = Field(default="", alias="OUTBOUND_CALENDAR_LINK")
    principal_name: str = Field(default="Luis", alias="PRINCIPAL_NAME")

    # Scoring thresholds
    plos_threshold_principal: float = Field(default=7.0, alias="PLOS_THRESHOLD_PRINCIPAL")
    plos_threshold_triage: float = Field(default=4.0, alias="PLOS_THRESHOLD_TRIAGE")
    min_raise_size_primary: int = Field(default=500_000, alias="MIN_RAISE_SIZE_PRIMARY")
    min_raise_size_otc: int = Field(default=2_000_000, alias="MIN_RAISE_SIZE_OTC")
    min_raise_size_lending: int = Field(default=1_000_000, alias="MIN_RAISE_SIZE_LENDING")

    # Features
    web_form_enabled: bool = Field(default=True, alias="WEB_FORM_ENABLED")
    email_capture_enabled: bool = Field(default=False, alias="EMAIL_CAPTURE_ENABLED")
    outbound_enabled: bool = Field(default=False, alias="OUTBOUND_ENABLED")

    # Enrichment
    enrichment_parallel: bool = Field(default=True, alias="ENRICHMENT_PARALLEL")
    enrichment_timeout_seconds: int = Field(default=30, alias="ENRICHMENT_TIMEOUT_SECONDS")

    # Partners
    partners_t1: str = Field(default="[]", alias="PARTNERS_T1")
    partners_t2: str = Field(default="[]", alias="PARTNERS_T2")
    partners_t3: str = Field(default="[]", alias="PARTNERS_T3")

    # Service pillars
    pillars: str = Field(
        default="OTC Block Trades,Token-Backed Lending,Market Making Introductions,Structured Liquidation,Primary Capital Formation,Secondaries Placement",
        alias="PILLARS",
    )

    @field_validator("telegram_keywords")
    @classmethod
    def parse_keywords(cls, v: str) -> List[str]:
        return [k.strip().lower() for k in v.split(",") if k.strip()]

    @field_validator("pillars")
    @classmethod
    def parse_pillars(cls, v: str) -> List[str]:
        return [p.strip() for p in v.split(",") if p.strip()]

    @property
    def is_telegram_configured(self) -> bool:
        return all([
            self.telegram_api_id,
            self.telegram_api_hash,
            self.telegram_phone,
        ])

    @property
    def is_airtable_configured(self) -> bool:
        key = (self.airtable_api_key or "").strip()
        base = (self.airtable_base_id or "").strip()
        # Reject placeholders like patYOUR_TOKEN_HERE, appYOUR_BASE_ID, xxx...
        if not key or not base:
            return False
        if "YOUR" in key or "YOUR" in base:
            return False
        if "xxxx" in key.lower() or "xxxx" in base.lower():
            return False
        if key.startswith("pat") and len(key) < 20:
            return False
        return True

    @property
    def is_auth_configured(self) -> bool:
        key = (self.session_secret_key or "").strip()
        return self.auth_enabled and bool(key) and key not in ("change-me", "", "your-secret-key")

    @property
    def is_claude_configured(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def is_smartlead_configured(self) -> bool:
        return bool(self.smartlead_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
