"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { Handshake, CheckCircle2, Clock, AlertTriangle, Shield, RefreshCw } from "lucide-react"
import { formatCurrency, formatPercent, getDealTypeLabel, getDealStageLabel, parseEuCurrency, formatCurrencyInput } from "@/lib/utils"

const stageConfig: Record<string, { color: string; variant: "success" | "warning" | "danger" | "info" | "outline" }> = {
  NEGOTIATING: { color: "bg-blue-500", variant: "info" }, TERM_SHEET: { color: "bg-amber-500", variant: "warning" },
  SETTLEMENT: { color: "bg-purple-500", variant: "warning" }, COMPLETED: { color: "bg-orange-500", variant: "success" },
  FAILED: { color: "bg-red-500", variant: "danger" },
}
const stageFlow = ["NEGOTIATING", "TERM_SHEET", "SETTLEMENT", "COMPLETED"]

type Deal = {
  id: string; dealId: string; token: string; dealType: string; seller: string; buyer: string;
  blockSizeUsd: number; discountPct: number; feeStructure: string; feeAmountUsd: number;
  settlementMethod: string; settlementVenue: string; stage: string;
  kycVerified: boolean; custodyVerified: boolean; notes: string; dateOpened: string;
  daysInStage?: number;
}

const defaultForm = {
  token: "", dealType: "OTC_BLOCK", seller: "", buyer: "",
  blockSizeUsd: "", discountPct: "", feeStructure: "1.5%", feeAmountUsd: "",
  settlementMethod: "ESCROW", settlementVenue: "", notes: "",
}

export default function DealsPage() {
  const [deals, setDeals] = useState<Deal[]>([])
  const [stats, setStats] = useState({ total: 0, active: 0, completed: 0, totalFees: 0, totalVolume: 0 })
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/deals")
      const data = await res.json()
      setDeals(data.deals || [])
      setStats({ total: data.total, active: data.active, completed: data.completed, totalFees: data.totalFees, totalVolume: data.totalVolume })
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
      const res = await fetch("/api/deals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          blockSizeUsd: parseEuCurrency(form.blockSizeUsd),
          discountPct: form.discountPct ? parseEuCurrency(form.discountPct) : undefined,
          feeAmountUsd: form.feeAmountUsd ? parseEuCurrency(form.feeAmountUsd) : undefined,
        }),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false); setForm(defaultForm); load()
    } catch (e: unknown) { setError(String(e)) } finally { setSaving(false) }
  }

  async function advanceStage(deal: Deal) {
    const idx = stageFlow.indexOf(deal.stage)
    if (idx < stageFlow.length - 1) {
      await fetch("/api/deals", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: deal.id, stage: stageFlow[idx + 1] }),
      })
      load()
    }
  }

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Active Deals</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Deal execution tracking with settlement protocols</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => setOpen(true)}>
            <Handshake className="w-4 h-4 mr-2" />New Deal
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold">{stats.total}</p><p className="text-[11px] text-white/35">Total Deals</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold text-orange-400">{stats.completed}</p><p className="text-[11px] text-white/35">Completed</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold text-orange-400">{formatCurrency(stats.totalFees)}</p><p className="text-[11px] text-white/35">Fees Captured</p></CardContent></Card>
        <Card className="border-[#1e1e1e]"><CardContent className="p-4 text-center"><p className="text-2xl font-bold">{formatCurrency(stats.totalVolume)}</p><p className="text-[11px] text-white/35">Volume Routed</p></CardContent></Card>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading deals...</p>}

      <div className="space-y-4">
        {deals.map((deal) => {
          const config = stageConfig[deal.stage] || stageConfig.NEGOTIATING
          const stageIndex = stageFlow.indexOf(deal.stage)
          const canAdvance = stageIndex >= 0 && stageIndex < stageFlow.length - 1
          return (
            <Card key={deal.id} className={`border-[#1e1e1e] ${deal.stage === "SETTLEMENT" ? 'border-amber-500/10' : ''}`}>
              <CardContent className="p-5">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 flex-wrap">
                      <span className="text-lg font-bold">{deal.token}</span>
                      <Badge variant="outline" className="text-[10px] font-mono">{deal.dealId}</Badge>
                      <Badge variant={config.variant}>{getDealStageLabel(deal.stage)}</Badge>
                      <Badge variant="info" className="text-[10px]">{getDealTypeLabel(deal.dealType)}</Badge>
                    </div>
                    <div className="flex items-center gap-1 mt-4">
                      {stageFlow.map((s, i) => <div key={s} className={`h-1.5 flex-1 rounded-full ${i <= stageIndex ? config.color : 'bg-white/[0.06]'}`} />)}
                    </div>
                    <div className="flex justify-between mt-1">
                      {stageFlow.map(s => <span key={s} className="text-[9px] text-white/30">{getDealStageLabel(s)}</span>)}
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mt-4">
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Block Size</p><p className="text-sm font-semibold">{formatCurrency(deal.blockSizeUsd)}</p></div>
                      {deal.discountPct > 0 && <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Discount</p><p className="text-sm font-semibold">{formatPercent(deal.discountPct)}</p></div>}
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Fee</p><p className="text-sm font-semibold text-orange-400">{formatCurrency(deal.feeAmountUsd)}</p></div>
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Settlement</p><p className="text-sm font-semibold">{deal.settlementMethod?.replace(/_/g, " ")}</p></div>
                      <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Venue</p><p className="text-sm font-semibold">{deal.settlementVenue}</p></div>
                    </div>
                    <div className="flex items-center gap-4 mt-3">
                      <div className={`flex items-center gap-1.5 text-xs ${deal.kycVerified ? 'text-orange-400' : 'text-red-400'}`}>
                        {deal.kycVerified ? <CheckCircle2 className="w-3 h-3" /> : <AlertTriangle className="w-3 h-3" />}
                        KYC {deal.kycVerified ? 'Verified' : 'Pending'}
                      </div>
                      <div className={`flex items-center gap-1.5 text-xs ${deal.custodyVerified ? 'text-orange-400' : 'text-red-400'}`}>
                        {deal.custodyVerified ? <Shield className="w-3 h-3" /> : <AlertTriangle className="w-3 h-3" />}
                        Custody {deal.custodyVerified ? 'Verified' : 'Pending'}
                      </div>
                      {deal.daysInStage && deal.daysInStage > 0 && (
                        <div className={`flex items-center gap-1.5 text-[12px] ${deal.daysInStage > 5 ? 'text-red-400' : 'text-white/40'}`}>
                          <Clock className="w-3 h-3" />{deal.daysInStage}d in stage
                        </div>
                      )}
                      {canAdvance && (
                        <Button variant="outline" size="sm" className="text-[12px] ml-auto" onClick={() => advanceStage(deal)}>
                          Advance → {getDealStageLabel(stageFlow[stageIndex + 1])}
                        </Button>
                      )}
                    </div>
                    {deal.notes && <p className="text-[11px] text-white/35 mt-3 italic">{deal.notes}</p>}
                  </div>
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {!loading && deals.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <Handshake className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No deals yet. Create your first one.</p>
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="New Deal" description="Log a new OTC block trade or structured liquidation" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormGrid>
            <Field label="Token Symbol" required><Input value={form.token} onChange={e => set("token", e.target.value.toUpperCase())} placeholder="ETH" /></Field>
            <Field label="Deal Type">
              <Select value={form.dealType} onChange={e => set("dealType", e.target.value)}>
                <option value="OTC_BLOCK">OTC Block</option>
                <option value="STRUCTURED_LIQUIDATION">Structured Liquidation</option>
                <option value="TOKEN_LOAN">Token Loan</option>
                <option value="STRATEGIC_ALLOCATION">Strategic Allocation</option>
              </Select>
            </Field>
            <Field label="Seller" hint="Use alias if confidential"><Input value={form.seller} onChange={e => set("seller", e.target.value)} placeholder="[CONFIDENTIAL]" /></Field>
            <Field label="Buyer" hint="Use alias if confidential"><Input value={form.buyer} onChange={e => set("buyer", e.target.value)} placeholder="Institutional Buyer A" /></Field>
          </FormGrid>
          <FormGrid cols={3}>
            <Field label="Block Size (USD)" required><Input type="text" inputMode="numeric" value={form.blockSizeUsd} onChange={e => set("blockSizeUsd", e.target.value)} onBlur={() => set("blockSizeUsd", formatCurrencyInput(form.blockSizeUsd))} placeholder="5.000.000,00" /></Field>
            <Field label="Discount %" hint="e.g. 5 for 5%"><Input type="number" value={form.discountPct} onChange={e => set("discountPct", e.target.value)} placeholder="3" /></Field>
            <Field label="Fee Amount (USD)"><Input type="text" inputMode="numeric" value={form.feeAmountUsd} onChange={e => set("feeAmountUsd", e.target.value)} onBlur={() => set("feeAmountUsd", formatCurrencyInput(form.feeAmountUsd))} placeholder="75.000,00" /></Field>
          </FormGrid>
          <FormGrid>
            <Field label="Fee Structure"><Input value={form.feeStructure} onChange={e => set("feeStructure", e.target.value)} placeholder="1.5% of block" /></Field>
            <Field label="Settlement Method">
              <Select value={form.settlementMethod} onChange={e => set("settlementMethod", e.target.value)}>
                <option value="ESCROW">Escrow</option>
                <option value="EXCHANGE_INTERNAL">Exchange Internal</option>
                <option value="REGULATED_CUSTODIAN">Regulated Custodian</option>
              </Select>
            </Field>
            <Field label="Settlement Venue"><Input value={form.settlementVenue} onChange={e => set("settlementVenue", e.target.value)} placeholder="Fireblocks / Copper" /></Field>
          </FormGrid>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Any deal-specific context..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => setOpen(false)} loading={saving} submitLabel="Create Deal" />
        </form>
      </Modal>
    </div>
  )
}
