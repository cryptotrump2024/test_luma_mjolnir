import { NextRequest, NextResponse } from "next/server"
import { Counterparties } from "@/lib/airtable"

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const { token, chain, blockSizeUsd } = body

    const records = await Counterparties.list()

    const matches = records
      .map((r) => {
        const preferredTokens = (r.fields["Preferred Tokens"] ?? "").split(",").map((t: string) => t.trim())
        const preferredChains = (r.fields["Preferred Chains"] ?? "").split(",").map((c: string) => c.trim())
        const minBlock = r.fields["Min Block Size USD"] ?? 0
        const maxBlock = r.fields["Max Block Size USD"] ?? Infinity
        const tier = r.fields["Tier"] ?? 2

        let score = 0
        const reasons: string[] = []

        if (token && preferredTokens.includes(token.toUpperCase())) {
          score += 30; reasons.push(`Covers ${token}`)
        }
        if (chain && preferredChains.includes(chain.toUpperCase())) {
          score += 20; reasons.push(`Active on ${chain}`)
        }
        if (blockSizeUsd && blockSizeUsd >= minBlock && blockSizeUsd <= maxBlock) {
          score += 25; reasons.push("Block size within range")
        }
        if (tier === 1) {
          score += 15; reasons.push("Tier 1 counterparty")
        }
        const warmth = r.fields["Relationship Warmth"] ?? "COLD"
        if (warmth === "HOT") score += 10
        else if (warmth === "WARM") score += 5

        return {
          id: r.id,
          airtableId: r.id,
          name: r.fields["Name"] ?? "",
          type: r.fields["Type"] ?? "",
          tier,
          totalScore: r.fields["Total Score"] ?? 0,
          matchScore: score,
          matchReasons: reasons,
          contactChannel: r.fields["Contact Channel"] ?? "TELEGRAM",
          relationshipWarmth: warmth,
          capacityUsd: r.fields["Capacity USD"] ?? 0,
        }
      })
      .filter((m) => m.matchScore > 0)
      .sort((a, b) => b.matchScore - a.matchScore)
      .slice(0, 5)

    return NextResponse.json({ matches, total: matches.length })
  } catch (error) {
    console.error("Match POST error:", error)
    return NextResponse.json({ error: "Failed to match counterparties" }, { status: 500 })
  }
}
