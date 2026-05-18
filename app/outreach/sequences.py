"""
Luma DealFlow — Email Sequence Templates (Spec §15)

9 email templates across 3 variants × 3 touches.
Each template uses {{variable}} syntax for runtime substitution.

Variants:
  - project : Web3 projects seeking capital
  - counterparty : Entities moving tokens
  - fund : Funds/buyers with mandates

Touches:
  - touch_1 (Day 0): Pattern interrupt + soft ask, 60-90 words
  - touch_2 (Day 3): Value-add, no ask, 40-70 words
  - touch_3 (Day 9): Direct ask with specificity, 50-80 words
"""

import logging
import re
from typing import Any, Dict, List, Optional

from app.core.formatting import format_usd

logger = logging.getLogger(__name__)


# ============================================================
# Sequence Templates
# ============================================================

SEQUENCES: Dict[str, Dict[str, Dict[str, str]]] = {
    # --------------------------------------------------------
    # PROJECT variant
    # --------------------------------------------------------
    "project": {
        "touch_1": {
            "subject": "on your {{round_stage}} round",
            "body": """{{first_name}},

Saw {{project_name}} closed {{last_round_size_usd_formatted}} from {{lead_investor_name}}.
Quick observation — {{specific_data_point}}.

We run a small capital solutions desk; have helped a few projects in your stage
with {{matched_pillar_phrase}}. Not a pitch — just curious whether that's
something you're actively thinking about.

Worth a 15 min call?

{{principal_name}}"""
        },
        "touch_2": {
            "subject": "{{project_name}} — quick thought",
            "body": """{{first_name}},

One thing we noticed helping {{reference_project}} with their {{matched_pillar_phrase}}
similar stage to you: {{value_insight}}.

Might be relevant given {{specific_data_point}}. Happy to share the playbook
if useful — no strings attached.

{{principal_name}}"""
        },
        "touch_3": {
            "subject": "re: {{round_stage}} — one specific intro",
            "body": """{{first_name}},

Last follow-up on this — we're sitting across a partner who specifically
wants exposure to {{sector_niche}} at {{project_name}}'s stage.

{{specific_data_point}} caught their attention. If capital solutions are
on your radar this quarter, I can make the intro directly.

Otherwise, all good — and good luck with the round.

{{principal_name}}"""
        },
    },

    # --------------------------------------------------------
    # COUNTERPARTY variant
    # --------------------------------------------------------
    "counterparty": {
        "touch_1": {
            "subject": "on your {{token_to_move}} position",
            "body": """{{first_name}},

Noticed {{entity_name}} holds a {{position_size_formatted}} position in {{token_to_move}}.
We've been matching similar-sized blocks with buyers at {{market_context}}.

Quick question: are you actively looking to move part of that position,
or is it more of a strategic hold right now?

If there's flexibility, I can share a recent comp from last week
— similar token, similar size — without naming names.

{{principal_name}}"""
        },
        "touch_2": {
            "subject": "{{token_to_move}} — liquidity context",
            "body": """{{first_name}},

Quick data point: {{token_to_move}}'s 30-day volume is running at {{volume_30d_formatted}},
with {{unlock_context}}. We've structured three transactions in this token
over the past 60 days — all below the ask on DEXs.

If you're weighing timing, the window looks {{liquidity_assessment}} from here.

Happy to share the execution playbook if helpful.

{{principal_name}}"""
        },
        "touch_3": {
            "subject": "re: {{token_to_move}} — one buyer, direct match",
            "body": """{{first_name}},

Final note on this — I have one buyer on our desk whose mandate
specifically includes {{token_to_move}} at your position size.

They're looking to deploy {{buyer_timeframe}}. If you're open to a
confidential conversation, I can set up a direct intro.

No pressure if the timing isn't right — just wanted to close the loop.

{{principal_name}}"""
        },
    },

    # --------------------------------------------------------
    # FUND variant
    # --------------------------------------------------------
    "fund": {
        "touch_1": {
            "subject": "on your {{fund_focus}} mandate",
            "body": """{{first_name}},

Saw {{fund_name}}'s focus on {{fund_focus}} — specifically your interest
in {{specific_mandate_detail}}.

We're seeing a cluster of {{sector_niche}} deals right now that match
that thesis: {{specific_data_point}}.

Curious — are you actively deploying into {{sector_niche}} this quarter,
or is your mandate more opportunistic at the moment?

{{principal_name}}"""
        },
        "touch_2": {
            "subject": "{{sector_niche}} — two live opportunities",
            "body": """{{first_name}},

Two things crossed our desk this week that fit your {{fund_focus}} mandate:

1. {{deal_1_summary}}
2. {{deal_2_summary}}

Both are at {{stage_context}} — not public yet. If either sounds interesting,
I can share non-identifiable summaries before we go deeper.

{{principal_name}}"""
        },
        "touch_3": {
            "subject": "re: {{fund_focus}} — one direct match",
            "body": """{{first_name}},

Last follow-up — one of the projects I mentioned is ready to engage.

{{specific_data_point}}. They align with your ticket size preference
and are looking to close {{closing_timeframe}}.

I can facilitate a direct intro to the {{contact_role}} if you're
open to a 20-minute call this week or next.

Otherwise, I'll keep you posted when the next fit comes across.

{{principal_name}}"""
        },
    },
}


# ============================================================
# Variable Lists (for validation and enrichment)
# ============================================================

SEQUENCE_VARIABLES: Dict[str, Dict[str, List[str]]] = {
    "project": {
        "touch_1": [
            "first_name", "project_name", "round_stage", "last_round_size_usd_formatted",
            "lead_investor_name", "specific_data_point", "matched_pillar_phrase", "principal_name",
        ],
        "touch_2": [
            "first_name", "project_name", "reference_project", "matched_pillar_phrase",
            "value_insight", "specific_data_point", "principal_name",
        ],
        "touch_3": [
            "first_name", "project_name", "round_stage", "sector_niche",
            "specific_data_point", "principal_name",
        ],
    },
    "counterparty": {
        "touch_1": [
            "first_name", "entity_name", "token_to_move", "position_size_formatted",
            "market_context", "principal_name",
        ],
        "touch_2": [
            "first_name", "token_to_move", "volume_30d_formatted", "unlock_context",
            "liquidity_assessment", "principal_name",
        ],
        "touch_3": [
            "first_name", "token_to_move", "position_size_formatted",
            "buyer_timeframe", "principal_name",
        ],
    },
    "fund": {
        "touch_1": [
            "first_name", "fund_name", "fund_focus", "specific_mandate_detail",
            "sector_niche", "specific_data_point", "principal_name",
        ],
        "touch_2": [
            "first_name", "sector_niche", "fund_focus",
            "deal_1_summary", "deal_2_summary", "stage_context", "principal_name",
        ],
        "touch_3": [
            "first_name", "fund_focus", "specific_data_point",
            "contact_role", "closing_timeframe", "principal_name",
        ],
    },
}

# ============================================================
# Rendering
# ============================================================


def get_sequence(variant: str, touch: int, **kwargs) -> Dict[str, str]:
    """
    Get a formatted email template with {{variables}} substituted.

    Args:
        variant: "project" | "counterparty" | "fund"
        touch:   1, 2, or 3
        **kwargs: Variable substitutions for the template.

    Returns:
        Dict with "subject" and "body" keys.

    Raises:
        ValueError: If variant/touch is invalid.
    """
    if variant not in SEQUENCES:
        raise ValueError(f"Unknown variant: {variant!r}. Use: project, counterparty, fund")
    if touch not in (1, 2, 3):
        raise ValueError(f"Touch must be 1, 2, or 3, got {touch}")

    touch_key = f"touch_{touch}"
    template = SEQUENCES[variant][touch_key]

    subject_template = template["subject"]
    body_template = template["body"]

    # Substitute all {{variable}} placeholders
    subject = _render_template(subject_template, kwargs)
    body = _render_template(body_template, kwargs)

    # Log any remaining unreplaced variables
    remaining = _find_unreplaced(subject + body)
    if remaining:
        logger.warning(f"Sequence {variant}/touch_{touch} has unreplaced variables: {remaining}")

    return {"subject": subject, "body": body}


def _render_template(template: str, variables: Dict[str, str]) -> str:
    """Replace {{key}} placeholders in a template string."""
    result = template
    for key, value in variables.items():
        placeholder = f"{{{{{key}}}}}"
        if placeholder in result:
            result = result.replace(placeholder, str(value) if value is not None else "")
    return result


def _find_unreplaced(text: str) -> List[str]:
    """Find any remaining {{variable}} placeholders in the text."""
    pattern = re.compile(r"\{\{([\w_]+)\}\}")
    return list(set(pattern.findall(text)))


def get_required_variables(variant: str, touch: int) -> List[str]:
    """Get the list of variable names required for a given variant/touch."""
    if variant not in SEQUENCE_VARIABLES:
        raise ValueError(f"Unknown variant: {variant!r}")
    touch_key = f"touch_{touch}"
    return SEQUENCE_VARIABLES[variant].get(touch_key, [])


def validate_sequence_params(variant: str, touch: int, **kwargs) -> List[str]:
    """
    Validate that all required variables are provided.
    Returns list of missing variable names (empty = all good).
    """
    required = set(get_required_variables(variant, touch))
    provided = set(kwargs.keys())
    return sorted(required - provided)


def get_all_sequences_for_variant(variant: str, **kwargs) -> Dict[str, Dict[str, str]]:
    """
    Get all 3 touches for a variant with variables substituted.

    Args:
        variant: "project" | "counterparty" | "fund"
        **kwargs: All variable substitutions needed across touches.

    Returns:
        Dict mapping "touch_1", "touch_2", "touch_3" to {"subject", "body"}.
    """
    return {
        "touch_1": get_sequence(variant, 1, **kwargs),
        "touch_2": get_sequence(variant, 2, **kwargs),
        "touch_3": get_sequence(variant, 3, **kwargs),
    }


# ============================================================
# Convenience: render from an opportunity record
# ============================================================

def render_from_opportunity(variant: str, opp: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    """
    Render all 3 touches for a variant using data from an opportunity record.
    This builds the variable kwargs from the opportunity's Airtable fields.
    """
    from app.core.config import get_settings
    settings = get_settings()

    fields = opp.get("fields", opp)
    principal = settings.principal_name

    if variant == "project":
        kwargs = _build_project_kwargs(fields, principal)
    elif variant == "counterparty":
        kwargs = _build_counterparty_kwargs(fields, principal)
    elif variant == "fund":
        kwargs = _build_fund_kwargs(fields, principal)
    else:
        raise ValueError(f"Unknown variant: {variant!r}")

    return get_all_sequences_for_variant(variant, **kwargs)


def _build_project_kwargs(fields: Dict[str, Any], principal: str) -> Dict[str, str]:
    """Build variable kwargs for project variant."""
    raise_size = fields.get("last_round_size_usd") or fields.get("raise_size_usd")
    raise_str = format_usd(raise_size) if raise_size else "a round"

    return {
        "first_name": fields.get("contact_name", "").split()[0] if fields.get("contact_name") else "there",
        "project_name": fields.get("project_name", "your project"),
        "round_stage": fields.get("round_stage", "recent"),
        "last_round_size_usd_formatted": raise_str,
        "lead_investor_name": fields.get("last_round_investor", "a strong lead"),
        "specific_data_point": fields.get("raw_summary", "the recent traction")[:80],
        "matched_pillar_phrase": _first_pillar_phrase(fields.get("pillar_tags", [])),
        "reference_project": "a project in your sector",  # Could be enriched
        "value_insight": fields.get("raw_summary", "their go-to-market approach")[:80],
        "sector_niche": fields.get("category", "Web3"),
        "principal_name": principal,
    }


def _build_counterparty_kwargs(fields: Dict[str, Any], principal: str) -> Dict[str, str]:
    """Build variable kwargs for counterparty variant."""
    position = fields.get("position_size_usd")
    position_str = format_usd(position) if position else "a significant"

    return {
        "first_name": fields.get("contact_name", "").split()[0] if fields.get("contact_name") else "there",
        "entity_name": fields.get("project_name", "your entity"),
        "token_to_move": fields.get("token_to_move", "this token"),
        "position_size_formatted": position_str,
        "market_context": fields.get("market_context", "current market levels"),
        "volume_30d_formatted": fields.get("volume_30d_formatted", "healthy levels"),
        "unlock_context": fields.get("unlock_context", "no major unlocks"),
        "liquidity_assessment": fields.get("liquidity_assessment", "favorable"),
        "buyer_timeframe": fields.get("buyer_timeframe", "in the next 30 days"),
        "principal_name": principal,
    }


def _build_fund_kwargs(fields: Dict[str, Any], principal: str) -> Dict[str, str]:
    """Build variable kwargs for fund variant."""
    return {
        "first_name": fields.get("contact_name", "").split()[0] if fields.get("contact_name") else "there",
        "fund_name": fields.get("project_name", "your fund"),
        "fund_focus": fields.get("mandate_summary", "Web3")[:60],
        "specific_mandate_detail": fields.get("mandate_detail", "early-stage protocols"),
        "sector_niche": fields.get("category", "Web3"),
        "specific_data_point": fields.get("raw_summary", "a compelling opportunity")[:80],
        "deal_1_summary": fields.get("deal_1_summary", "An early-stage DeFi protocol seeking primary capital"),
        "deal_2_summary": fields.get("deal_2_summary", "A liquid token looking for structured OTC execution"),
        "stage_context": fields.get("stage_context", "pre-public"),
        "contact_role": fields.get("contact_role", "founder"),
        "closing_timeframe": fields.get("closing_timeframe", "in Q1"),
        "principal_name": principal,
    }


def _first_pillar_phrase(pillar_tags: list) -> str:
    """Convert the first pillar tag to a human phrase."""
    if not pillar_tags:
        return "capital solutions"
    tag = str(pillar_tags[0]).lower()
    mapping = {
        "otc": "OTC block trades",
        "lending": "token-backed lending",
        "mm": "market making introductions",
        "liquidation": "structured liquidation",
        "primary": "primary capital formation",
        "secondaries": "secondaries placement",
    }
    return mapping.get(tag, "capital solutions")
