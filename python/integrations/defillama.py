"""
DeFiLlama Integration - Treasury Data
Fetches DAO treasury compositions to detect runway shortage signals.
Free API, no key required.
"""
import requests
from typing import Optional
from datetime import datetime

BASE_URL = "https://api.llama.fi"

def get_treasuries() -> list[dict]:
    """Fetch all protocol treasuries from DeFiLlama."""
    try:
        resp = requests.get(f"{BASE_URL}/treasuries", timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return [
            {
                "protocol": p.get("name", "Unknown"),
                "category": p.get("category", ""),
                "total_usd": p.get("tvl", 0),
                "stablecoin_pct": _calc_stablecoin_pct(p),
                "native_token_pct": 100 - _calc_stablecoin_pct(p),
                "chains": p.get("chains", []),
                "url": f"https://defillama.com/protocol/{p.get('slug', '')}",
                "fetched_at": datetime.utcnow().isoformat(),
            }
            for p in data
            if p.get("tvl", 0) > 0
        ]
    except Exception as e:
        print(f"[DeFiLlama] Error fetching treasuries: {e}")
        return []

def _calc_stablecoin_pct(protocol: dict) -> float:
    """Estimate stablecoin percentage of treasury."""
    total = protocol.get("tvl", 0)
    if total == 0:
        return 0
    stablecoins = protocol.get("stablecoins", 0)
    if stablecoins and total:
        return round((stablecoins / total) * 100, 1)
    return 0

def detect_runway_shortage(min_treasury_usd: float = 20_000_000, max_stablecoin_pct: float = 5.0) -> list[dict]:
    """
    Detect treasuries with >$20M but <5% stablecoins.
    These are runway shortage signals — the project has massive token reserves
    but near-zero operating capital.
    """
    treasuries = get_treasuries()
    signals = []
    for t in treasuries:
        if t["total_usd"] >= min_treasury_usd and t["stablecoin_pct"] <= max_stablecoin_pct:
            signals.append({
                "type": "TREASURY_SHORTAGE",
                "protocol": t["protocol"],
                "treasury_usd": t["total_usd"],
                "stablecoin_pct": t["stablecoin_pct"],
                "native_token_pct": t["native_token_pct"],
                "strength": 5 if t["stablecoin_pct"] < 3 else 4,
                "source": "defillama",
                "source_url": t["url"],
                "notes": f"Treasury ${t['total_usd']/1e6:.1f}M, only {t['stablecoin_pct']}% stablecoins. Runway critical.",
                "detected_at": datetime.utcnow().isoformat(),
            })
    return sorted(signals, key=lambda x: x["treasury_usd"], reverse=True)

def get_protocol_tvl(protocol_slug: str) -> Optional[dict]:
    """Fetch TVL data for a specific protocol."""
    try:
        resp = requests.get(f"{BASE_URL}/protocol/{protocol_slug}", timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[DeFiLlama] Error fetching {protocol_slug}: {e}")
        return None

if __name__ == "__main__":
    print("Scanning for treasury shortage signals...")
    signals = detect_runway_shortage()
    print(f"Found {len(signals)} signals:")
    for s in signals[:10]:
        print(f"  [{s['strength']}/5] {s['protocol']} - ${s['treasury_usd']/1e6:.1f}M treasury, {s['stablecoin_pct']}% stablecoins")
