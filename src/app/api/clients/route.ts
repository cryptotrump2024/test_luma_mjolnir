import { NextRequest, NextResponse } from "next/server"
import { Clients } from "@/lib/airtable"

export async function GET() {
  try {
    const records = await Clients.list()
    const clients = records.map((r) => ({
      id: r.id,
      clientId: r.fields["Client ID"],
      name: r.fields["Name"],
      type: r.fields["Type"],
      treasurySizeUsd: r.fields["Treasury Size USD"],
      stablecoinPct: r.fields["Stablecoin Pct"],
      nativeTokenPct: r.fields["Native Token Pct"],
      chain: r.fields["Chain"],
      sector: r.fields["Sector"],
      relationshipStatus: r.fields["Relationship Status"],
      contactName: r.fields["Contact Name"],
      dealsCompleted: r.fields["Deals Completed"] ?? 0,
      totalRevenueFromClient: r.fields["Total Revenue"] ?? 0,
      notes: r.fields["Notes"],
    }))
    return NextResponse.json({ clients })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const clientId = `CLIENT-${Date.now()}`
    const [record] = await Clients.create({
      "Client ID": clientId,
      "Name": body.name,
      "Type": body.type,
      "Treasury Size USD": body.treasurySizeUsd ? Number(body.treasurySizeUsd) : undefined,
      "Stablecoin Pct": body.stablecoinPct ? Number(body.stablecoinPct) : undefined,
      "Native Token Pct": body.nativeTokenPct ? Number(body.nativeTokenPct) : undefined,
      ...(body.chain ? { "Chain": body.chain } : {}),
      "Sector": body.sector,
      "Relationship Status": body.relationshipStatus || "PROSPECT",
      "Contact Name": body.contactName,
      "Deals Completed": 0,
      "Total Revenue": 0,
      "Notes": body.notes,
    })
    return NextResponse.json({ id: record.id, clientId }, { status: 201 })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function PATCH(req: NextRequest) {
  try {
    const body = await req.json()
    const { id, ...fields } = body
    await Clients.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}
