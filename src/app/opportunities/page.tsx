"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { Target, ArrowRight, AlertTriangle, CheckCircle2, Clock, RefreshCw } from "lucide-react"
import { formatCurrency, formatPercent, getScoreColor, getDealTypeLabel, parseEuCurrency, formatCurrencyInput } from "@/lib/utils"

const statusConfig: Record<string, { label: string; variant: "success" | "warning" | "danger" | "info" | "outline" }> = {
  QUALIFYING: { label: "Qualifying", variant: "info" }, PRE_CHECK: { label: "Pre-Check", variant: "warning" },
  STRUCTURING: { label: "Structuring", variant: "info" }, NEGOTIATING: { label: "Negotiating", variant: "success" },
  DEAD: { label: "Dead", variant: "danger" },
}
const stageFlow = ["QUALIFYING", "PRE_CHECK", "STRUCTURING", "NEGOTIATING"]

type Opportunity = {
  id: string; opportunityId: string; token: string; chain: string; sellerType: string;
  estimatedBlockSizeUsd: number; dailyVolumeUsd: number; blockToVolumePct: number;
  dealTypeRecommended: string; treasuryScore: number; liquidityScore: number;
  unlockPressureScore: number; demandScore: number; feasibilityScore: number;
  totalScore: number; counterpartyDemand: string; status: string; notes?: string;
}

const defaultForm = {
  token: "", chain: "ETHEREUM", sellerType: "VC_FUND", sellerName: "",
  estimatedBlockSizeUsd: "", dailyVolumeUsd: "",
  treasuryScore: "3", liquidityScore: "3", unlockPressureScore: "3",
  demandScore: "3", feasibilityScore: "3", notes: "",
}

export default function OpportunitiesPage() {
  const [opps, setOpps] = useState<Opportunity[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")
  const [advancing, setAdvancing] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/opportunities")
      const data = await res.json()
      setOpps(data.opportunities || [])
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!form.token.trim()) { setError("Token is required"); return }
    setSaving(true)
    try {
      const res = await fetch("/api/opportunities", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token: form.token, chain: form.chain, sellerType: form.sellerType, sellerName: form.sellerName,
          estimatedBlockSizeUsd: parseEuCurrency(form.estimatedBlockSizeUsd),
          dailyVolumeUsd: parseEuCurrency(form.dailyVolumeUsd),
          treasuryScore: Number(form.treasuryScore), liquidityScore: Number(form.liquidityScore),
          unlockPressureScore: Number(form.unlockPressureScore), demandScore: Number(form.demandScore),
          feasibilityScore: Number(form.feasibilityScore), notes: form.notes,
        }),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false); setForm(defaultForm); load()
    } catch (e: unknown) { setError(String(e)) } finally { setSaving(false) }
  }

  async function advance(opp: Opportunity) {
    const idx = stageFlow.indexOf(opp.status)
    if (idx < stageFlow.length - 1) {
      setAdvancing(opp.id)
      await fetch("/api/opportunities", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: opp.id, status: stageFlow[idx + 1] }),
      })
      setAdvancing(null)
      load()
    }
  }

  const highPriority = opps.filter(o => (o.totalScore || 0) >= 20)
  const confirmed = opps.filter(o => o.counterpartyDemand === "CONFIRMED")
  const pipeline = opps.reduce((sum, o) => sum + (o.estimatedBlockSizeUsd || 0), 0)

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Opportunities</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Qualified signals with scoring and counterparty demand checks</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => setOpen(true)}>
            <Target className="w-4 h-4 mr-2" />New Opportunity
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold">{opps.length}</p><p className="text-[11px] text-white/35">Total Active</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold text-orange-400">{highPriority.length}</p><p className="text-[11px] text-white/35">High Priority (20+)</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold text-amber-400">{confirmed.length}</p><p className="text-[11px] text-white/35">Demand Confirmed</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold">{formatCurrency(pipeline)}</p><p className="text-[11px] text-white/35">Total Pipeline Value</p></CardContent></Card>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading opportunities...</p>}

      <div className="space-y-4">
        {opps.map((opp) => {
          const config = statusConfig[opp.status] || statusConfig.QUALIFYING
          const isOverVol = (opp.blockToVolumePct || 0) > 30
          const canAdvance = stageFlow.indexOf(opp.status) < stageFlow.length - 1
          return (
            <Card key={opp.id} className="border-[#1e1e1e] hover:border-white/[0.1] transition-colors">
              <CardContent className="p-5">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 flex-wrap">
                      <span className="text-lg font-bold">{opp.token}</span>
                      <Badge variant="outline" className="text-[10px]">{opp.chain}</Badge>
                      <Badge variant={config.variant} className="text-[10px]">{config.label}</Badge>
                      <Badge variant="info" className="text-[10px]">{getDealTypeLabel(opp.dealTypeRecommended)}</Badge>
                      {opp.counterpartyDemand === "CONFIRMED" && <Badge variant="success" className="text-[10px]"><CheckCircle2 className="w-3 h-3 mr-1" />Demand Confirmed</Badge>}
                      {opp.counterpartyDemand === "PENDING" && <Badge variant="warning" className="text-[10px]"><Clock className="w-3 h-3 mr-1" />Demand Pending</Badge>}
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Block Size</p><p className="text-sm font-semibold">{formatCurrency(opp.estimatedBlockSizeUsd)}</p></div>
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Daily Volume</p><p className="text-sm font-semibold">{formatCurrency(opp.dailyVolumeUsd)}</p></div>
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Block/Volume %</p>
                        <p className={`text-sm font-semibold ${isOverVol ? 'text-red-400' : 'text-orange-400'}`}>
                          {formatPercent(opp.blockToVolumePct)}{isOverVol && <AlertTriangle className="w-3 h-3 inline ml-1" />}
                        </p>
                      </div>
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Seller</p><p className="text-sm font-semibold">{opp.sellerType?.replace(/_/g, " ")}</p></div>
                    </div>
                    {opp.notes && <p className="text-[11px] text-white/35 mt-3">{opp.notes}</p>}
                    <div className="grid grid-cols-3 sm:grid-cols-5 gap-2 mt-3">
                      {[
                        { label: "Treasury", value: opp.treasuryScore }, { label: "Liquidity", value: opp.liquidityScore },
                        { label: "Unlock", value: opp.unlockPressureScore }, { label: "Demand", value: opp.demandScore },
                        { label: "Feasibility", value: opp.feasibilityScore },
                      ].map(s => (
                        <div key={s.label} className="text-center">
                          <div className={`text-sm font-bold ${getScoreColor(s.value, 5)}`}>{s.value}/5</div>
                          <div className="text-[9px] text-white/30 uppercase tracking-[0.06em]">{s.label}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="ml-3 sm:ml-6 flex flex-col items-center shrink-0">
                    <div className={`w-16 h-16 rounded-sm flex flex-col items-center justify-center border ${opp.totalScore >= 20 ? 'bg-orange-500/8 ring-1 ring-orange-500/20' : opp.totalScore >= 15 ? 'bg-amber-500/12 ring-1 ring-amber-500/20' : 'bg-red-500/12 ring-1 ring-red-500/20'}`}>
                      <span className={`text-xl font-bold ${getScoreColor(opp.totalScore)}`}>{opp.totalScore}</span>
                      <span className="text-[8px] text-white/30">/25</span>
                    </div>
                    <span className="text-[9px] text-white/30 mt-1 uppercase tracking-[0.06em]">Score</span>
                    {canAdvance && (
                      <Button variant="outline" size="sm" className="mt-3 text-xs" disabled={advancing === opp.id} onClick={() => advance(opp)}>
                        <ArrowRight className="w-3 h-3 mr-1" />{advancing === opp.id ? "..." : "Advance"}
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {!loading && opps.length === 0 && (
        <div className="text-center py-12 text-muted-foreground"><Target className="w-8 h-8 mx-auto mb-2 opacity-50" /><p>No opportunities yet.</p></div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="New Opportunity" description="Manually log a qualified OTC block trade opportunity" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormGrid>
            <Field label="Token" required><Input value={form.token} onChange={e => set("token", e.target.value.toUpperCase())} placeholder="RENDER" /></Field>
            <Field label="Chain">
              <Select value={form.chain} onChange={e => set("chain", e.target.value)}>
                <option value="ETHEREUM">Ethereum</option><option value="SOLANA">Solana</option><option value="BASE">Base</option><option value="ARBITRUM">Arbitrum</option>
              </Select>
            </Field>
            <Field label="Seller Type">
              <Select value={form.sellerType} onChange={e => set("sellerType", e.target.value)}>
                <option value="VC_FUND">VC Fund</option><option value="DAO_TREASURY">DAO Treasury</option>
                <option value="PROJECT_TEAM">Project Team</option><option value="WHALE">Whale</option><option value="MARKET_MAKER">Market Maker</option>
              </Select>
            </Field>
            <Field label="Seller Name" hint="Use alias if confidential"><Input value={form.sellerName} onChange={e => set("sellerName", e.target.value)} placeholder="[CONFIDENTIAL]" /></Field>
          </FormGrid>
          <FormGrid>
            <Field label="Block Size (USD)" required><Input type="text" inputMode="numeric" value={form.estimatedBlockSizeUsd} onChange={e => set("estimatedBlockSizeUsd", e.target.value)} onBlur={() => set("estimatedBlockSizeUsd", formatCurrencyInput(form.estimatedBlockSizeUsd))} placeholder="8.000.000,00" /></Field>
            <Field label="Daily Volume (USD)"><Input type="text" inputMode="numeric" value={form.dailyVolumeUsd} onChange={e => set("dailyVolumeUsd", e.target.value)} onBlur={() => set("dailyVolumeUsd", formatCurrencyInput(form.dailyVolumeUsd))} placeholder="45.000.000,00" /></Field>
          </FormGrid>
          <div>
            <p className="text-[10px] font-medium text-white/35 uppercase tracking-[0.06em] mb-2">Opportunity Scoring (1–5 each)</p>
            <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
              {[
                { key: "treasuryScore", label: "Treasury" }, { key: "liquidityScore", label: "Liquidity" },
                { key: "unlockPressureScore", label: "Unlock" }, { key: "demandScore", label: "Demand" },
                { key: "feasibilityScore", label: "Feasibility" },
              ].map(({ key, label }) => (
                <Field key={key} label={label}>
                  <Select value={form[key as keyof typeof form]} onChange={e => set(key, e.target.value)}>
                    {[1,2,3,4,5].map(n => <option key={n} value={n}>{n}</option>)}
                  </Select>
                </Field>
              ))}
            </div>
            <p className="text-[11px] text-white/35 mt-2">
              Total score: <span className="font-bold text-orange-400">
                {["treasuryScore","liquidityScore","unlockPressureScore","demandScore","feasibilityScore"].reduce((s,k) => s + Number(form[k as keyof typeof form] || 0), 0)}/25
              </span>
            </p>
          </div>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Context from signal, seller details..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => setOpen(false)} loading={saving} submitLabel="Create Opportunity" />
        </form>
      </Modal>
    </div>
  )
}
