"""
Mjolnir Capital - Morning Intelligence Scanner
Orchestrates all API integrations for the daily signal sweep.
"""
import json
from datetime import datetime
from defillama import detect_runway_shortage, get_treasuries
from coingecko import get_coverage_universe, check_otc_feasibility
from coinglass import detect_selling_pressure
from tokenomist import run_tokenomist_scan

def run_morning_scan() -> dict:
    """
    Execute the full morning intelligence sweep.
    Sources checked in order per HEARTBEAT.md:
    1. DeFiLlama (treasury shortages)
    2. CoinGecko (market data refresh)
    3. CoinGlass (funding rates / selling pressure)
    """
    print(f"{'='*60}")
    print(f"MJOLNIR CAPITAL — DAILY INTELLIGENCE BRIEF")
    print(f"Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*60}")

    all_signals = []
    sources_checked = 0
    api_failures = 0

    # 0. Tokenomist — Token Unlocks & Emissions
    print("\n[0/4] Scanning Tokenomist token unlocks & emissions...")
    try:
        tokenomist_signals = run_tokenomist_scan()
        all_signals.extend(tokenomist_signals)
        sources_checked += 1
        print(f"  Found {len(tokenomist_signals)} unlock/emission signals")
    except Exception as e:
        api_failures += 1
        print(f"  FAILED: {e}")

    # 1. DeFiLlama — Treasury Shortages
    print("\n[1/4] Scanning DeFiLlama treasuries...")
    try:
        treasury_signals = detect_runway_shortage()
        all_signals.extend(treasury_signals)
        sources_checked += 1
        print(f"  Found {len(treasury_signals)} treasury shortage signals")
    except Exception as e:
        api_failures += 1
        print(f"  FAILED: {e}")

    # 2. CoinGecko — Market Data
    print("\n[2/4] Refreshing CoinGecko market data...")
    try:
        market_data = get_coverage_universe()
        sources_checked += 1
        print(f"  Updated {len(market_data)} tokens in coverage universe")
        for t in market_data:
            print(f"    {t['symbol']}: ${t['price_usd']:.2f} | Vol: ${t['volume_24h_usd']/1e6:.0f}M")
    except Exception as e:
        api_failures += 1
        print(f"  FAILED: {e}")

    # 3. CoinGlass — Funding Rates
    print("\n[3/4] Checking CoinGlass funding rates...")
    try:
        pressure_signals = detect_selling_pressure()
        all_signals.extend([
            {
                "type": "EXCHANGE_INFLOW",
                "protocol": s["symbol"].replace("USDT", ""),
                "strength": s["signal_strength"],
                "source": "coinglass",
                "notes": s["notes"],
                "detected_at": datetime.utcnow().isoformat(),
            }
            for s in pressure_signals
        ])
        sources_checked += 1
        print(f"  Found {len(pressure_signals)} selling pressure signals")
    except Exception as e:
        api_failures += 1
        print(f"  FAILED: {e}")

    # Summary
    priority_signals = [s for s in all_signals if s.get("strength", 0) >= 4]

    brief = {
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "signals_detected": len(all_signals),
        "signals_scoring_4_plus": len(priority_signals),
        "sources_checked": sources_checked,
        "api_failures": api_failures,
        "signals": all_signals,
        "priority_signals": priority_signals,
    }

    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"  Signals detected: {brief['signals_detected']}")
    print(f"  Priority (4+): {brief['signals_scoring_4_plus']}")
    print(f"  Sources checked: {brief['sources_checked']}/4")
    print(f"  API failures: {brief['api_failures']}")
    print(f"{'='*60}")

    if priority_signals:
        print("\nPRIORITY SIGNALS:")
        for s in priority_signals:
            print(f"  [{s['strength']}/5] {s.get('protocol', 'Unknown')} — {s.get('type', '')} — {s.get('notes', '')}")

    return brief

if __name__ == "__main__":
    brief = run_morning_scan()
    # Save brief to JSON
    filename = f"daily_brief_{brief['date']}.json"
    with open(filename, "w") as f:
        json.dump(brief, f, indent=2)
    print(f"\nBrief saved to {filename}")
