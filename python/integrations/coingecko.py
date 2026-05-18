"""
CoinGecko Integration - Token Market Data
Fetches price, volume, market cap for deal sizing and feasibility checks.
Free tier: 30 calls/min.
"""
import requests
from typing import Optional
from datetime import datetime

BASE_URL = "https://api.coingecko.com/api/v3"

COVERAGE_TOKENS = {
    "render-token": "RENDER",
    "fetch-ai": "FET",
    "ondo-finance": "ONDO",
    "arbitrum": "ARB",
    "pyth-network": "PYTH",
    "celestia": "TIA",
    "chainlink": "LINK",
    "solana": "SOL",
    "ethereum": "ETH",
    "gmx": "GMX",
    "ethena": "ENA",
}

def get_token_data(coin_id: str) -> Optional[dict]:
    """Fetch comprehensive market data for a token."""
    try:
        resp = requests.get(
            f"{BASE_URL}/coins/{coin_id}",
            params={
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        md = data.get("market_data", {})
        return {
            "id": coin_id,
            "symbol": data.get("symbol", "").upper(),
            "name": data.get("name", ""),
            "price_usd": md.get("current_price", {}).get("usd", 0),
            "market_cap_usd": md.get("market_cap", {}).get("usd", 0),
            "volume_24h_usd": md.get("total_volume", {}).get("usd", 0),
            "price_change_24h_pct": md.get("price_change_percentage_24h", 0),
            "price_change_7d_pct": md.get("price_change_percentage_7d", 0),
            "ath_usd": md.get("ath", {}).get("usd", 0),
            "ath_change_pct": md.get("ath_change_percentage", {}).get("usd", 0),
            "max_otc_block_30pct": (md.get("total_volume", {}).get("usd", 0) or 0) * 0.3,
            "fetched_at": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        print(f"[CoinGecko] Error fetching {coin_id}: {e}")
        return None

def get_coverage_universe() -> list[dict]:
    """Fetch market data for all tokens in Mjolnir's coverage universe."""
    results = []
    for coin_id, symbol in COVERAGE_TOKENS.items():
        data = get_token_data(coin_id)
        if data:
            results.append(data)
    return results

def check_otc_feasibility(coin_id: str, block_size_usd: float) -> dict:
    """
    Run the OTC feasibility check for a given block size.
    Key rule: block must be <= 30% of daily volume for standard OTC.
    """
    data = get_token_data(coin_id)
    if not data:
        return {"error": f"Could not fetch data for {coin_id}"}

    volume = data["volume_24h_usd"]
    max_otc = volume * 0.3
    block_to_volume_pct = (block_size_usd / volume * 100) if volume > 0 else 999

    return {
        "token": data["symbol"],
        "price_usd": data["price_usd"],
        "volume_24h_usd": volume,
        "block_size_usd": block_size_usd,
        "block_to_volume_pct": round(block_to_volume_pct, 1),
        "max_otc_block_30pct": max_otc,
        "feasible_otc": block_to_volume_pct <= 30,
        "recommended_type": "OTC_BLOCK" if block_to_volume_pct <= 30 else "STRUCTURED_LIQUIDATION",
        "notes": (
            f"Block is {block_to_volume_pct:.1f}% of daily volume. "
            + ("Standard OTC feasible." if block_to_volume_pct <= 30 else "Exceeds 30% threshold — route to structured liquidation.")
        ),
    }

if __name__ == "__main__":
    print("Fetching coverage universe market data...")
    tokens = get_coverage_universe()
    for t in tokens:
        print(f"  {t['symbol']}: ${t['price_usd']:.2f} | MCap: ${t['market_cap_usd']/1e6:.0f}M | Vol: ${t['volume_24h_usd']/1e6:.0f}M | Max OTC: ${t['max_otc_block_30pct']/1e6:.1f}M")
