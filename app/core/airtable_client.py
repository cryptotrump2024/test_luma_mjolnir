"""
Luma DealFlow — Airtable Client
All database operations go through this layer.
"""

import logging
from typing import Any, Dict, List, Optional

import requests
from pyairtable import Api
from pyairtable.formulas import match
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class AirtableClient:
    """Client for Airtable operations with retry logic."""

    def __init__(self):
        self.settings = get_settings()
        if self.settings.is_airtable_configured:
            self.api = Api(self.settings.airtable_api_key)
            self.base = self.api.base(self.settings.airtable_base_id)
            self.opportunities_table = self.base.table(self.settings.airtable_opportunities_table)
            self.contacts_table = self.base.table(self.settings.airtable_contacts_table)
        else:
            logger.warning("Airtable not configured — operations will use fallback")
            self.api = None
            self.base = None
            self.opportunities_table = None
            self.contacts_table = None
        # In-memory fallback when Airtable is not configured
        self._fallback_opportunities: List[Dict[str, Any]] = []
        self._fallback_contacts: List[Dict[str, Any]] = []
        if not self.is_configured:
            self._seed_fallback_data()

    def _seed_fallback_data(self) -> None:
        """Populate fallback store with realistic seed deals."""
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        seeds = [
            {
                "id": "rec_seed_001",
                "fields": {
                    "project_name": "Aether Finance",
                    "ticker_symbol": "AETHER",
                    "lead_type": "project",
                    "source_channel": "twitter",
                    "raise_size_usd": 2000000,
                    "valuation_usd": 15000000,
                    "round_stage": "seed",
                    "contact_name": "Sarah Chen",
                    "contact_email": "sarah@aether.fi",
                    "contact_role": "ceo",
                    "pillar_tags": ["primary", "secondaries"],
                    "raw_text": "Aether Finance is launching a new DeFi protocol focused on cross-chain liquidity aggregation. They are raising $2M seed round at $15M FDV. Team includes former Uniswap and Aave engineers. Mainnet launch scheduled for Q3 2025.",
                    "raw_summary": "DeFi protocol, cross-chain liquidity, $2M seed, $15M FDV, ex-Uniswap/Aave team",
                    "plos_score": 8.4,
                    "plos_rationale": "Strong team pedigree, clear pillar fit for primary placement, reasonable valuation",
                    "exclusion_flag": False,
                    "enrichment_status": "complete",
                    "enrichment_sources": ["rootdata", "coingecko", "twitter", "apollo"],
                    "outreach_status": "sequenced",
                    "outreach_variant": "project",
                    "route": "principal",
                    "classification_confidence": 0.92,
                    "created_at": (now - timedelta(days=5)).isoformat(),
                    "updated_at": (now - timedelta(days=1)).isoformat(),
                },
                "createdTime": (now - timedelta(days=5)).isoformat(),
            },
            {
                "id": "rec_seed_002",
                "fields": {
                    "project_name": "Nebula Protocol",
                    "ticker_symbol": "NEBULA",
                    "lead_type": "project",
                    "source_channel": "telegram_group",
                    "raise_size_usd": 5000000,
                    "valuation_usd": 40000000,
                    "round_stage": "series_a",
                    "contact_name": "Marcus Webb",
                    "contact_email": "marcus@nebula.io",
                    "pillar_tags": ["mm", "otc"],
                    "raw_text": "Nebula Protocol is a modular L2 with native intent-based bridging. Raising $5M Series A at $40M FDV. Looking for market making and OTC block trade partners.",
                    "raw_summary": "Modular L2, intent-based bridging, $5M Series A, needs MM + OTC",
                    "plos_score": 7.1,
                    "plos_rationale": "Good traction, strong MM fit, slightly high valuation for stage",
                    "exclusion_flag": False,
                    "enrichment_status": "complete",
                    "enrichment_sources": ["rootdata", "defillama", "twitter"],
                    "outreach_status": "not_sent",
                    "route": "principal",
                    "classification_confidence": 0.88,
                    "created_at": (now - timedelta(days=8)).isoformat(),
                    "updated_at": (now - timedelta(days=2)).isoformat(),
                },
                "createdTime": (now - timedelta(days=8)).isoformat(),
            },
            {
                "id": "rec_seed_003",
                "fields": {
                    "project_name": "QuantumVault",
                    "ticker_symbol": "QVT",
                    "lead_type": "counterparty",
                    "source_channel": "email",
                    "position_size_usd": 800000,
                    "token_to_move": "QVT",
                    "contact_name": "Elena Rossi",
                    "contact_email": "elena@quantumvault.xyz",
                    "pillar_tags": ["otc", "liquidation"],
                    "raw_text": "QuantumVault treasury needs to liquidate 800k QVT tokens over 30 days. Looking for structured liquidation partner. Prefer OTC with vesting schedule.",
                    "raw_summary": "Treasury liquidation, 800k QVT, 30-day window, OTC preferred",
                    "plos_score": 6.3,
                    "plos_rationale": "Clear OTC fit, moderate position size, good counterparty profile",
                    "exclusion_flag": False,
                    "enrichment_status": "partial",
                    "enrichment_sources": ["coingecko", "hunter"],
                    "outreach_status": "not_sent",
                    "route": "triage",
                    "classification_confidence": 0.85,
                    "created_at": (now - timedelta(days=3)).isoformat(),
                    "updated_at": (now - timedelta(days=3)).isoformat(),
                },
                "createdTime": (now - timedelta(days=3)).isoformat(),
            },
            {
                "id": "rec_seed_004",
                "fields": {
                    "project_name": "Stellar Bridge",
                    "ticker_symbol": "STB",
                    "lead_type": "project",
                    "source_channel": "manual_paste",
                    "raise_size_usd": 750000,
                    "valuation_usd": 8000000,
                    "round_stage": "pre-seed",
                    "contact_name": "David Kim",
                    "pillar_tags": ["lending"],
                    "raw_text": "Stellar Bridge building cross-chain lending protocol. Pre-seed raise $750k at $8M FDV. Anonymous team, no prior track record.",
                    "raw_summary": "Cross-chain lending, pre-seed, anonymous team",
                    "plos_score": 2.1,
                    "plos_rationale": "Anonymous team with no track record, small raise, niche lending only",
                    "exclusion_flag": True,
                    "exclusion_reason": "pseudonymous_no_track_record",
                    "enrichment_status": "failed",
                    "outreach_status": "not_sent",
                    "route": "archive",
                    "classification_confidence": 0.65,
                    "created_at": (now - timedelta(days=12)).isoformat(),
                    "updated_at": (now - timedelta(days=12)).isoformat(),
                },
                "createdTime": (now - timedelta(days=12)).isoformat(),
            },
            {
                "id": "rec_seed_005",
                "fields": {
                    "project_name": "Chronos Network",
                    "ticker_symbol": "CRON",
                    "lead_type": "fund",
                    "source_channel": "linkedin",
                    "fund_aum_usd": 45000000,
                    "mandate_summary": "Multi-strategy crypto fund focused on DeFi yield and liquid tokens. $45M AUM. Looking for secondary placement opportunities and OTC block trades.",
                    "contact_name": "James O'Connor",
                    "contact_email": "james@chronos.capital",
                    "pillar_tags": ["secondaries", "otc"],
                    "raw_text": "Chronos Capital is a $45M AUM crypto fund. We specialize in DeFi yield strategies and liquid token portfolios. Actively seeking secondary placement and OTC block trade opportunities $500k–$2M ticket.",
                    "raw_summary": "$45M AUM fund, DeFi yield focus, seeking secondaries + OTC",
                    "plos_score": 5.8,
                    "plos_rationale": "Good AUM size, clear mandate match for secondaries and OTC, moderate relationship potential",
                    "exclusion_flag": False,
                    "enrichment_status": "complete",
                    "enrichment_sources": ["apollo", "twitter"],
                    "outreach_status": "replied",
                    "route": "triage",
                    "classification_confidence": 0.90,
                    "created_at": (now - timedelta(days=6)).isoformat(),
                    "updated_at": (now - timedelta(days=4)).isoformat(),
                },
                "createdTime": (now - timedelta(days=6)).isoformat(),
            },
            {
                "id": "rec_seed_006",
                "fields": {
                    "project_name": "Helix DAO",
                    "ticker_symbol": "HELIX",
                    "lead_type": "project",
                    "source_channel": "web_form",
                    "raise_size_usd": 12000000,
                    "valuation_usd": 80000000,
                    "round_stage": "strategic",
                    "contact_name": "Priya Patel",
                    "contact_email": "priya@helixdao.org",
                    "pillar_tags": ["primary", "mm", "otc"],
                    "raw_text": "Helix DAO is a decentralized autonomous organization building on-chain derivatives infrastructure. Raising $12M strategic round at $80M FDV. Strong existing investors include Polychain and a16z crypto.",
                    "raw_summary": "On-chain derivatives, $12M strategic, $80M FDV, Polychain + a16z backed",
                    "plos_score": 9.1,
                    "plos_rationale": "Tier-1 investors, large raise, strong pillar fit across primary/MM/OTC, proven team",
                    "exclusion_flag": False,
                    "enrichment_status": "complete",
                    "enrichment_sources": ["rootdata", "defillama", "coingecko", "twitter", "apollo"],
                    "outreach_status": "replied",
                    "route": "principal",
                    "classification_confidence": 0.95,
                    "created_at": (now - timedelta(days=2)).isoformat(),
                    "updated_at": now.isoformat(),
                },
                "createdTime": (now - timedelta(days=2)).isoformat(),
            },
            {
                "id": "rec_seed_007",
                "fields": {
                    "project_name": "PulseChain Labs",
                    "ticker_symbol": "PULSE",
                    "lead_type": "project",
                    "source_channel": "twitter",
                    "raise_size_usd": 3000000,
                    "valuation_usd": 25000000,
                    "round_stage": "seed",
                    "contact_name": "Alex Novak",
                    "contact_email": "alex@pulsechain.io",
                    "pillar_tags": ["lending", "liquidation"],
                    "raw_text": "PulseChain Labs building liquidation protection protocol. $3M seed at $25M FDV. Needs token-backed lending partner for protocol treasury.",
                    "raw_summary": "Liquidation protection protocol, $3M seed, needs lending partner",
                    "plos_score": 5.2,
                    "plos_rationale": "Good lending fit, moderate raise size, early stage",
                    "exclusion_flag": False,
                    "enrichment_status": "pending",
                    "outreach_status": "not_sent",
                    "route": "triage",
                    "classification_confidence": 0.78,
                    "created_at": (now - timedelta(days=1)).isoformat(),
                    "updated_at": (now - timedelta(days=1)).isoformat(),
                },
                "createdTime": (now - timedelta(days=1)).isoformat(),
            },
            {
                "id": "rec_seed_008",
                "fields": {
                    "project_name": "OrbitSwap",
                    "ticker_symbol": "ORB",
                    "lead_type": "counterparty",
                    "source_channel": "email",
                    "position_size_usd": 1500000,
                    "token_to_move": "ORB",
                    "contact_name": "Lisa Wong",
                    "contact_email": "lisa@orbitswap.io",
                    "pillar_tags": ["otc"],
                    "raw_text": "OrbitSwap team looking to execute $1.5M OTC block trade for ORB tokens. Immediate need, 48-hour execution window.",
                    "raw_summary": "$1.5M OTC block, 48h execution",
                    "plos_score": 4.1,
                    "plos_rationale": "Good size but only OTC fit, very tight timeline, limited info",
                    "exclusion_flag": False,
                    "enrichment_status": "partial",
                    "outreach_status": "not_sent",
                    "route": "triage",
                    "classification_confidence": 0.82,
                    "created_at": (now - timedelta(hours=8)).isoformat(),
                    "updated_at": (now - timedelta(hours=8)).isoformat(),
                },
                "createdTime": (now - timedelta(hours=8)).isoformat(),
            },
        ]
        self._fallback_opportunities = seeds
        logger.info(f"[FALLBACK] Seeded {len(seeds)} opportunities into in-memory store")

    @property
    def is_configured(self) -> bool:
        return self.settings.is_airtable_configured

    # ----------------------------------------------------------
    # Opportunities
    # ----------------------------------------------------------

    @retry(
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def create_opportunity(self, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create a new opportunity record."""
        if not self.is_configured:
            record = {"id": f"rec_fallback_{len(self._fallback_opportunities)}", "fields": fields}
            self._fallback_opportunities.append(record)
            logger.info(f"[FALLBACK] Created opportunity: {fields.get('project_name', 'unknown')}")
            return record

        try:
            record = self.opportunities_table.create(fields)
            logger.info(f"Created opportunity in Airtable: {record['id']}")
            return record
        except Exception as e:
            logger.error(f"Airtable create error: {e}")
            raise

    @retry(
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def update_opportunity(self, record_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an opportunity record by ID."""
        if not self.is_configured:
            for record in self._fallback_opportunities:
                if record["id"] == record_id:
                    record["fields"].update(fields)
                    return record
            return None

        try:
            record = self.opportunities_table.update(record_id, fields)
            logger.info(f"Updated opportunity {record_id}")
            return record
        except Exception as e:
            logger.error(f"Airtable update error for {record_id}: {e}")
            raise

    @retry(
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def get_opportunity(self, record_id: str) -> Optional[Dict[str, Any]]:
        """Get an opportunity record by ID."""
        if not self.is_configured:
            for record in self._fallback_opportunities:
                if record["id"] == record_id:
                    return record
            return None

        try:
            return self.opportunities_table.get(record_id)
        except Exception as e:
            logger.error(f"Airtable get error for {record_id}: {e}")
            raise

    def list_opportunities(self, view: Optional[str] = None, formula: Optional[str] = None, max_records: int = 100) -> List[Dict[str, Any]]:
        """List opportunities with optional filtering."""
        if not self.is_configured:
            return self._fallback_opportunities[:max_records]

        try:
            kwargs = {"max_records": max_records}
            if view:
                kwargs["view"] = view
            if formula:
                kwargs["formula"] = formula
            return list(self.opportunities_table.all(**kwargs))
        except Exception as e:
            logger.error(f"Airtable list error: {e}")
            return []

    def find_by_field(self, field_name: str, field_value: str) -> List[Dict[str, Any]]:
        """Find opportunities matching a field value."""
        if not self.is_configured:
            return [r for r in self._fallback_opportunities if r["fields"].get(field_name) == field_value]

        formula = match({field_name: field_value})
        return list(self.opportunities_table.all(formula=formula))

    def get_principal_queue(self) -> List[Dict[str, Any]]:
        """Get opportunities with PLOS >= threshold for principal review."""
        threshold = self.settings.plos_threshold_principal
        formula = f"AND({{plos_score}} >= {threshold}, {{exclusion_flag}} = FALSE)"
        return self.list_opportunities(formula=formula)

    def get_triage_queue(self) -> List[Dict[str, Any]]:
        """Get opportunities with PLOS 4-7 for triage review."""
        low = self.settings.plos_threshold_triage
        high = self.settings.plos_threshold_principal
        formula = f"AND({{plos_score}} >= {low}, {{plos_score}} < {high}, {{exclusion_flag}} = FALSE)"
        return self.list_opportunities(formula=formula)

    def get_archive_queue(self) -> List[Dict[str, Any]]:
        """Get archived/low-score opportunities."""
        low = self.settings.plos_threshold_triage
        formula = f"OR({{plos_score}} < {low}, {{exclusion_flag}} = TRUE)"
        return self.list_opportunities(formula=formula)

    # ----------------------------------------------------------
    # Contacts
    # ----------------------------------------------------------

    @retry(
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def create_contact(self, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create a new contact record."""
        if not self.is_configured:
            record = {"id": f"rec_contact_fallback_{len(self._fallback_contacts)}", "fields": fields}
            self._fallback_contacts.append(record)
            return record

        try:
            record = self.contacts_table.create(fields)
            logger.info(f"Created contact in Airtable: {record['id']}")
            return record
        except Exception as e:
            logger.error(f"Airtable contact create error: {e}")
            raise

    @retry(
        retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.Timeout)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def update_contact(self, record_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update a contact record."""
        if not self.is_configured:
            for record in self._fallback_contacts:
                if record["id"] == record_id:
                    record["fields"].update(fields)
                    return record
            return None

        try:
            return self.contacts_table.update(record_id, fields)
        except Exception as e:
            logger.error(f"Airtable contact update error: {e}")
            raise

    def list_contacts(self, linked_opportunity_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List contacts, optionally filtered by linked opportunity."""
        if not self.is_configured:
            if linked_opportunity_id:
                return [c for c in self._fallback_contacts if linked_opportunity_id in str(c["fields"].get("linked_opportunity", ""))]
            return self._fallback_contacts

        try:
            if linked_opportunity_id:
                formula = match({"linked_opportunity": linked_opportunity_id})
                return list(self.contacts_table.all(formula=formula))
            return list(self.contacts_table.all())
        except Exception as e:
            logger.error(f"Airtable contacts list error: {e}")
            return []

    # ----------------------------------------------------------
    # Schema Setup Helper
    # ----------------------------------------------------------

    def setup_schema(self) -> bool:
        """
        Verify or create the required Airtable schema.
        Returns True if schema is valid.
        """
        if not self.is_configured:
            logger.info("Airtable not configured — skipping schema setup")
            return False

        try:
            # Check that tables exist (support both table names and table IDs)
            tables = list(self.base.tables())
            table_names = [t.name for t in tables]
            table_ids = [t.id for t in tables]
            logger.info(f"Found tables: {table_names}")

            opp_table = self.settings.airtable_opportunities_table
            contacts_table = self.settings.airtable_contacts_table

            opp_exists = opp_table in table_names or opp_table in table_ids
            contacts_exists = contacts_table in table_names or contacts_table in table_ids

            if not opp_exists:
                logger.error(f"Opportunities table '{opp_table}' not found")
            if not contacts_exists:
                logger.error(f"Contacts table '{contacts_table}' not found")

            if opp_exists:
                self.check_select_colors()

            return opp_exists and contacts_exists

        except Exception as e:
            logger.error(f"Schema setup error: {e}")
            return False

    def check_select_colors(self) -> Dict[str, Any]:
        """
        Check known select/multi-select fields for grey (uncolored) options.
        Airtable's REST API cannot update option colors on existing fields,
        so we log a warning with instructions to run the Scripting Extension.

        Returns a diagnostic dict with 'grey_fields' and 'ok_fields'.
        """
        if not self.is_configured:
            return {"grey_fields": [], "ok_fields": []}

        results: Dict[str, Any] = {"grey_fields": [], "ok_fields": []}

        try:
            schema = self.opportunities_table.schema()
        except Exception as e:
            logger.error(f"Could not load table schema: {e}")
            return results

        for field in schema.fields:
            if field.type not in ("singleSelect", "multipleSelects"):
                continue

            choices = getattr(field.options, "choices", [])
            grey_choices = [c.name for c in choices if getattr(c, "color", None) in (None, "grayLight2", "grayLight1")]

            if grey_choices:
                results["grey_fields"].append({
                    "field": field.name,
                    "grey_options": grey_choices,
                })
                logger.warning(
                    f"Field '{field.name}' has {len(grey_choices)} grey options. "
                    f"Run 'python scripts/colorize_airtable.py' to generate an Airtable Scripting Extension script."
                )
            else:
                results["ok_fields"].append(field.name)

        grey_count = len(results["grey_fields"])
        if grey_count:
            logger.warning("GREY TAGS DETECTED IN AIRTABLE")
            logger.warning("Airtable's REST API cannot set option colors on existing fields.")
            logger.warning("Free plan: set colors manually or see scripts/airtable_color_guide.md")
            logger.warning("Paid plan: run 'python scripts/colorize_airtable.py' for a Scripting Extension script.")

        return results


# Singleton
_airtable_client: Optional[AirtableClient] = None


# ---------------------------------------------------------------------------
# Recommended colors for each select / multi-select field
# ---------------------------------------------------------------------------
# These color names match Airtable's Scripting Extension / REST API:
# https://airtable.com/developers/web/api/field-model
# ---------------------------------------------------------------------------
SELECT_FIELD_COLORS: Dict[str, Dict[str, str]] = {
    "route": {
        "principal": "greenLight2",
        "triage": "yellowLight2",
        "archive": "redLight2",
        "excluded": "grayLight2",
    },
    "lead_type": {
        "project": "blueLight2",
        "counterparty": "purpleLight2",
        "fund": "cyanLight2",
    },
    "source_channel": {
        "twitter": "cyanLight2",
        "twitter_dm": "cyanDark1",
        "telegram_group": "blueLight2",
        "telegram_dm": "blueDark1",
        "email": "purpleLight2",
        "linkedin": "blueLight1",
        "web_form": "grayLight2",
        "manual_paste": "yellowLight2",
        "outbound": "pinkLight2",
    },
    "enrichment_status": {
        "pending": "yellowLight2",
        "partial": "orangeLight2",
        "complete": "greenLight2",
        "failed": "redLight2",
        "in_progress": "yellowLight1",
        "completed": "greenLight1",
    },
    "outreach_status": {
        "not_sent": "grayLight2",
        "sequenced": "blueLight2",
        "replied": "greenLight2",
        "opted_out": "redLight2",
        "none": "grayLight1",
        "drafted": "blueLight1",
        "sent": "blueBright",
        "bounced": "redLight1",
    },
    "round_stage": {
        "pre-seed": "yellowLight2",
        "seed": "greenLight2",
        "series_a": "blueLight2",
        "strategic": "purpleLight2",
        "public": "cyanLight2",
    },
    "contact_role": {
        "founder": "purpleLight2",
        "ceo": "blueLight2",
        "bd": "cyanLight2",
        "partnerships": "greenLight2",
        "treasury": "yellowLight2",
        "token": "orangeLight2",
        "other": "grayLight2",
    },
    "urgency_signal": {
        "high": "redLight2",
        "medium": "yellowLight2",
        "low": "greenLight2",
    },
    "exclusion_reason": {
        "pseudonymous_no_track_record": "redLight2",
        "raise_too_small": "orangeLight2",
        "no_pillar_fit": "yellowLight2",
        "sanctioned_jurisdiction": "redDark1",
        "rug_history": "redLight1",
        "recently_closed_lost": "grayLight2",
        "token_security_fail": "pinkLight2",
        "wallet_provenance_fail": "pinkLight1",
        "unverifiable_fund": "orangeLight1",
        "bad_faith": "redBright",
    },
    "outreach_variant": {
        "project": "blueLight2",
        "counterparty": "purpleLight2",
        "fund": "greenLight2",
    },
    "pillar_tags": {
        "otc": "greenLight2",
        "lending": "blueLight2",
        "mm": "purpleLight2",
        "liquidation": "redLight2",
        "primary": "cyanLight2",
        "secondaries": "pinkLight2",
    },
    "enrichment_sources": {
        "rootdata": "greenLight2",
        "defillama": "blueLight2",
        "coingecko": "purpleLight2",
        "twitter": "cyanLight2",
        "apollo": "cyanLight1",
        "hunter": "pinkLight2",
    },
    "status": {
        "new": "blueLight2",
        "screening": "yellowLight2",
        "due_diligence": "orangeLight2",
        "term_sheet": "purpleLight2",
        "closed_won": "greenLight2",
        "closed_lost": "redLight2",
        "paused": "grayLight2",
    },
    "priority": {
        "high": "redLight2",
        "medium": "yellowLight2",
        "low": "greenLight2",
    },
}


# Singleton
_airtable_client: Optional[AirtableClient] = None


def get_airtable_client() -> AirtableClient:
    global _airtable_client
    if _airtable_client is None:
        _airtable_client = AirtableClient()
    return _airtable_client
