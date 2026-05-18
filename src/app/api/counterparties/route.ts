import { NextRequest, NextResponse } from "next/server"
import { Counterparties } from "@/lib/airtable"

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const tier = searchParams.get("tier")
    const type = searchParams.get("type")
    const token = searchParams.get("token")

    const filters: string[] = []
    if (tier) filters.push(`{Tier} = ${tier}`)
    if (type) filters.push(`{Type} = "${type}"`)
    if (token) filters.push(`FIND("${token.toUpperCase()}", {Preferred Tokens})`)

    const formula =
      filters.length === 0 ? undefined :
      filters.length === 1 ? filters[0] :
      `AND(${filters.join(", ")})`

    const records = await Counterparties.list(formula)

    const counterparties = records.map((r) => ({
      id: r.id,
      airtableId: r.id,
      counterpartyId: r.fields["Counterparty ID"],
      name: r.fields["Name"] ?? "",
      type: r.fields["Type"] ?? "",
      tier: r.fields["Tier"] ?? 2,
      preferredTokens: (r.fields["Preferred Tokens"] ?? "").split(",").map((t: string) => t.trim()).filter(Boolean),
      preferredChains: (r.fields["Preferred Chains"] ?? "").split(",").map((c: string) => c.trim()).filter(Boolean),
      preferredSectors: (r.fields["Preferred Sectors"] ?? "").split(",").map((s: string) => s.trim()).filter(Boolean),
      capacityUsd: r.fields["Capacity USD"] ?? 0,
      minBlockSizeUsd: r.fields["Min Block Size USD"] ?? 0,
      maxBlockSizeUsd: r.fields["Max Block Size USD"] ?? 0,
      liquidityCapacity: r.fields["Liquidity Capacity"] ?? 0,
      executionReliability: r.fields["Execution Reliability"] ?? 0,
      marketReputation: r.fields["Market Reputation"] ?? 0,
      tokenCoverage: r.fields["Token Coverage"] ?? 0,
      communicationSpeed: r.fields["Communication Speed"] ?? 0,
      totalScore: r.fields["Total Score"] ?? 0,
      contactName: r.fields["Contact Name"] ?? "",
      contactChannel: r.fields["Contact Channel"] ?? "TELEGRAM",
      relationshipWarmth: r.fields["Relationship Warmth"] ?? "COLD",
      notes: r.fields["Notes"] ?? "",
      createdAt: r.createdTime,
    }))

    return NextResponse.json({
      counterparties,
      total: counterparties.length,
      tier1: counterparties.filter((c) => c.tier === 1).length,
      tier2: counterparties.filter((c) => c.tier === 2).length,
    })
  } catch (error) {
    console.error("Counterparties GET error:", error)
    return NextResponse.json({ error: "Failed to fetch counterparties" }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()

    const records = await Counterparties.create({
      "Counterparty ID": `CP-${String(Date.now()).slice(-4)}`,
      "Name": body.name,
      "Type": body.type,
      "Tier": body.tier || 2,
      "Preferred Tokens": Array.isArray(body.preferredTokens) ? body.preferredTokens.join(", ") : body.preferredTokens,
      "Preferred Chains": Array.isArray(body.preferredChains) ? body.preferredChains.join(", ") : body.preferredChains,
      "Capacity USD": body.capacityUsd,
      "Min Block Size USD": body.minBlockSizeUsd,
      "Max Block Size USD": body.maxBlockSizeUsd,
      "Liquidity Capacity": body.liquidityCapacity || 0,
      "Execution Reliability": body.executionReliability || 0,
      "Market Reputation": body.marketReputation || 0,
      "Token Coverage": body.tokenCoverage || 0,
      "Communication Speed": body.communicationSpeed || 0,
      "Total Score": (body.liquidityCapacity || 0) + (body.executionReliability || 0) + (body.marketReputation || 0) + (body.tokenCoverage || 0) + (body.communicationSpeed || 0),
      "Contact Name": body.contactName,
      "Contact Channel": body.contactChannel || "TELEGRAM",
      "Relationship Warmth": "NEW",
      "Notes": body.notes,
    })

    const created = records[0]
    return NextResponse.json({ id: created.id, ...created.fields }, { status: 201 })
  } catch (error) {
    console.error("Counterparties POST error:", error)
    return NextResponse.json({ error: "Failed to create counterparty" }, { status: 500 })
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json()
    const { id, ...fields } = body
    await Counterparties.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (error) {
    console.error("Counterparties PATCH error:", error)
    return NextResponse.json({ error: "Failed to update counterparty" }, { status: 500 })
  }
}
