import { NextRequest, NextResponse } from "next/server"
import { Opportunities } from "@/lib/airtable"

// Valid Airtable singleSelect values
const VALID_STATUS = ["QUALIFYING", "PRE_CHECK", "STRUCTURING", "NEGOTIATING", "DEAD"]
const VALID_DEMAND = ["PENDING", "CONFIRMED", "NO_DEMAND"]
const VALID_CHAIN = ["ETHEREUM", "SOLANA", "BASE", "ARBITRUM"]
const VALID_SELLER_TYPE = ["VC_FUND", "DAO_TREASURY", "PROJECT_TEAM", "WHALE", "MARKET_MAKER"]
const VALID_DEAL_TYPE = ["OTC_BLOCK", "TOKEN_LOAN", "STRUCTURED_LIQUIDATION", "STRATEGIC_ALLOCATION"]

function pickValid(value: string | undefined, valid: string[]): string | undefined {
  if (!value) return undefined
  return valid.includes(value) ? value : undefined
}

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const status = searchParams.get("status")
    const minScore = searchParams.get("minScore")

    const filters: string[] = []
    if (status) filters.push(`{Status} = "${status}"`)
    if (minScore) filters.push(`{Total Score} >= ${minScore}`)

    const formula =
      filters.length === 0 ? undefined :
      filters.length === 1 ? filters[0] :
      `AND(${filters.join(", ")})`

    const records = await Opportunities.list(formula)

    const opportunities = records.map((r) => ({
      id: r.id,
      airtableId: r.id,
      opportunityId: r.fields["Opportunity ID"],
      token: r.fields["Token"] ?? "",
      chain: r.fields["Chain"] ?? "",
      sellerType: r.fields["Seller Type"] ?? "",
      sellerName: r.fields["Seller Name"] ?? "[CONFIDENTIAL]",
      estimatedBlockSizeUsd: r.fields["Estimated Block Size USD"] ?? 0,
      dailyVolumeUsd: r.fields["Daily Volume USD"] ?? 0,
      blockToVolumePct: r.fields["Block to Volume Pct"] ?? 0,
      dealTypeRecommended: r.fields["Deal Type Recommended"] ?? "OTC_BLOCK",
      treasuryScore: r.fields["Treasury Score"] ?? 0,
      liquidityScore: r.fields["Liquidity Score"] ?? 0,
      unlockPressureScore: r.fields["Unlock Pressure Score"] ?? 0,
      demandScore: r.fields["Demand Score"] ?? 0,
      feasibilityScore: r.fields["Feasibility Score"] ?? 0,
      totalScore: r.fields["Total Score"] ?? 0,
      counterpartyDemand: r.fields["Counterparty Demand"] ?? "PENDING",
      status: r.fields["Status"] ?? "QUALIFYING",
      notes: r.fields["Notes"] ?? "",
      dateQualified: r.fields["Date Qualified"] ?? r.createdTime,
      createdAt: r.createdTime,
    }))

    return NextResponse.json({
      opportunities,
      total: opportunities.length,
      highPriority: opportunities.filter((o) => o.totalScore >= 20).length,
      totalPipelineValue: opportunities.reduce((sum, o) => sum + (o.estimatedBlockSizeUsd || 0), 0),
    })
  } catch (error) {
    console.error("Opportunities GET error:", error)
    return NextResponse.json({ error: "Failed to fetch opportunities" }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()

    const totalScore =
      (body.treasuryScore || 0) + (body.liquidityScore || 0) +
      (body.unlockPressureScore || 0) + (body.demandScore || 0) +
      (body.feasibilityScore || 0)

    const blockToVolumePct = body.dailyVolumeUsd && body.estimatedBlockSizeUsd
      ? body.estimatedBlockSizeUsd / body.dailyVolumeUsd : 0
    const dealTypeRecommended = blockToVolumePct > 0.3 ? "STRUCTURED_LIQUIDATION" : "OTC_BLOCK"

    const year = new Date().getFullYear()
    const num = Math.floor(Math.random() * 9999).toString().padStart(4, "0")

    const records = await Opportunities.create({
      "Opportunity ID": `OPP-${year}-${num}`,
      ...(body.token ? { "Token": body.token } : {}),
      ...(pickValid(body.chain, VALID_CHAIN) ? { "Chain": pickValid(body.chain, VALID_CHAIN) } : {}),
      ...(pickValid(body.sellerType, VALID_SELLER_TYPE) ? { "Seller Type": pickValid(body.sellerType, VALID_SELLER_TYPE) } : {}),
      ...(body.sellerName ? { "Seller Name": body.sellerName } : { "Seller Name": "[CONFIDENTIAL]" }),
      ...(body.estimatedBlockSizeUsd ? { "Estimated Block Size USD": Number(body.estimatedBlockSizeUsd) } : {}),
      ...(body.dailyVolumeUsd ? { "Daily Volume USD": Number(body.dailyVolumeUsd) } : {}),
      ...(blockToVolumePct ? { "Block to Volume Pct": blockToVolumePct } : {}),
      "Deal Type Recommended": pickValid(dealTypeRecommended, VALID_DEAL_TYPE) ?? "OTC_BLOCK",
      "Treasury Score": body.treasuryScore || 0,
      "Liquidity Score": body.liquidityScore || 0,
      "Unlock Pressure Score": body.unlockPressureScore || 0,
      "Demand Score": body.demandScore || 0,
      "Feasibility Score": body.feasibilityScore || 0,
      "Total Score": totalScore,
      "Status": totalScore >= 20 ? "PRE_CHECK" : "QUALIFYING",
      "Counterparty Demand": "PENDING",
      ...(body.notes ? { "Notes": body.notes } : {}),
      "Date Qualified": new Date().toISOString(),
    })

    const created = records[0]
    return NextResponse.json({
      id: created.id,
      airtableId: created.id,
      opportunityId: created.fields["Opportunity ID"],
      totalScore,
      dealTypeRecommended,
      status: created.fields["Status"],
    }, { status: 201 })
  } catch (error) {
    console.error("Opportunities POST error:", error)
    return NextResponse.json({ error: String(error) }, { status: 500 })
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json()
    const { id, status, counterpartyDemand, notes } = body
    const fields: Record<string, unknown> = {}
    if (pickValid(status, VALID_STATUS)) fields["Status"] = status
    if (pickValid(counterpartyDemand, VALID_DEMAND)) fields["Counterparty Demand"] = counterpartyDemand
    if (notes !== undefined) fields["Notes"] = notes
    await Opportunities.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (error) {
    console.error("Opportunities PATCH error:", error)
    return NextResponse.json({ error: "Failed to update opportunity" }, { status: 500 })
  }
}
