import { NextRequest, NextResponse } from "next/server"
import { Signals } from "@/lib/airtable"

// GET /api/signals - Fetch all signals with optional filters
export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const type = searchParams.get("type")
    const status = searchParams.get("status")
    const minStrength = searchParams.get("minStrength")

    const filters: string[] = []
    if (type && type !== "ALL") filters.push(`{Type} = "${type}"`)
    if (status) filters.push(`{Signal Status} = "${status}"`)
    if (minStrength) filters.push(`{Strength} >= ${minStrength}`)

    const formula =
      filters.length === 0 ? undefined :
      filters.length === 1 ? filters[0] :
      `AND(${filters.join(", ")})`

    const records = await Signals.list(formula)

    const signals = records.map((r) => ({
      id: r.id,
      airtableId: r.id,
      signalId: r.fields["Signal ID"],
      token: r.fields["Token"] ?? "",
      type: r.fields["Type"] ?? "",
      chain: r.fields["Chain"] ?? "",
      estimatedSizeUsd: r.fields["Estimated Size USD"] ?? 0,
      source: r.fields["Source"] ?? "",
      sourceUrl: r.fields["Source URL"] ?? null,
      strength: r.fields["Strength"] ?? 1,
      notes: r.fields["Notes"] ?? "",
      status: r.fields["Signal Status"] ?? "NEW",
      dateDetected: r.fields["Date Detected"] ?? r.createdTime,
      createdAt: r.createdTime,
    }))

    return NextResponse.json({
      signals,
      total: signals.length,
      priority: signals.filter((s) => s.strength >= 4).length,
    })
  } catch (error) {
    console.error("Signals GET error:", error)
    return NextResponse.json({ error: "Failed to fetch signals" }, { status: 500 })
  }
}

// POST /api/signals - Create a new signal
export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const { type, token, chain, estimatedSizeUsd, source, sourceUrl, strength, notes } = body

    if (!type || !token || !chain || !strength) {
      return NextResponse.json(
        { error: "Missing required fields: type, token, chain, strength" },
        { status: 400 }
      )
    }

    const year = new Date().getFullYear()
    const num = Math.floor(Math.random() * 9999).toString().padStart(4, "0")

    const records = await Signals.create({
      "Signal ID": `SIG-${year}-${num}`,
      "Token": token,
      "Type": type,
      "Chain": chain,
      "Estimated Size USD": estimatedSizeUsd || undefined,
      "Source": source || "manual",
      "Source URL": sourceUrl || undefined,
      "Strength": strength,
      "Notes": notes || undefined,
      "Signal Status": "NEW",
      "Date Detected": new Date().toISOString(),
    })

    const created = records[0]
    return NextResponse.json({
      id: created.id,
      airtableId: created.id,
      signalId: created.fields["Signal ID"],
      token: created.fields["Token"],
      type: created.fields["Type"],
      status: "NEW",
    }, { status: 201 })
  } catch (error) {
    console.error("Signals POST error:", error)
    return NextResponse.json({ error: "Failed to create signal" }, { status: 500 })
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json()
    const { id, status, notes } = body
    const fields: Record<string, unknown> = {}
    if (status) fields["Signal Status"] = status
    if (notes) fields["Notes"] = notes
    await Signals.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (error) {
    console.error("Signals PATCH error:", error)
    return NextResponse.json({ error: "Failed to update signal" }, { status: 500 })
  }
}
