import { NextRequest, NextResponse } from "next/server"
import { detectUpcomingUnlocks, getTokenData, getGlobalData } from "@/lib/cryptorank"
import { Signals } from "@/lib/airtable"

/**
 * GET /api/cryptorank
 *
 * Actions:
 *   global           — global market: fearGreed, btcDominance, totalMarketCap, altcoinIndex
 *   token-data       — full market data for one token by symbol (price, mcap, vol, unlock flags)
 *   upcoming-unlocks — scan coverage universe for tokens with hasNextUnlock=true
 *   scan-and-save    — same as upcoming-unlocks, but also writes new signals to Airtable
 *
 * API notes (Sandbox tier):
 *   - /v2/currencies list does NOT expose hasNextUnlock (always null in list)
 *   - /v2/currencies/{numericId} single endpoint DOES expose hasNextUnlock ✓
 *   - /v2/currencies/{slug} returns 400 — only numeric IDs work
 *   - Vesting detail sub-endpoint returns 403 on Sandbox
 *   - 400 daily credits; 1 credit per call
 */

export async function GET(request: NextRequest) {
  const action = request.nextUrl.searchParams.get("action") || "global"
  const symbol = request.nextUrl.searchParams.get("symbol") || ""
  const minMcap = Number(request.nextUrl.searchParams.get("minMcap") || "50000000")

  try {
    // ── Global market data ──────────────────────────────────────────────────
    if (action === "global") {
      const data = await getGlobalData()
      return NextResponse.json({
        ok: true,
        data: {
          fearGreed: data.fearGreed,
          fearGreedChange: data.fearGreedChange,
          totalMarketCapUsd: parseFloat((data.totalMarketCap || "0")),
          totalMarketCapChange: data.totalMarketCapChange,
          btcDominance: data.btcDominance,
          ethDominance: data.ethDominance,
          altcoinIndex: data.altcoinIndex,
          totalVolume24hUsd: parseFloat((data.totalVolume24h || "0")),
          activeCurrencies: data.activeCurrencies,
          allCurrencies: data.allCurrencies,
        },
      })
    }

    // ── Token market data ───────────────────────────────────────────────────
    if (action === "token-data") {
      if (!symbol) {
        return NextResponse.json({ error: "symbol parameter required" }, { status: 400 })
      }
      const data = await getTokenData(symbol.toUpperCase())
      if (!data) {
        return NextResponse.json({ error: `Token not found: ${symbol}` }, { status: 404 })
      }
      return NextResponse.json({ ok: true, data })
    }

    // ── Upcoming unlock signals (read-only, coverage universe) ──────────────
    if (action === "upcoming-unlocks") {
      const signals = await detectUpcomingUnlocks(minMcap)
      return NextResponse.json({
        ok: true,
        count: signals.length,
        signals,
      })
    }

    // ── Scan and write new signals to Airtable ──────────────────────────────
    if (action === "scan-and-save") {
      const signals = await detectUpcomingUnlocks(minMcap)

      const toSave = signals.filter(s => s.strength >= 2)
      const year = new Date().getFullYear()
      const saved: string[] = []
      const errors: string[] = []

      for (const signal of toSave) {
        try {
          const num = Math.floor(Math.random() * 9999).toString().padStart(4, "0")
          await Signals.create({
            "Signal ID": `SIG-${year}-${num}`,
            "Token": signal.token,
            "Type": signal.type,
            "Chain": "ETHEREUM",
            "Estimated Size USD": Math.round(signal.marketCap * 0.03),
            "Source": "cryptorank",
            "Source URL": signal.sourceUrl,
            "Strength": signal.strength,
            "Notes": signal.notes,
            "Signal Status": "NEW",
            "Date Detected": new Date().toISOString(),
          })
          saved.push(signal.token)
        } catch (e) {
          errors.push(`${signal.token}: ${String(e)}`)
        }
      }

      return NextResponse.json({
        ok: true,
        scanned: signals.length,
        saved: saved.length,
        savedTokens: saved,
        errors,
      })
    }

    return NextResponse.json({ error: `Unknown action: ${action}` }, { status: 400 })

  } catch (error) {
    console.error("CryptoRank API error:", error)
    return NextResponse.json({ error: String(error) }, { status: 500 })
  }
}
