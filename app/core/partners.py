"""Luma DealFlow — Partner Configuration System
Generic T1/T2/T3 partner tiers with mandate matching.
Loaded from JSON config files or environment variables.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Default partner definitions (placeholder - user fills these in)
DEFAULT_PARTNERS: Dict[str, List[Dict[str, Any]]] = {
    "t1": [
        {
            "name": "Yellow Capital",
            "tier": "t1",
            "pillars": ["otc", "mm"],
            "min_ticket_usd": 500_000,
            "max_ticket_usd": 5_000_000,
            "sectors": ["defi", "infrastructure"],
            "chains": ["ethereum", "solana"],
            "contacts": [{"name": "", "email": "", "telegram": ""}],
            "notes": "OTC desk, strong on ETH/SOL blocks",
        },
        {
            "name": "OCB Group",
            "tier": "t1",
            "pillars": ["lending", "liquidation"],
            "min_ticket_usd": 1_000_000,
            "max_ticket_usd": 10_000_000,
            "sectors": ["defi"],
            "chains": ["ethereum", "arbitrum"],
            "contacts": [{"name": "", "email": "", "telegram": ""}],
            "notes": "Token-backed lending specialist",
        },
    ],
    "t2": [
        {
            "name": "Marex Financial",
            "tier": "t2",
            "pillars": ["primary", "secondaries"],
            "min_ticket_usd": 250_000,
            "max_ticket_usd": 2_000_000,
            "sectors": ["infrastructure", "gaming"],
            "chains": ["ethereum", "solana", "avalanche"],
            "contacts": [{"name": "", "email": "", "telegram": ""}],
            "notes": "Primary and secondary placements",
        },
    ],
    "t3": [
        {
            "name": "DWF Labs",
            "tier": "t3",
            "pillars": ["mm", "primary"],
            "min_ticket_usd": 100_000,
            "max_ticket_usd": 1_000_000,
            "sectors": ["gaming", "ai", "defi"],
            "chains": ["ethereum", "solana", "bsc"],
            "contacts": [{"name": "", "email": "", "telegram": ""}],
            "notes": "Market making + primary",
        },
    ],
}


class Partner:
    """A single partner with mandate definition."""

    def __init__(self, data: dict) -> None:
        self.name: str = data["name"]
        self.tier: str = data["tier"]  # t1 | t2 | t3
        self.pillars: List[str] = data.get("pillars", [])
        self.min_ticket_usd: int = data.get("min_ticket_usd", 0)
        self.max_ticket_usd: int = data.get("max_ticket_usd", 0)
        self.sectors: List[str] = data.get("sectors", [])
        self.chains: List[str] = data.get("chains", [])
        self.contacts: List[Dict[str, str]] = data.get("contacts", [])
        self.notes: str = data.get("notes", "")

    def matches_opportunity(self, opp: dict) -> float:
        """Return match score 0.0-1.0 based on how well this partner fits an opportunity.

        Scoring criteria:
            - Pillar overlap (tags vs partner pillars)
            - Ticket size fit (raise size within partner's range)
            - Sector overlap (opportunity sector in partner's sectors)

        Args:
            opp: Opportunity dict with keys like pillar_tags, raise_size_usd,
                 position_size_usd, category, sector.

        Returns:
            Float score between 0.0 and 1.0. Higher is better match.
        """
        score = 0.0
        checks = 0

        # Check pillar overlap
        opp_pillars = opp.get("pillar_tags", [])
        if opp_pillars:
            checks += 1
            overlap = len(set(self.pillars) & set(opp_pillars))
            score += overlap / max(len(self.pillars), 1)

        # Check ticket size fit
        raise_size = opp.get("raise_size_usd") or opp.get("position_size_usd", 0)
        if raise_size:
            checks += 1
            if self.min_ticket_usd <= raise_size <= self.max_ticket_usd:
                score += 1.0
            elif raise_size >= self.min_ticket_usd * 0.5:
                score += 0.5

        # Check sector overlap
        opp_sector = opp.get("category") or opp.get("sector", "")
        if opp_sector and self.sectors:
            checks += 1
            opp_sectors = (
                [opp_sector] if isinstance(opp_sector, str) else opp_sector
            )
            normalized_self = [s.lower() for s in self.sectors]
            if any(s.lower() in normalized_self for s in opp_sectors):
                score += 1.0

        return score / max(checks, 1) if checks > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "tier": self.tier,
            "pillars": self.pillars,
            "min_ticket_usd": self.min_ticket_usd,
            "max_ticket_usd": self.max_ticket_usd,
            "sectors": self.sectors,
            "chains": self.chains,
            "notes": self.notes,
        }


class PartnerRegistry:
    """Registry of all partners with query and matching methods."""

    def __init__(self) -> None:
        self._partners: List[Partner] = []
        self._load_partners()

    def _load_partners(self) -> None:
        """Load partners from partners.json if exists, else use defaults."""
        settings = get_settings()
        json_path = os.path.join(os.path.dirname(__file__), "partners.json")

        # Attempt 1: Load from partners.json file
        if os.path.exists(json_path):
            try:
                with open(json_path, encoding="utf-8") as fh:
                    data = json.load(fh)
                for tier in ("t1", "t2", "t3"):
                    for partner_data in data.get(tier, []):
                        self._partners.append(Partner(partner_data))
                logger.info(
                    "Loaded %d partners from partners.json", len(self._partners)
                )
                return
            except (json.JSONDecodeError, OSError, KeyError, TypeError) as exc:
                logger.error("Failed to load partners.json: %s", exc)

        # Attempt 2: Load from environment variables
        env_loaded = False
        for tier in ("t1", "t2", "t3"):
            env_data = getattr(settings, f"partners_{tier}", "[]")
            if env_data and env_data != "[]":
                try:
                    partners = json.loads(env_data)
                    for partner_data in partners:
                        partner_data["tier"] = tier
                        self._partners.append(Partner(partner_data))
                    env_loaded = True
                except json.JSONDecodeError:
                    logger.warning("Failed to parse partners_%s env var", tier)

        if env_loaded:
            logger.info(
                "Loaded %d partners from environment variables", len(self._partners)
            )
            return

        # Attempt 3: Use hardcoded defaults
        for tier, partners in DEFAULT_PARTNERS.items():
            for partner_data in partners:
                self._partners.append(Partner(partner_data))
        logger.info(
            "Loaded %d default partners", len(self._partners)
        )

    @property
    def all_partners(self) -> List[Partner]:
        """Return all registered partners."""
        return self._partners

    def get_by_tier(self, tier: str) -> List[Partner]:
        """Return partners filtered by tier (t1/t2/t3).

        Args:
            tier: The tier level to filter by.

        Returns:
            List of Partner objects matching the tier.
        """
        return [p for p in self._partners if p.tier == tier]

    def get_by_pillar(self, pillar: str) -> List[Partner]:
        """Return partners that cover a specific pillar.

        Args:
            pillar: Pillar name to filter by (e.g. 'otc', 'lending').

        Returns:
            List of Partner objects that include the pillar.
        """
        return [p for p in self._partners if pillar in p.pillars]

    def get_by_name(self, name: str) -> Optional[Partner]:
        """Return a partner by exact name match.

        Args:
            name: Partner name to look up.

        Returns:
            Partner object or None if not found.
        """
        for partner in self._partners:
            if partner.name.lower() == name.lower():
                return partner
        return None

    def find_matches(
        self, opportunity: dict, min_score: float = 0.3
    ) -> List[Tuple[Partner, float]]:
        """Find partners matching an opportunity, sorted by score descending.

        Args:
            opportunity: Dict describing the deal opportunity.
            min_score: Minimum match threshold (0.0-1.0). Defaults to 0.3.

        Returns:
            List of (Partner, score) tuples sorted by score descending.
        """
        matches: List[Tuple[Partner, float]] = []
        for partner in self._partners:
            score = partner.matches_opportunity(opportunity)
            if score >= min_score:
                matches.append((partner, score))
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches

    def add_partner(self, data: dict) -> Partner:
        """Add a new partner to the registry and persist.

        Args:
            data: Partner data dict.

        Returns:
            The newly created Partner object.
        """
        partner = Partner(data)
        self._partners.append(partner)
        self.save_to_file()
        logger.info("Added partner: %s (%s)", partner.name, partner.tier)
        return partner

    def remove_partner(self, name: str) -> bool:
        """Remove a partner by name.

        Args:
            name: Name of the partner to remove.

        Returns:
            True if removed, False if not found.
        """
        for idx, partner in enumerate(self._partners):
            if partner.name.lower() == name.lower():
                self._partners.pop(idx)
                self.save_to_file()
                logger.info("Removed partner: %s", name)
                return True
        return False

    def to_json(self) -> Dict[str, List[Dict[str, Any]]]:
        """Export all partners as a JSON-compatible dict organized by tier.

        Returns:
            Dict with t1/t2/t3 keys each containing a list of partner dicts.
        """
        result: Dict[str, List[Dict[str, Any]]] = {"t1": [], "t2": [], "t3": []}
        for partner in self._partners:
            result[partner.tier].append(partner.to_dict())
        return result

    def save_to_file(self, path: Optional[str] = None) -> None:
        """Save current partner list to a JSON file.

        Args:
            path: Output file path. Defaults to partners.json next to this module.
        """
        if path is None:
            path = os.path.join(os.path.dirname(__file__), "partners.json")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.to_json(), fh, indent=2)
            logger.info("Saved %d partners to %s", len(self._partners), path)
        except OSError as exc:
            logger.error("Failed to save partners to %s: %s", path, exc)
            raise


# Singleton
_registry: Optional[PartnerRegistry] = None


def get_partner_registry() -> PartnerRegistry:
    """Get the singleton PartnerRegistry instance.

    Returns:
        PartnerRegistry singleton.
    """
    global _registry  # noqa: PLW0603
    if _registry is None:
        _registry = PartnerRegistry()
    return _registry
