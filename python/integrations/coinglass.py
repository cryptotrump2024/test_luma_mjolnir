"""
CoinGlass Integration - Derivatives Market Data
Fetches funding rates and open interest for detecting selling pressure.
API key required for full access.
"""
import requests
import os
from typing import Optional
from datetime import datetime

BASE_URL = "https://open-api.coinglass.com/public/v2"

def _get_headers() -> dict:
    api_key = os.environ.get("COINGLASS_API_KEY", "")
    return {"coinglassSecret": api_key} if api_key else {}

def get_funding_rates() -> list[dict]:
    """Fetch current funding rates across exchanges."""
    try:
        resp = requests.get(
            f"{BASE_URL}/funding",
            headers=_get_headers(),
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != "0":
            print(f"[CoinGlass] API error: {data.get('msg')}")
            return []

        results = []
        for item in data.get("data", []):
            symbol = item.get("symbol", "")
            avg_rate = item.get("uMarginList", [{}])[0].get("rate", 0) if item.get("uMarginList") else 0
            results.append({
                "symbol": symbol,
                "funding_rate": avg_rate,
                "is_negative": avg_rate < 0,
                "is_extreme_negative": avg_rate < -0.01,
                "signal_strength": 4 if avg_rate < -0.01 else (3 if avg_rate < -0.005 else 1),
                "notes": f"Funding rate {avg_rate:.4f}. {'Extreme selling pressure — OTC interception opportunity.' if avg_rate < -0.01 else 'Normal range.'}",
                "fetched_at": datetime.utcnow().isoformat(),
            })
        return sorted(results, key=lambda x: x["funding_rate"])
    except Exception as e:
        print(f"[CoinGlass] Error: {e}")
        return []

def detect_selling_pressure(coverage_symbols: list[str] = None) -> list[dict]:
    """Detect tokens with extreme negative funding rates in coverage universe."""
    rates = get_funding_rates()
    if coverage_symbols:
        rates = [r for r in rates if r["symbol"] in coverage_symbols]
    return [r for r in rates if r["is_extreme_negative"]]

if __name__ == "__main__":
    print("Checking funding rates for selling pressure signals...")
    signals = detect_selling_pressure(["RENDERUSDT", "FETUSDT", "ONDOUSDT", "ARBUSDT"])
    if signals:
        for s in signals:
            print(f"  [{s['signal_strength']}/5] {s['symbol']}: {s['funding_rate']:.4f} - {s['notes']}")
    else:
        print("  No extreme selling pressure detected.")
