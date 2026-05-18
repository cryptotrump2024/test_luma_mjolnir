"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { BriefcaseBusiness, AlertTriangle, CheckCircle2, XCircle, RefreshCw } from "lucide-react"
import { formatCurrency } from "@/lib/utils"

const stageLabels: Record<string, string> = {
  SOURCING: "Sourcing", DUE_DILIGENCE: "Due Diligence",
  STRUCTURING: "Structuring", FUNDRAISING: "Fundraising", CLOSED: "Closed",
}

type StrategicDeal = {
  id: string; strategicId: string; projectName: string; stage: string;
  raiseSizeUsd: number; allocationUsd: number; structure: string;
  liquidityPath: boolean; matchedInvestors: string[]; feeStructure: string;
  deskHeadApproved: boolean; status: string; notes?: string;
}

const defaultForm = {
  projectName: "", stage: "SOURCING", raiseSizeUsd: "", allocationUsd: "",
  structure: "SAFT", liquidityPath: "true", feeStructure: "", matchedInvestors: "", notes: "",
}

export default function StrategicPage() {
  const [deals, setDeals] = useState<StrategicDeal[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/strategic-deals")
      const data = await res.json()
      setDeals(data.deals || [])
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!form.projectName.trim()) { setError("Project name is required"); return }
    setSaving(true)
    try {
      const res = await fetch("/api/strategic-deals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false); setForm(defaultForm); load()
    } catch (e: unknown) { setError(String(e)) } finally { setSaving(false) }
  }

  async function toggleApproval(deal: StrategicDeal) {
    await fetch("/api/strategic-deals", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: deal.id, "Desk Head Approved": !deal.deskHeadApproved }),
    })
    load()
  }

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Strategic Deals</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Desk 3 — Capital formation and advisory mandates (15% bandwidth cap)</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => setOpen(true)}>
            <BriefcaseBusiness className="w-4 h-4 mr-2" />New Strategic Deal
          </Button>
        </div>
      </div>

      {/* Desk 3 Rules */}
      <Card className="border-[#1e1e1e] border-purple-500/10">
        <CardContent className="p-4">
          <p className="text-[11px] font-semibold text-purple-400 uppercase tracking-[0.06em] mb-2">Desk 3 Engagement Rules</p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {[
              "Clear liquidity path exists post-investment",
              "Institutional demand is identifiable",
              "Desk has execution leverage (MM, lending, distribution)",
            ].map(rule => (
              <div key={rule} className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-orange-400 mt-0.5 shrink-0" />
                <p className="text-[11px] text-white/35">{rule}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {loading && <p className="text-sm text-muted-foreground">Loading strategic deals...</p>}

      <div className="space-y-4">
        {deals.map((deal) => (
          <Card key={deal.id} className="border-[#1e1e1e]">
            <CardContent className="p-5">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-lg font-bold">{deal.projectName}</span>
                    <Badge variant="outline" className="text-[10px] font-mono">{deal.strategicId}</Badge>
                    <Badge variant="info" className="text-[10px]">{stageLabels[deal.stage] || deal.stage}</Badge>
                    <Badge variant="secondary" className="text-[10px]">{deal.structure}</Badge>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Raise Size</p><p className="text-sm font-semibold">{formatCurrency(deal.raiseSizeUsd)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Allocation</p><p className="text-sm font-semibold">{formatCurrency(deal.allocationUsd)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Fee</p><p className="text-sm font-semibold text-orange-400">{deal.feeStructure}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Investors</p><p className="text-sm font-semibold">{deal.matchedInvestors.length > 0 ? deal.matchedInvestors.join(", ") : "None matched"}</p></div>
                  </div>
                  <div className="flex items-center gap-4 mt-3">
                    <div className={`flex items-center gap-1.5 text-xs ${deal.liquidityPath ? 'text-orange-400' : 'text-red-400'}`}>
                      {deal.liquidityPath ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                      Liquidity Path
                    </div>
                    <button
                      onClick={() => toggleApproval(deal)}
                      className={`flex items-center gap-1.5 text-xs cursor-pointer hover:underline ${deal.deskHeadApproved ? 'text-orange-400' : 'text-amber-400'}`}
                    >
                      {deal.deskHeadApproved ? <CheckCircle2 className="w-3 h-3" /> : <AlertTriangle className="w-3 h-3" />}
                      {deal.deskHeadApproved ? "Approved" : "Pending Approval — click to approve"}
                    </button>
                  </div>
                  {deal.notes && <p className="text-[11px] text-white/35 mt-2 italic">{deal.notes}</p>}
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {!loading && deals.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <BriefcaseBusiness className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No strategic deals yet.</p>
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="New Strategic Deal" description="Log a new capital formation or advisory mandate" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormGrid>
            <Field label="Project Name" required><Input value={form.projectName} onChange={e => set("projectName", e.target.value)} placeholder="Athena Protocol" /></Field>
            <Field label="Stage">
              <Select value={form.stage} onChange={e => set("stage", e.target.value)}>
                <option value="SOURCING">Sourcing</option><option value="DUE_DILIGENCE">Due Diligence</option>
                <option value="STRUCTURING">Structuring</option><option value="FUNDRAISING">Fundraising</option>
              </Select>
            </Field>
            <Field label="Structure">
              <Select value={form.structure} onChange={e => set("structure", e.target.value)}>
                <option value="SAFT">SAFT</option><option value="TOKEN">Token</option>
                <option value="EQUITY">Equity</option>
              </Select>
            </Field>
            <Field label="Liquidity Path">
              <Select value={form.liquidityPath} onChange={e => set("liquidityPath", e.target.value)}>
                <option value="true">Yes — confirmed</option><option value="false">No — unclear</option>
              </Select>
            </Field>
          </FormGrid>
          <FormGrid cols={3}>
            <Field label="Raise Size (USD)"><Input type="number" value={form.raiseSizeUsd} onChange={e => set("raiseSizeUsd", e.target.value)} placeholder="15000000" /></Field>
            <Field label="Allocation (USD)"><Input type="number" value={form.allocationUsd} onChange={e => set("allocationUsd", e.target.value)} placeholder="2000000" /></Field>
            <Field label="Fee Structure"><Input value={form.feeStructure} onChange={e => set("feeStructure", e.target.value)} placeholder="3% placement fee" /></Field>
          </FormGrid>
          <Field label="Matched Investors" hint="Comma-separated"><Input value={form.matchedInvestors} onChange={e => set("matchedInvestors", e.target.value)} placeholder="Fund Alpha, Fund Beta" /></Field>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Deal context, thesis, requirements..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => setOpen(false)} loading={saving} submitLabel="Create Strategic Deal" />
        </form>
      </Modal>
    </div>
  )
}
