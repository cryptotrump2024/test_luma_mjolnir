"""
Mjolnir Capital — Tokenomist.ai Integration
Token unlock schedules, daily emissions, allocations, fundraising data.
Primary source for TOKEN_UNLOCK and VC_DISTRIBUTION signal detection.

API Docs: https://docs.tokenomist.ai/api-documents/introduction
Base URL: https://api.tokenomist.ai
Auth: x-api-key header
Rate Limit: 60 requests/min
"""
import os
import requests
from datetime import datetime, timedelta, timezone
from typing import Optional

BASE_URL = "https://api.tokenomist.ai"
API_KEY = os.getenv("TOKENOMIST_API_KEY", "")

HEADERS = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json",
}

# ─── Coverage tokens we track (must match Mjolnir universe) ────────────────
COVERAGE_TOKENS = [
    "render-token", "fetch-ai", "ondo-finance", "pendle", "jupiter-exchange",
    "worldcoin", "celestia", "pyth-network", "arbitrum", "starknet",
    "optimism", "aptos", "sui", "sei-network", "injective-protocol",
    "dymension", "ethena", "jito-governance-token", "wormhole",
    "layerzero", "eigenlayer", "ether-fi", "renzo", "puffer-finance",
]


# ─── Core API methods ──────────────────────────────────────────────────────

def _get(endpoint: str, params: Optional[dict] = None) -> dict:
    """Make authenticated GET request to Tokenomist API."""
    url = f"{BASE_URL}{endpoint}"
    resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("status"):
        raise ValueError(f"Tokenomist API error: {data}")
    return data


def get_token_list() -> list[dict]:
    """
    GET /v4/token/list
    Returns all available tokens with supply metrics.
    Fields: id, name, symbol, listedMethod, circulatingSupply, marketCap,
            maxSupply, totalLockedAmount, unlockedAmount, hasFundraising,
            hasBurn, hasBuyback, websiteUrl
    """
    data = _get("/v4/token/list")
    return data.get("data", [])


def get_unlock_events(
    token_id: str,
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> list[dict]:
    """
    GET /v4/unlock/events
    Returns cliff unlock events with allocation breakdown.

    Response fields per event:
    - unlockDate: ISO timestamp
    - tokenName, tokenSymbol
    - cliffUnlocks.cliffAmount: number of tokens
    - cliffUnlocks.cliffValue: USD value
    - cliffUnlocks.valueToMarketCap: % of market cap
    - cliffUnlocks.allocationBreakdown[]: who's unlocking (Investors, Team, etc.)

    Standard: 1yr back + 2yr forward
    Elite: 2yr back + 3yr forward
    """
    params = {"tokenId": token_id}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    data = _get("/v4/unlock/events", params)
    return data.get("data", [])


def get_daily_emission(
    token_id: str,
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> list[dict]:
    """
    GET /v2/daily-emission
    Daily token inflation summarized regardless of unlock type.

    Response fields:
    - startDate, endDate
    - tokenName, tokenSymbol
    - unlockAmount: daily token emission
    - unlockValue: USD value
    - referencePrice
    - allocations[]: breakdown by allocation name
    - totalCumulativeUnlockedAmount
    """
    params = {"tokenId": token_id}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    data = _get("/v2/daily-emission", params)
    return data.get("data", [])


def get_allocations(token_id: str) -> dict:
    """
    GET /v2/allocations
    Detailed allocation breakdown per token.

    Response fields:
    - name, symbol, maxSupply
    - totalUnlockedAmount, totalLockedAmount
    - allocations[]:
        - allocationName (e.g., "Core Contributors")
        - allocationType (e.g., "Scheduled")
        - standardAllocationName (e.g., "Founder / Team")
        - allocationUnlockedAmount, allocationLockedAmount
        - allocationAmount
        - trackedAllocationPercentage
    """
    data = _get("/v2/allocations", {"tokenId": token_id})
    return data.get("data", {})


def get_fundraising(token_id: str) -> dict:
    """
    GET /v1/fundraising/token/{tokenId}
    VC funding rounds and investor participation.
    Standard plan and above.
    """
    data = _get(f"/v1/fundraising/token/{token_id}")
    return data.get("data", {})


def get_buyback(token_id: str) -> dict:
    """
    GET /v1/buyback/{tokenId}
    Token buyback events — when/how/why projects repurchase tokens.
    Elite plan only.
    """
    data = _get(f"/v1/buyback/{token_id}")
    return data.get("data", {})


def get_burn(token_id: str) -> dict:
    """
    GET /v1/burn/{tokenId}
    Token burn events — permanent removal from circulation.
    Elite plan only.
    """
    data = _get(f"/v1/burn/{token_id}")
    return data.get("data", {})


# ─── Signal Detection Helpers ──────────────────────────────────────────────

def detect_upcoming_unlocks(
    days_ahead: int = 30,
    min_value_usd: float = 1_000_000,
    min_mcap_pct: float = 1.0,
) -> list[dict]:
    """
    Scan coverage universe for significant upcoming token unlocks.

    Generates TOKEN_UNLOCK signals when:
    - Unlock value >= min_value_usd ($1M default)
    - Unlock as % of market cap >= min_mcap_pct (1% default)

    Strength scoring (1-5):
    - 5: Value >= $50M OR mcap% >= 10%
    - 4: Value >= $20M OR mcap% >= 5%
    - 3: Value >= $5M OR mcap% >= 2%
    - 2: Value >= $1M OR mcap% >= 1%
    - 1: Below thresholds but notable
    """
    now = datetime.now(timezone.utc)
    end_date = (now + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    start_date = now.strftime("%Y-%m-%d")

    signals = []

    for token_id in COVERAGE_TOKENS:
        try:
            events = get_unlock_events(token_id, start=start_date, end=end_date)

            for event in events:
                cliff = event.get("cliffUnlocks", {})
                value = cliff.get("cliffValue", 0)
                mcap_pct = cliff.get("valueToMarketCap", 0) * 100  # Convert to percentage
                amount = cliff.get("cliffAmount", 0)

                if value < min_value_usd and mcap_pct < min_mcap_pct:
                    continue

                # Score the signal
                if value >= 50_000_000 or mcap_pct >= 10:
                    strength = 5
                elif value >= 20_000_000 or mcap_pct >= 5:
                    strength = 4
                elif value >= 5_000_000 or mcap_pct >= 2:
                    strength = 3
                elif value >= 1_000_000 or mcap_pct >= 1:
                    strength = 2
                else:
                    strength = 1

                # Determine allocation type for signal enrichment
                breakdown = cliff.get("allocationBreakdown", [])
                allocation_names = [a.get("standardAllocationName", a.get("allocationName", "Unknown")) for a in breakdown]

                # Check if VC/investor unlock → use VC_DISTRIBUTION signal type
                is_vc = any(name in ["Private Investors", "Investors", "Seed", "Strategic"]
                           for name in allocation_names)
                signal_type = "VC_DISTRIBUTION" if is_vc else "TOKEN_UNLOCK"

                signals.append({
                    "type": signal_type,
                    "token": event.get("tokenSymbol", ""),
                    "token_name": event.get("tokenName", ""),
                    "token_id": token_id,
                    "unlock_date": event.get("unlockDate", ""),
                    "unlock_value_usd": round(value, 2),
                    "unlock_amount": round(amount, 2),
                    "mcap_pct": round(mcap_pct, 2),
                    "allocation_types": allocation_names,
                    "strength": strength,
                    "source": "tokenomist",
                    "source_url": f"https://tokenomist.ai/{token_id}",
                    "notes": (
                        f"{'VC/Investor' if is_vc else 'Team/Ecosystem'} unlock: "
                        f"${value/1e6:.1f}M ({mcap_pct:.1f}% of mcap) "
                        f"on {event.get('unlockDate', 'N/A')[:10]}. "
                        f"Allocations: {', '.join(allocation_names[:3])}"
                    ),
                    "detected_at": datetime.now(timezone.utc).isoformat(),
                })

        except Exception as e:
            print(f"  [tokenomist] Error scanning {token_id}: {e}")
            continue

    # Sort by strength descending, then by value
    signals.sort(key=lambda s: (-s["strength"], -s["unlock_value_usd"]))

    return signals


def detect_high_emission_tokens(
    days_ahead: int = 7,
    min_daily_emission_usd: float = 500_000,
) -> list[dict]:
    """
    Find tokens with high upcoming daily emissions.
    Useful for identifying selling pressure from continuous vesting.

    Returns EXCHANGE_INFLOW-type signals for tokens with heavy ongoing emission.
    """
    now = datetime.now(timezone.utc)
    start_date = now.strftime("%Y-%m-%d")
    end_date = (now + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    signals = []

    for token_id in COVERAGE_TOKENS:
        try:
            emissions = get_daily_emission(token_id, start=start_date, end=end_date)

            total_emission_usd = sum(e.get("unlockValue", 0) for e in emissions)
            avg_daily = total_emission_usd / max(len(emissions), 1)

            if avg_daily < min_daily_emission_usd:
                continue

            # Score
            if avg_daily >= 10_000_000:
                strength = 5
            elif avg_daily >= 5_000_000:
                strength = 4
            elif avg_daily >= 2_000_000:
                strength = 3
            elif avg_daily >= 500_000:
                strength = 2
            else:
                strength = 1

            token_symbol = emissions[0].get("tokenSymbol", "") if emissions else ""
            token_name = emissions[0].get("tokenName", "") if emissions else ""

            signals.append({
                "type": "TOKEN_UNLOCK",
                "subtype": "continuous_emission",
                "token": token_symbol,
                "token_name": token_name,
                "token_id": token_id,
                "avg_daily_emission_usd": round(avg_daily, 2),
                "total_7d_emission_usd": round(total_emission_usd, 2),
                "days_measured": len(emissions),
                "strength": strength,
                "source": "tokenomist",
                "source_url": f"https://tokenomist.ai/{token_id}",
                "notes": (
                    f"High continuous emission: ${avg_daily/1e6:.1f}M/day "
                    f"(${total_emission_usd/1e6:.1f}M next {len(emissions)} days)"
                ),
                "detected_at": datetime.now(timezone.utc).isoformat(),
            })

        except Exception as e:
            print(f"  [tokenomist] Emission scan error {token_id}: {e}")
            continue

    signals.sort(key=lambda s: (-s["strength"], -s["avg_daily_emission_usd"]))
    return signals


def get_vc_distribution_intel(token_id: str) -> dict:
    """
    Combine allocation + fundraising data to build a VC distribution picture.
    Useful for enriching VC_DISTRIBUTION signals with investor details.
    """
    result = {
        "token_id": token_id,
        "allocations": {},
        "fundraising_rounds": [],
        "locked_investor_tokens": 0,
        "total_investor_allocation_pct": 0,
    }

    try:
        alloc_data = get_allocations(token_id)
        investor_allocs = [
            a for a in alloc_data.get("allocations", [])
            if a.get("standardAllocationName") in [
                "Private Investors", "Investors", "Seed", "Strategic",
                "Public Sale", "Pre-sale"
            ]
        ]
        result["allocations"] = investor_allocs
        result["locked_investor_tokens"] = sum(
            a.get("allocationLockedAmount", 0) for a in investor_allocs
        )
        total_supply = alloc_data.get("maxSupply", 1)
        result["total_investor_allocation_pct"] = sum(
            a.get("trackedAllocationPercentage", 0) for a in investor_allocs
        )
    except Exception as e:
        print(f"  [tokenomist] Allocation error {token_id}: {e}")

    try:
        fundraising = get_fundraising(token_id)
        result["fundraising_rounds"] = fundraising.get("rounds", [])
    except Exception as e:
        print(f"  [tokenomist] Fundraising error {token_id}: {e}")

    return result


# ─── Scanner integration ───────────────────────────────────────────────────

def run_tokenomist_scan() -> list[dict]:
    """
    Full Tokenomist scan for the morning intelligence sweep.
    Called by scanner.py as part of the daily signal detection.

    Returns combined signals from:
    1. Upcoming cliff unlocks (30-day window)
    2. High continuous emission tokens (7-day window)
    """
    if not API_KEY:
        print("  [tokenomist] TOKENOMIST_API_KEY not set — skipping")
        return []

    print("  Scanning upcoming token unlocks (30d window)...")
    unlock_signals = detect_upcoming_unlocks(days_ahead=30)
    print(f"    Found {len(unlock_signals)} unlock signals")

    print("  Scanning high-emission tokens (7d window)...")
    emission_signals = detect_high_emission_tokens(days_ahead=7)
    print(f"    Found {len(emission_signals)} emission signals")

    all_signals = unlock_signals + emission_signals

    # Deduplicate by token + date
    seen = set()
    deduped = []
    for s in all_signals:
        key = f"{s['token']}_{s.get('unlock_date', '')[:10]}_{s['type']}"
        if key not in seen:
            seen.add(key)
            deduped.append(s)

    return deduped


# ─── CLI test ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not API_KEY:
        print("Set TOKENOMIST_API_KEY environment variable")
        print("Example: export TOKENOMIST_API_KEY=your_key_here")
        exit(1)

    print("Tokenomist.ai — Mjolnir Capital Integration Test")
    print("=" * 60)

    # Test token list
    print("\n[1] Fetching token list...")
    tokens = get_token_list()
    print(f"  Available tokens: {len(tokens)}")

    # Test unlock events for a single token
    print("\n[2] Fetching RENDER unlock events...")
    events = get_unlock_events("render-token")
    print(f"  Events found: {len(events)}")
    for e in events[:3]:
        cliff = e.get("cliffUnlocks", {})
        print(f"    {e.get('unlockDate', '')[:10]}: "
              f"${cliff.get('cliffValue', 0)/1e6:.1f}M "
              f"({cliff.get('valueToMarketCap', 0)*100:.1f}% mcap)")

    # Full scan
    print("\n[3] Running full scan...")
    signals = run_tokenomist_scan()
    print(f"\n  Total signals: {len(signals)}")
    for s in signals[:5]:
        print(f"  [{s['strength']}/5] {s['token']} — {s['type']} — {s['notes'][:80]}")
