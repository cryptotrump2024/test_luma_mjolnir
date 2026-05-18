import { NextRequest, NextResponse } from "next/server"
import { OutreachTable } from "@/lib/airtable"

export async function GET() {
  try {
    const records = await OutreachTable.list()
    const outreach = records.map((r) => ({
      id: r.id,
      outreachId: r.fields["Outreach ID"],
      date: r.fields["Date"],
      target: r.fields["Target"],
      targetType: r.fields["Target Type"],
      channel: r.fields["Channel"],
      context: r.fields["Context"],
      response: r.fields["Response"],
      followUpDate: r.fields["Follow Up Date"],
      notes: r.fields["Notes"],
    }))
    return NextResponse.json({ outreach })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const outreachId = `OUTREACH-${Date.now()}`
    const [record] = await OutreachTable.create({
      "Outreach ID": outreachId,
      "Date": body.date || new Date().toISOString().split("T")[0],
      "Target": body.target,
      "Target Type": body.targetType,
      "Channel": body.channel,
      "Context": body.context,
      "Response": body.response,
      "Follow Up Date": body.followUpDate || undefined,
      "Notes": body.notes,
    })
    return NextResponse.json({ id: record.id, outreachId }, { status: 201 })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}

export async function PATCH(req: NextRequest) {
  try {
    const body = await req.json()
    const { id, ...fields } = body
    await OutreachTable.update(id, fields)
    return NextResponse.json({ ok: true })
  } catch (e: unknown) {
    return NextResponse.json({ error: String(e) }, { status: 500 })
  }
}
