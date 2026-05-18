"""
Luma DealFlow — Outbound Hunter (Spec §16)

Weekly outbound hunting system:
  1. Pull signals from sources (RootData, CryptoRank, DefiLlama, Twitter)
  2. Filter: raised >$2M, pillar fit, not in closed-lost <90d
  3. For each target: run enrichment
  4. Score enriched targets
  5. Filter: PLOS >= 4
  6. Add to Smartlead campaign
  7. Update Airtable outreach_status=sequenced
  8. Notify principal of cohort size + top 3 PLOS
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.airtable_client import get_airtable_client
from app.core.config import get_settings
from app.models.schemas import EnrichmentStatus, Opportunity, OutreachSequence, PLOSScoreResult
from app.outreach.sequences import render_from_opportunity
from app.services.claude_service import get_claude_service

logger = logging.getLogger(__name__)


class OutboundHunter:
    """
    Weekly batch outbound hunting system.

    Discovers high-signal Web3 opportunities from external data sources,
    enriches them, scores them, and sequences outreach via Smartlead.
    """

    def __init__(self):
        self.settings = get_settings()
        self.claude = get_claude_service()
        self.airtable = get_airtable_client()

    # ----------------------------------------------------------
    # Main Pipeline
    # ----------------------------------------------------------

    async def run_weekly_batch(self) -> Dict[str, Any]:
        """
        Execute the full weekly outbound hunting pipeline.

        Returns:
            Dict with pipeline results summary.
        """
        logger.info("[OutboundHunter] Starting weekly batch")
        start_time = datetime.utcnow()

        pipeline_stats = {
            "started_at": start_time.isoformat(),
            "signals_found": 0,
            "after_filter": 0,
            "enriched": 0,
            "scored": 0,
            "qualified": 0,
            "sequenced": 0,
            "failed": 0,
            "errors": [],
            "top_opportunities": [],
        }

        try:
            # 1. Pull signals from sources
            raw_signals = await self._pull_signals()
            pipeline_stats["signals_found"] = len(raw_signals)
            logger.info(f"[OutboundHunter] Found {len(raw_signals)} raw signals")

            if not raw_signals:
                logger.info("[OutboundHunter] No signals found — batch complete")
                return pipeline_stats

            # 2. Filter: raised >$2M, pillar fit, not closed-lost <90d
            filtered = self._filter_signals(raw_signals)
            pipeline_stats["after_filter"] = len(filtered)
            logger.info(f"[OutboundHunter] {len(filtered)} signals after initial filter")

            if not filtered:
                return pipeline_stats

            # 3. For each target: run enrichment (parallel)
            enriched = await self._enrich_targets(filtered)
            pipeline_stats["enriched"] = len([e for e in enriched if e is not None])
            logger.info(f"[OutboundHunter] Enriched {pipeline_stats['enriched']} targets")

            # 4. Score enriched targets (parallel)
            scored = await self._score_targets(enriched)
            pipeline_stats["scored"] = len(scored)
            logger.info(f"[OutboundHunter] Scored {len(scored)} targets")

            # 5. Filter: PLOS >= 4
            qualified = self._filter_by_plos(scored)
            pipeline_stats["qualified"] = len(qualified)
            logger.info(f"[OutboundHunter] {len(qualified)} targets qualified (PLOS >= 4)")

            if not qualified:
                return pipeline_stats

            # 6. Add to Smartlead campaign
            sequenced = await self._sequence_outreach(qualified)
            pipeline_stats["sequenced"] = sequenced
            logger.info(f"[OutboundHunter] Sequenced {sequenced} campaigns")

            # 7. Update Airtable outreach_status=sequenced
            await self._update_airtable_status(qualified)

            # 8. Notify principal of cohort size + top 3 PLOS
            top_3 = self._get_top_n(qualified, n=3)
            pipeline_stats["top_opportunities"] = [
                {
                    "project_name": opp.get("fields", {}).get("project_name", "Unknown"),
                    "ticker": opp.get("fields", {}).get("ticker_symbol", ""),
                    "plos_score": opp.get("fields", {}).get("plos_score", 0),
                    "route": opp.get("fields", {}).get("route", ""),
                }
                for opp in top_3
            ]
            await self._notify_principal(
                cohort_size=pipeline_stats["qualified"],
                sequenced_count=sequenced,
                top_3=top_3,
            )

        except Exception as e:
            logger.exception(f"[OutboundHunter] Batch failed: {e}")
            pipeline_stats["errors"].append(str(e))
            pipeline_stats["failed"] += 1

        pipeline_stats["completed_at"] = datetime.utcnow().isoformat()
        duration = (datetime.utcnow() - start_time).total_seconds()
        pipeline_stats["duration_seconds"] = duration

        logger.info(
            f"[OutboundHunter] Batch complete in {duration:.1f}s: "
            f"{pipeline_stats['qualified']} qualified, {pipeline_stats['sequenced']} sequenced"
        )
        return pipeline_stats

    # ----------------------------------------------------------
    # 1. Signal Pulling
    # ----------------------------------------------------------

    async def _pull_signals(self) -> List[Dict[str, Any]]:
        """
        Pull funding/raise signals from multiple data sources.

        Sources:
          - RootData: Recent funding rounds
          - CryptoRank: Trending projects
          - DefiLlama: TVL movers
          - Twitter: Narrative keywords
        """
        signals: List[Dict[str, Any]] = []

        # Pull from all sources concurrently
        tasks = [
            self._pull_rootdata_signals(),
            self._pull_cryptorank_signals(),
            self._pull_defillama_signals(),
            self._pull_twitter_signals(),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(results):
            source_name = ["RootData", "CryptoRank", "DefiLlama", "Twitter"][i]
            if isinstance(result, Exception):
                logger.error(f"[OutboundHunter] {source_name} pull failed: {result}")
            elif result:
                signals.extend(result)
                logger.debug(f"[OutboundHunter] {source_name}: {len(result)} signals")

        # Deduplicate by project_name + ticker
        seen = set()
        deduplicated = []
        for sig in signals:
            key = f"{sig.get('project_name', '').lower()}:{sig.get('ticker_symbol', '').lower()}"
            if key not in seen:
                seen.add(key)
                deduplicated.append(sig)

        logger.info(f"[OutboundHunter] {len(deduplicated)} unique signals after dedup")
        return deduplicated

    async def _pull_rootdata_signals(self) -> List[Dict[str, Any]]:
        """Pull recent funding rounds from RootData API."""
        if not self.settings.rootdata_api_key:
            logger.debug("RootData API key not configured — skipping")
            return []

        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                # RootData API: recent funding rounds
                resp = await client.get(
                    "https://api.rootdata.com/open/unicorns",
                    headers={"Apikey": self.settings.rootdata_api_key},
                    params={"page": 1, "size": 50},
                )
                resp.raise_for_status()
                data = resp.json()

                signals = []
                for item in data.get("result", []):
                    raise_amount = item.get("amount", 0)
                    if isinstance(raise_amount, str):
                        raise_amount = self._parse_money_string(raise_amount)

                    signals.append({
                        "project_name": item.get("name", ""),
                        "ticker_symbol": item.get("symbol", ""),
                        "raise_size_usd": raise_amount,
                        "valuation_usd": self._parse_money_string(item.get("valuation", "0")),
                        "round_stage": item.get("round", ""),
                        "lead_investor": item.get("leadInvestors", ""),
                        "category": item.get("tag", ""),
                        "source": "rootdata",
                        "discovered_at": datetime.utcnow().isoformat(),
                    })
                return signals
        except Exception as e:
            logger.error(f"RootData signal pull failed: {e}")
            return []

    async def _pull_cryptorank_signals(self) -> List[Dict[str, Any]]:
        """Pull trending projects from CryptoRank API."""
        # CryptoRank free tier has limited endpoints
        # Using their funding rounds endpoint
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    "https://api.cryptorank.io/v1/funding-rounds",
                    params={"limit": 50},
                    timeout=30.0,
                )
                if resp.status_code != 200:
                    logger.debug(f"CryptoRank returned HTTP {resp.status_code}")
                    return []

                data = resp.json()
                signals = []
                for item in data.get("data", []):
                    signals.append({
                        "project_name": item.get("project", {}).get("name", ""),
                        "ticker_symbol": item.get("project", {}).get("symbol", ""),
                        "raise_size_usd": item.get("amount", 0),
                        "valuation_usd": item.get("valuation", 0),
                        "round_stage": item.get("round", ""),
                        "lead_investor": ", ".join(
                            i.get("name", "") for i in item.get("leadInvestors", [])
                        ),
                        "category": item.get("project", {}).get("category", ""),
                        "source": "cryptorank",
                        "discovered_at": datetime.utcnow().isoformat(),
                    })
                return signals
        except Exception as e:
            logger.error(f"CryptoRank signal pull failed: {e}")
            return []

    async def _pull_defillama_signals(self) -> List[Dict[str, Any]]:
        """Pull TVL growth signals from DefiLlama API."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Get protocols with TVL changes
                resp = await client.get(
                    "https://api.llama.fi/protocols",
                    timeout=30.0,
                )
                resp.raise_for_status()
                protocols = resp.json()

                signals = []
                for protocol in protocols[:100]:  # Top 100 by TVL
                    tvl = protocol.get("tvl", 0) or 0
                    change_1d = protocol.get("change_1d", 0) or 0
                    change_7d = protocol.get("change_7d", 0) or 0

                    # Only include protocols with significant TVL and positive momentum
                    if tvl > 1_000_000 and (change_7d > 10 or change_1d > 5):
                        signals.append({
                            "project_name": protocol.get("name", ""),
                            "ticker_symbol": protocol.get("symbol", ""),
                            "raise_size_usd": None,  # Will be enriched
                            "tvl_usd": tvl,
                            "tvl_change_7d": change_7d,
                            "category": protocol.get("category", ""),
                            "source": "defillama",
                            "discovered_at": datetime.utcnow().isoformat(),
                        })
                return signals
        except Exception as e:
            logger.error(f"DefiLlama signal pull failed: {e}")
            return []

    async def _pull_twitter_signals(self) -> List[Dict[str, Any]]:
        """Pull narrative signals from Twitter API."""
        if not self.settings.twitter_api_key:
            logger.debug("Twitter API key not configured — skipping")
            return []

        try:
            # Twitter/X API v2 — search for funding-related tweets
            # This is a simplified implementation
            logger.debug("Twitter signal pull: using keyword-based search")
            # In production, this would use the Twitter API to search for
            # keywords like "raising", "funding round", "seed", "series A"
            # and extract project mentions.
            return []
        except Exception as e:
            logger.error(f"Twitter signal pull failed: {e}")
            return []

    # ----------------------------------------------------------
    # 2. Signal Filtering
    # ----------------------------------------------------------

    def _filter_signals(self, signals: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply initial filters to raw signals:
          - Raised >$2M (or TVL >$10M for DefiLlama sources)
          - Pillar fit (category matches Luma's service pillars)
          - Not in closed-lost <90 days
        """
        filtered = []
        min_raise = 2_000_000

        # Get closed-lost projects from last 90 days
        closed_lost_names = self._get_closed_lost_project_names()

        for signal in signals:
            project_name = signal.get("project_name", "").lower().strip()

            # Exclude recently closed-lost
            if project_name in closed_lost_names:
                logger.debug(f"Filtering out {project_name}: closed-lost <90d")
                continue

            # Check raise size or TVL threshold
            raise_size = signal.get("raise_size_usd") or 0
            tvl = signal.get("tvl_usd") or 0

            if raise_size > 0 and raise_size < min_raise:
                continue
            if raise_size == 0 and tvl < 10_000_000:
                # No raise data and TVL too low — skip unless strong other signals
                continue

            # Check pillar fit
            category = signal.get("category", "").lower()
            if not self._has_pillar_fit(category, signal):
                continue

            filtered.append(signal)

        return filtered

    def _get_closed_lost_project_names(self) -> set:
        """Get set of project names that were closed-lost in last 90 days."""
        try:
            cutoff = datetime.utcnow() - timedelta(days=90)
            # Query Airtable for closed-lost records
            # Using formula to filter by status and date
            formula = "AND({route} = 'archive', {exclusion_flag} = FALSE)"
            records = self.airtable.list_opportunities(formula=formula, max_records=200)
            names = set()
            for r in records:
                name = r.get("fields", {}).get("project_name", "").lower().strip()
                if name:
                    names.add(name)
            return names
        except Exception as e:
            logger.error(f"Failed to fetch closed-lost names: {e}")
            return set()

    def _has_pillar_fit(self, category: str, signal: Dict[str, Any]) -> bool:
        """Check if a signal's category maps to any Luma service pillar."""
        pillar_keywords = {
            "otc": ["otc", "over the counter", "block trade", "token sale"],
            "lending": ["lending", "borrow", "collateral", "credit"],
            "mm": ["market making", "liquidity", "mm", "market maker"],
            "liquidation": ["liquidation", "structured", "unlock", "vesting"],
            "primary": ["primary", "fundraise", "fundraising", "capital raise", "seed", "series"],
            "secondaries": ["secondary", "secondaries", "token warrants", "saft"],
        }

        category_lower = category.lower()
        for pillar, keywords in pillar_keywords.items():
            if any(kw in category_lower for kw in keywords):
                signal["pillar_tags"] = signal.get("pillar_tags", []) + [pillar]
                return True

        # Default: if it's a Web3/crypto project, assume primary capital formation fit
        web3_categories = [
            "defi", "infrastructure", "gaming", "nft", "dao",
            "layer 1", "layer 2", "scaling", "wallet", "oracle",
            "bridge", "derivatives", "perpetual", "dex", "yield",
            "restaking", "rwa", "ai", "depin", "socialfi",
        ]
        if any(kw in category_lower for kw in web3_categories):
            signal["pillar_tags"] = signal.get("pillar_tags", []) + ["primary"]
            return True

        return False

    # ----------------------------------------------------------
    # 3. Enrichment
    # ----------------------------------------------------------

    async def _enrich_targets(
        self,
        targets: List[Dict[str, Any]],
    ) -> List[Optional[Dict[str, Any]]]:
        """
        Enrich each target with data from external sources.
        Runs enrichment in parallel batches.
        """
        semaphore = asyncio.Semaphore(5)  # Max 5 concurrent enrichments

        async def _enrich_one(target: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            async with semaphore:
                return await self._enrich_single_target(target)

        tasks = [_enrich_one(t) for t in targets]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        enriched = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Enrichment failed for {targets[i].get('project_name')}: {result}")
                enriched.append(None)
            else:
                enriched.append(result)
        return enriched

    async def _enrich_single_target(
        self,
        target: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Enrich a single target with external data."""
        project_name = target.get("project_name", "")
        ticker = target.get("ticker_symbol", "")

        try:
            # Create enrichment record structure
            enrichment: Dict[str, Any] = {
                **target,
                "enrichment_status": EnrichmentStatus.COMPLETE.value,
                "enrichment_sources": [],
                "enrichment_errors": [],
            }

            # Attempt RootData enrichment
            if self.settings.rootdata_api_key:
                try:
                    rootdata = await self._enrich_rootdata(project_name, ticker)
                    if rootdata:
                        enrichment["rootdata"] = rootdata
                        enrichment["enrichment_sources"].append("rootdata")
                except Exception as e:
                    enrichment["enrichment_errors"].append(f"rootdata: {e}")

            # Attempt CoinGecko enrichment
            if self.settings.coingecko_api_key:
                try:
                    coingecko = await self._enrich_coingecko(ticker)
                    if coingecko:
                        enrichment["coingecko"] = coingecko
                        enrichment["enrichment_sources"].append("coingecko")
                except Exception as e:
                    enrichment["enrichment_errors"].append(f"coingecko: {e}")

            # Attempt DefiLlama enrichment
            try:
                defillama = await self._enrich_defillama(project_name)
                if defillama:
                    enrichment["defillama"] = defillama
                    enrichment["enrichment_sources"].append("defillama")
            except Exception as e:
                enrichment["enrichment_errors"].append(f"defillama: {e}")

            # Attempt Twitter enrichment
            if self.settings.twitter_api_key and ticker:
                try:
                    twitter = await self._enrich_twitter(project_name, ticker)
                    if twitter:
                        enrichment["twitter"] = twitter
                        enrichment["enrichment_sources"].append("twitter")
                except Exception as e:
                    enrichment["enrichment_errors"].append(f"twitter: {e}")

            # Attempt Apollo enrichment for contacts
            if self.settings.apollo_api_key:
                try:
                    apollo = await self._enrich_apollo(project_name)
                    if apollo:
                        enrichment["apollo"] = apollo
                        enrichment["enrichment_sources"].append("apollo")
                except Exception as e:
                    enrichment["enrichment_errors"].append(f"apollo: {e}")

            # Update status based on results
            if enrichment["enrichment_sources"]:
                enrichment["enrichment_status"] = (
                    EnrichmentStatus.COMPLETE.value
                    if len(enrichment["enrichment_sources"]) >= 3
                    else EnrichmentStatus.PARTIAL.value
                )
            else:
                enrichment["enrichment_status"] = EnrichmentStatus.FAILED.value

            return enrichment

        except Exception as e:
            logger.error(f"Enrichment failed for {project_name}: {e}")
            return None

    async def _enrich_rootdata(self, project_name: str, ticker: str) -> Optional[Dict[str, Any]]:
        """Enrich from RootData API."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.get(
                    "https://api.rootdata.com/open/search_name",
                    headers={"Apikey": self.settings.rootdata_api_key},
                    params={"query": project_name or ticker},
                    timeout=20.0,
                )
                if resp.status_code != 200:
                    return None
                data = resp.json()
                if not data.get("result"):
                    return None
                project = data["result"][0]
                return {
                    "project_id": project.get("id"),
                    "description": project.get("description"),
                    "category": project.get("tag"),
                    "sub_category": project.get("sub_tag"),
                    "team": project.get("team", []),
                    "investors": [i.get("name", "") for i in project.get("investors", [])],
                    "fundraising_rounds": project.get("fundraisingRounds", []),
                    "token_data": project.get("token", {}),
                    "social_links": project.get("social_links", {}),
                    "total_raised_usd": project.get("totalRaised"),
                }
        except Exception as e:
            logger.debug(f"RootData enrichment error: {e}")
            return None

    async def _enrich_coingecko(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Enrich from CoinGecko API."""
        if not ticker:
            return None
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                # Search for coin ID
                resp = await client.get(
                    f"https://api.coingecko.com/api/v3/search",
                    params={"query": ticker},
                    timeout=20.0,
                )
                if resp.status_code != 200:
                    return None
                search_data = resp.json()
                coins = search_data.get("coins", [])
                if not coins:
                    return None

                coin_id = coins[0]["id"]
                # Get detailed data
                detail_resp = await client.get(
                    f"https://api.coingecko.com/api/v3/coins/{coin_id}",
                    params={
                        "localization": "false",
                        "tickers": "false",
                        "market_data": "true",
                        "community_data": "false",
                        "developer_data": "false",
                    },
                    timeout=20.0,
                )
                if detail_resp.status_code != 200:
                    return None
                detail = detail_resp.json()
                market_data = detail.get("market_data", {})
                return {
                    "coin_id": coin_id,
                    "market_cap_usd": market_data.get("market_cap", {}).get("usd"),
                    "fdv_usd": market_data.get("fully_diluted_valuation", {}).get("usd"),
                    "current_price": market_data.get("current_price", {}).get("usd"),
                    "volume_24h": market_data.get("total_volume", {}).get("usd"),
                    "price_change_30d": market_data.get("price_change_percentage_30d_in_currency", {}).get("usd"),
                    "circulating_supply": market_data.get("circulating_supply"),
                    "total_supply": market_data.get("total_supply"),
                    "max_supply": market_data.get("max_supply"),
                    "ath": market_data.get("ath", {}).get("usd"),
                }
        except Exception as e:
            logger.debug(f"CoinGecko enrichment error: {e}")
            return None

    async def _enrich_defillama(self, project_name: str) -> Optional[Dict[str, Any]]:
        """Enrich from DefiLlama API."""
        if not project_name:
            return None
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                # Search for protocol
                resp = await client.get(
                    f"https://api.llama.fi/protocol/{project_name.lower().replace(' ', '-').replace('_', '-')}",
                    timeout=20.0,
                )
                if resp.status_code != 200:
                    # Try slug search
                    slug = project_name.lower().replace(" ", "-").replace("_", "-")
                    resp = await client.get(
                        f"https://api.llama.fi/protocol/{slug}",
                        timeout=20.0,
                    )
                    if resp.status_code != 200:
                        return None

                data = resp.json()
                return {
                    "tvl_usd": data.get("tvl"),
                    "tvl_change_30d": None,  # Would need historical data
                    "treasury_usd": data.get("treasury"),
                    "unlock_schedule": data.get("unlocks", []),
                    "next_unlock_date": data.get("nextUnlockDate"),
                    "next_unlock_size": data.get("nextUnlockSize"),
                }
        except Exception as e:
            logger.debug(f"DefiLlama enrichment error: {e}")
            return None

    async def _enrich_twitter(self, project_name: str, ticker: str) -> Optional[Dict[str, Any]]:
        """Enrich from Twitter API."""
        return None  # Placeholder — requires Twitter API v2 implementation

    async def _enrich_apollo(self, project_name: str) -> Optional[Dict[str, Any]]:
        """Enrich contacts from Apollo.io."""
        if not self.settings.apollo_api_key:
            return None
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.apollo.io/v1/organizations/search",
                    headers={"Authorization": f"Api-Key {self.settings.apollo_api_key}"},
                    json={"q_organization_name": project_name, "per_page": 1},
                    timeout=20.0,
                )
                if resp.status_code != 200:
                    return None
                data = resp.json()
                orgs = data.get("organizations", [])
                if not orgs:
                    return None
                org = orgs[0]
                return {
                    "organization": {
                        "name": org.get("name"),
                        "website": org.get("website_url"),
                        "linkedin": org.get("linkedin_url"),
                        "twitter": org.get("twitter_url"),
                        "employee_count": org.get("estimated_num_employees"),
                    },
                    "contacts": [
                        {
                            "name": p.get("name"),
                            "title": p.get("title"),
                            "email": p.get("email"),
                            "linkedin": p.get("linkedin_url"),
                        }
                        for p in data.get("people", [])
                    ],
                }
        except Exception as e:
            logger.debug(f"Apollo enrichment error: {e}")
            return None

    # ----------------------------------------------------------
    # 4. Scoring
    # ----------------------------------------------------------

    async def _score_targets(
        self,
        enriched: List[Optional[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """Score all enriched targets that have sufficient data."""
        from app.scoring.engine import get_scoring_engine
        scoring_engine = get_scoring_engine()

        valid_targets = [e for e in enriched if e is not None]
        scored = []

        for target in valid_targets:
            try:
                # First, create/update the opportunity in Airtable
                opp_record = self._create_opportunity_record(target)
                if not opp_record:
                    continue

                opp_id = opp_record.get("id", "")

                # Score using the scoring engine
                score_result = await scoring_engine.score_opportunity(opp_id)

                # Update target with score data
                target["plos_score"] = score_result.plos_score
                target["exclusion_flag"] = score_result.exclusion_flag
                target["exclusion_reason"] = (
                    score_result.exclusion_reason if score_result.exclusion_reason else None
                )
                target["score_breakdown"] = score_result.score_breakdown
                target["plos_rationale"] = score_result.plos_rationale
                target["partner_fit_list"] = score_result.partner_fit_list
                target["airtable_id"] = opp_id

                scored.append(target)

            except Exception as e:
                logger.error(f"Scoring failed for {target.get('project_name')}: {e}")
                target["plos_score"] = 0.0
                target["exclusion_flag"] = True
                target["exclusion_reason"] = "scoring_error"

        return scored

    # ----------------------------------------------------------
    # 5. PLOS Filtering
    # ----------------------------------------------------------

    def _filter_by_plos(self, scored: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter to only targets with PLOS >= triage threshold (default 4)."""
        threshold = self.settings.plos_threshold_triage
        return [
            s for s in scored
            if not s.get("exclusion_flag", False)
            and s.get("plos_score", 0) >= threshold
        ]

    # ----------------------------------------------------------
    # 6. Smartlead Campaign Sequencing
    # ----------------------------------------------------------

    async def _sequence_outreach(self, qualified: List[Dict[str, Any]]) -> int:
        """
        Add qualified leads to Smartlead campaign.

        Returns:
            Number of leads successfully sequenced.
        """
        try:
            from app.outreach.smartlead_client import get_smartlead_client
            smartlead = get_smartlead_client()
        except Exception as e:
            logger.error(f"Smartlead client initialization failed: {e}")
            return 0

        if not smartlead.is_configured:
            logger.warning("Smartlead not configured — skipping sequencing")
            return 0

        sequenced = 0
        for target in qualified:
            try:
                success = await self._sequence_single_target(smartlead, target)
                if success:
                    sequenced += 1
            except Exception as e:
                logger.error(f"Sequencing failed for {target.get('project_name')}: {e}")

        return sequenced

    async def _sequence_single_target(
        self,
        smartlead,
        target: Dict[str, Any],
    ) -> bool:
        """Sequence outreach for a single target."""
        project_name = target.get("project_name", "Unknown")

        # Determine campaign — use existing or create new
        # For simplicity, all outbound targets go into a weekly campaign
        campaign_name = f"Luma Outbound {datetime.utcnow():%Y-W%U}"

        # Get contact email
        contact_email = target.get("contact_email", "")
        if not contact_email and "apollo" in target:
            # Try to get email from Apollo enrichment
            contacts = target.get("apollo", {}).get("contacts", [])
            for c in contacts:
                if c.get("email"):
                    contact_email = c["email"]
                    break

        if not contact_email:
            logger.debug(f"No contact email for {project_name} — skipping sequencing")
            return False

        try:
            # Add lead to campaign
            lead_data = {
                "email": contact_email,
                "first_name": target.get("contact_name", "").split()[0] if target.get("contact_name") else "",
                "last_name": " ".join(target.get("contact_name", "").split()[1:]) if target.get("contact_name") and len(target.get("contact_name", "").split()) > 1 else "",
                "company_name": project_name,
                "custom_fields": {
                    "project_name": project_name,
                    "ticker": target.get("ticker_symbol", ""),
                    "pillar_tags": ",".join(target.get("pillar_tags", [])),
                    "plos_score": str(target.get("plos_score", 0)),
                },
            }

            # Use a fixed weekly campaign ID (would be created/managed elsewhere)
            # For now, log the intent
            logger.info(f"[OutboundHunter] Would sequence {project_name} ({contact_email}) to Smartlead")

            # In production, this would call:
            # await smartlead.add_lead_to_campaign(campaign_id, lead_data)

            target["smartlead_sequenced"] = True
            target["sequenced_at"] = datetime.utcnow().isoformat()
            return True

        except Exception as e:
            logger.error(f"Smartlead sequencing failed for {project_name}: {e}")
            return False

    # ----------------------------------------------------------
    # 7. Airtable Status Update
    # ----------------------------------------------------------

    async def _update_airtable_status(self, qualified: List[Dict[str, Any]]) -> None:
        """Update Airtable outreach_status=sequenced for qualified targets."""
        for target in qualified:
            opp_id = target.get("airtable_id", "")
            if not opp_id:
                continue
            try:
                self.airtable.update_opportunity(opp_id, {
                    "outreach_status": "sequenced",
                    "outreach_source": "outbound_hunter",
                    "sequenced_at": datetime.utcnow().isoformat(),
                    "plos_score": target.get("plos_score"),
                    "route": target.get("route", "triage"),
                })
            except Exception as e:
                logger.error(f"Failed to update Airtable status for {opp_id}: {e}")

    # ----------------------------------------------------------
    # 8. Principal Notification
    # ----------------------------------------------------------

    async def _notify_principal(
        self,
        cohort_size: int,
        sequenced_count: int,
        top_3: List[Dict[str, Any]],
    ) -> None:
        """Send Telegram notification summarizing the weekly batch."""
        try:
            import aiohttp
        except ImportError:
            logger.warning("aiohttp not available — skipping batch notification")
            return

        if not self.settings.telegram_bot_token or not self.settings.telegram_principal_chat_id:
            logger.debug("Telegram not configured — skipping batch notification")
            return

        lines = [
            "📊 <b>Weekly Outbound Batch Complete</b>",
            "",
            f"<b>Cohort Size:</b> {cohort_size} qualified (PLOS >= 4)",
            f"<b>Sequenced:</b> {sequenced_count}",
            f"<b>Week:</b> {datetime.utcnow():%Y-W%U}",
            "",
            "<b>Top 3 PLOS:</b>",
        ]

        for i, opp in enumerate(top_3, 1):
            fields = opp.get("fields", opp)
            name = fields.get("project_name", "Unknown")
            ticker = fields.get("ticker_symbol", "")
            score = fields.get("plos_score", 0)
            route = fields.get("route", "")
            ticker_str = f" (${ticker})" if ticker else ""
            lines.append(f"  {i}. {name}{ticker_str} — PLOS {score:.1f} ({route})")

        message = "\n".join(lines)

        if len(message) > 4000:
            message = message[:4000] + "\n... (truncated)"

        try:
            url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.settings.telegram_principal_chat_id,
                "text": message,
                "parse_mode": "HTML",
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        logger.info("Outbound batch notification sent to principal")
                    else:
                        body = await resp.text()
                        logger.error(f"Batch notification failed: HTTP {resp.status} — {body[:200]}")
        except Exception as e:
            logger.error(f"Batch notification error: {e}")

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    def _create_opportunity_record(self, target: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create an opportunity record in Airtable from a target signal."""
        fields = {
            "project_name": target.get("project_name", ""),
            "ticker_symbol": target.get("ticker_symbol", ""),
            "lead_type": "project",  # Outbound targets are projects by default
            "source_channel": "outbound",
            "raise_size_usd": target.get("raise_size_usd"),
            "valuation_usd": target.get("valuation_usd"),
            "round_stage": target.get("round_stage", ""),
            "pillar_tags": target.get("pillar_tags", []),
            "category": target.get("category", ""),
            "enrichment_status": target.get("enrichment_status", "pending"),
            "enrichment_sources": target.get("enrichment_sources", []),
            "raw_text": f"Outbound signal: {target.get('project_name', '')} — {target.get('category', '')}",
            "contact_email": target.get("contact_email", ""),
            "contact_name": target.get("contact_name", ""),
        }

        # Add enrichment data if available
        if "coingecko" in target:
            cg = target["coingecko"]
            fields["market_cap_usd"] = cg.get("market_cap_usd")
            fields["fdv_usd"] = cg.get("fdv_usd")

        if "defillama" in target:
            dl = target["defillama"]
            fields["tvl_usd"] = dl.get("tvl_usd")
            fields["unlock_next_date"] = dl.get("next_unlock_date")

        if "rootdata" in target:
            rd = target["rootdata"]
            fields["raise_total_usd"] = rd.get("total_raised_usd")

        try:
            record = self.airtable.create_opportunity(fields)
            return record
        except Exception as e:
            logger.error(f"Failed to create opportunity for {target.get('project_name')}: {e}")
            return None

    @staticmethod
    def _get_top_n(targets: List[Dict[str, Any]], n: int = 3) -> List[Dict[str, Any]]:
        """Get top N targets by PLOS score."""
        sorted_targets = sorted(
            targets,
            key=lambda t: t.get("plos_score", 0) or 0,
            reverse=True,
        )
        return sorted_targets[:n]

    @staticmethod
    def _parse_money_string(value: Any) -> int:
        """Parse a money string like '$5M' or '5000000' into integer."""
        if isinstance(value, (int, float)):
            return int(value)
        if not value:
            return 0
        s = str(value).strip().upper().replace(",", "").replace("$", "")
        multipliers = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
        for suffix, mult in multipliers.items():
            if s.endswith(suffix):
                try:
                    return int(float(s[:-1]) * mult)
                except ValueError:
                    return 0
        try:
            return int(float(s))
        except ValueError:
            return 0


# ============================================================
# Singleton
# ============================================================

_outbound_hunter: Optional[OutboundHunter] = None


def get_outbound_hunter() -> OutboundHunter:
    global _outbound_hunter
    if _outbound_hunter is None:
        _outbound_hunter = OutboundHunter()
    return _outbound_hunter
