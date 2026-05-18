import { NextRequest, NextResponse } from "next/server"
import { Deals } from "@/lib/airtable"

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const stage = searchParams.get("stage")

    const formula = stage ? `{Stage} = "${stage}"` : undefined
    const records = await Deals.list(formula)

    const deals = records.map((r) => ({
      id: r.id,
      airtableId: r.id,
      dealId: r.fields["Deal ID"],
      token: r.fields["Token"] ?? "",
      dealType: r.fields["Deal Type"] ?? "",
      seller: r.fields["Seller"] ?? "[CONFIDENTIAL]",
      buyer: r.fields["Buyer"] ?? "[CONFIDENTIAL]",
      blockSizeUsd: r.fields["Block Size USD"] ?? 0,
      discountPct: r.fields["Discount Pct"] ?? 0,
      feeStructure: r.fields["Fee Structure"] ?? "",
      feeAmountUsd: r.fields["Fee Amount USD"] ?? 0,
      settlementMethod: r.fields["Settlement Method"] ?? "",
      settlementVenue: r.fields["Settlement Venue"] ?? "",
      stage: r.fields["Stage"] ?? "NEGOTIATING",
      kycVerified: r.fields["KYC Verified"] ?? false,
      custodyVerified: r.fields["Custody Verified"] ?? false,
      notes: r.fields["Notes"] ?? "",
      dateOpened: r.fields["Date Opened"] ?? r.createdTime,
      createdAt: r.createdTime,
    }))

    const completed = deals.filter((d) => d.stage === "COMPLETED")
    const active = deals.filter((d) => d.stage !== "COMPLETED" && d.stage !== "FAILED")

    return NextResponse.json({
      deals,
      total: deals.length,
      active: active.length,
      completed: completed.length,
      totalFees: completed.reduce((sum, d) => sum + d.feeAmountUsd, 0),
      totalVolume: completed.reduce((sum, d) => sum + d.blockSizeUsd, 0),
    })
  } catch (error) {
    console.error("Deals GET error:", error)
    return NextResponse.json({ error: "Failed to fetch deals" }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const year = new Date().getFullYear()
    const num = Math.floor(Math.random() * 9999).toString().padStart(4, "0")

    const records = await Deals.create({
      "Deal ID": `DEAL-${year}-${num}`,
      "Token": body.token,
      "Deal Type": body.dealType,
      "Seller": body.seller || "[CONFIDENTIAL]",
      "Buyer": body.buyer || "[CONFIDENTIAL]",
      "Block Size USD": body.blockSizeUsd,
      "Discount Pct": body.discountPct,
      "Fee Structure": body.feeStructure,
      "Fee Amount USD": body.feeAmountUsd,
      "Settlement Method": body.settlementMethod,
      "Settlement Venue": body.settlementVenue,
      "Stage": "NEGOTIATING",
      "KYC Verified": false,
      "Custody Verified": false,
      "Notes": body.notes || undefined,
      "Date Opened": new Date().toISOString(),
    })

    const created = records[0]
    return NextResponse.json({
      id: created.id,
      airtableId: created.id,
      dealId: created.fields["Deal ID"],
      stage: "NEGOTIATING",
    }, { status: 201 })
  } catch (error) {
    console.error("Deals POST error:", error)
    return NextResponse.json({ error: "Failed to create deal" }, { status: 500 })
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json()
    const { id, stage, kycVerified, custodyVerified, notes } = body
    const fields: Record<string, unknown> = {}
    if (stage) fields["Stage"] = stage
    if (kycVerified !== undefined) fields["KYC Verified"] = kycVerified
    if (custodyVerified !== undefined) fields["Custody Verified"] = custodyVerified
    if (notes) fields["Notes"] = notes
    await Deals.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (error) {
    console.error("Deals PATCH error:", error)
    return NextResponse.json({ error: "Failed to update deal" }, { status: 500 })
  }
}
