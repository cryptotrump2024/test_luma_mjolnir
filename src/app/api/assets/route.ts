import { NextRequest, NextResponse } from "next/server"
import { Assets } from "@/lib/airtable"

export async function GET() {
  try {
    const records = await Assets.list()
    const assets = records.map((r) => ({
      id: r.id,
      assetId: r.fields["Asset ID"],
      symbol: r.fields["Symbol"],
      name: r.fields["Name"],
      chain: r.fields["Chain"],
      sector: r.fields["Sector"],
      dailyVolumeUsd: r.fields["Daily Volume USD"],
      marketCapUsd: r.fields["Market Cap USD"],
      price: r.fields["Price USD"],
      exchangeCoverage: r.fields["Exchange Coverage"]?.split(",").map((s: string) => s.trim()).filter(Boolean) ?? [],
      maxOtcBlock30Pct: r.fields["Max OTC Block 30pct"],
      activeMarketMakers: r.fields["Active Market Makers"]?.split(",").map((s: string) => s.trim()).filter(Boolean) ?? [],
      nextUnlockDate: r.fields["Next Unlock Date"],
      nextUnlockSizeUsd: r.fields["Next Unlock Size USD"],
      notes: r.fields["Notes"],
    }))
    return NextResponse.json({ assets })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const assetId = `ASSET-${body.symbol?.toUpperCase() || Date.now()}`
    const dailyVol = body.dailyVolumeUsd ? Number(body.dailyVolumeUsd) : undefined
    const [record] = await Assets.create({
      "Asset ID": assetId,
      "Symbol": body.symbol?.toUpperCase(),
      "Name": body.name,
      "Chain": body.chain,
      "Sector": body.sector,
      "Daily Volume USD": dailyVol,
      "Market Cap USD": body.marketCapUsd ? Number(body.marketCapUsd) : undefined,
      "Price USD": body.priceUsd ? Number(body.priceUsd) : undefined,
      "Exchange Coverage": body.exchangeCoverage,
      "Max OTC Block 30pct": dailyVol ? dailyVol * 0.3 : undefined,
      "Active Market Makers": body.activeMarketMakers,
      "Next Unlock Date": body.nextUnlockDate || undefined,
      "Next Unlock Size USD": body.nextUnlockSizeUsd ? Number(body.nextUnlockSizeUsd) : undefined,
      "Notes": body.notes,
    })
    return NextResponse.json({ id: record.id, assetId }, { status: 201 })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function PATCH(req: NextRequest) {
  try {
    const body = await req.json()
    const { id, ...fields } = body
    await Assets.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}
