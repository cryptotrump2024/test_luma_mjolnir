import { NextRequest, NextResponse } from "next/server"
import { StrategicDeals } from "@/lib/airtable"

export async function GET() {
  try {
    const records = await StrategicDeals.list()
    const deals = records.map((r) => ({
      id: r.id,
      strategicId: r.fields["Strategic ID"],
      projectName: r.fields["Project Name"],
      stage: r.fields["Stage"],
      raiseSizeUsd: r.fields["Raise Size USD"],
      allocationUsd: r.fields["Allocation Available USD"],
      structure: r.fields["Structure"],
      liquidityPath: r.fields["Liquidity Path"] ?? false,
      feeStructure: r.fields["Fee Structure"],
      deskHeadApproved: r.fields["Desk Head Approved"] ?? false,
      status: r.fields["Status"] ?? "ACTIVE",
      matchedInvestors: r.fields["Matched Investors"]?.split(",").map((s: string) => s.trim()).filter(Boolean) ?? [],
      notes: r.fields["Notes"],
    }))
    return NextResponse.json({ deals })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const idx = String(Math.floor(Math.random() * 9000) + 1000)
    const strategicId = `STRAT-${new Date().getFullYear()}-${idx}`
    const [record] = await StrategicDeals.create({
      "Strategic ID": strategicId,
      "Project Name": body.projectName,
      "Stage": body.stage || "SOURCING",
      "Raise Size USD": body.raiseSizeUsd ? Number(body.raiseSizeUsd) : undefined,
      "Allocation Available USD": body.allocationUsd ? Number(body.allocationUsd) : undefined,
      "Structure": body.structure,
      "Liquidity Path": body.liquidityPath === true || body.liquidityPath === "true",
      "Fee Structure": body.feeStructure,
      "Desk Head Approved": false,
      "Status": "ACTIVE",
      "Matched Investors": body.matchedInvestors,
      "Notes": body.notes,
    })
    return NextResponse.json({ id: record.id, strategicId }, { status: 201 })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function PATCH(req: NextRequest) {
  try {
    const body = await req.json()
    const { id, ...fields } = body
    await StrategicDeals.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}
