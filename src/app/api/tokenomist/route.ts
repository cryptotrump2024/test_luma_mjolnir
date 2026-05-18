import { NextRequest, NextResponse } from "next/server"
import {
  getTokenList,
  getUnlockEvents,
  getDailyEmission,
  detectUpcomingUnlocks,
  COVERAGE_TOKENS,
} from "@/lib/tokenomist"

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const action = searchParams.get("action") || "upcoming-unlocks"
    const tokenId = searchParams.get("tokenId")
    const days = parseInt(searchParams.get("days") || "30")

    switch (action) {
      case "token-list": {
        const tokens = await getTokenList()
        return NextResponse.json({ tokens, total: tokens.length })
      }

      case "unlock-events": {
        if (!tokenId) {
          return NextResponse.json({ error: "tokenId required" }, { status: 400 })
        }
        const start = searchParams.get("start") || undefined
        const end = searchParams.get("end") || undefined
        const events = await getUnlockEvents(tokenId, start, end)
        return NextResponse.json({ events, total: events.length })
      }

      case "daily-emission": {
        if (!tokenId) {
          return NextResponse.json({ error: "tokenId required" }, { status: 400 })
        }
        const start = searchParams.get("start") || undefined
        const end = searchParams.get("end") || undefined
        const emissions = await getDailyEmission(tokenId, start, end)
        return NextResponse.json({ emissions, total: emissions.length })
      }

      case "upcoming-unlocks": {
        const tokens = tokenId ? [tokenId] : COVERAGE_TOKENS
        const minValue = parseInt(searchParams.get("minValue") || "1000000")
        const signals = await detectUpcomingUnlocks(tokens, days, minValue)

        return NextResponse.json({
          signals,
          total: signals.length,
          priority: signals.filter((s) => s.strength >= 4).length,
          coverage: tokens.length,
          window: `${days} days`,
        })
      }

      default:
        return NextResponse.json(
          { error: `Unknown action: ${action}. Valid: token-list, unlock-events, daily-emission, upcoming-unlocks` },
          { status: 400 }
        )
    }
  } catch (error) {
    console.error("Tokenomist API error:", error)
    const message = error instanceof Error ? error.message : "Failed to fetch Tokenomist data"
    return NextResponse.json({ error: message }, { status: 500 })
  }
}
