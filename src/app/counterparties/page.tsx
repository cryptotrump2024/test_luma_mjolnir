"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { Building2, Star, RefreshCw } from "lucide-react"
import { formatCurrency, getScoreColor } from "@/lib/utils"

const typeLabels: Record<string, string> = {
  OTC_DESK: "OTC Desk", MARKET_MAKER: "Market Maker",
  CREDIT_PROVIDER: "Credit Provider", EXECUTION_FIRM: "Execution Firm", EXCHANGE: "Exchange",
}
const warmthConfig: Record<string, { variant: "success" | "warning" | "danger" | "outline"; label: string }> = {
  HOT: { variant: "success", label: "Hot" }, WARM: { variant: "warning", label: "Warm" },
  COLD: { variant: "danger", label: "Cold" }, NEW: { variant: "outline", label: "New" },
}

type Counterparty = {
  id: string; name: string; type: string; tier: number; preferredTokens: string[];
  capacityUsd: number; minBlockSizeUsd: number; maxBlockSizeUsd: number;
  liquidityCapacity: number; executionReliability: number; marketReputation: number;
  tokenCoverage: number; communicationSpeed: number; totalScore: number;
  contactChannel: string; relationshipWarmth: string; lastContacted?: string;
}

const defaultForm = {
  name: "", type: "OTC_DESK", tier: "1", preferredTokens: "", preferredChains: "",
  capacityUsd: "", minBlockSizeUsd: "", maxBlockSizeUsd: "",
  liquidityCapacity: "3", executionReliability: "3", marketReputation: "3",
  tokenCoverage: "3", communicationSpeed: "3",
  contactName: "", contactChannel: "TELEGRAM", relationshipWarmth: "NEW", notes: "",
}

export default function CounterpartiesPage() {
  const [counterparties, setCounterparties] = useState<Counterparty[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/counterparties")
      const data = await res.json()
      setCounterparties(data.counterparties || [])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!form.name.trim()) { setError("Name is required"); return }
    setSaving(true)
    try {
      const res = await fetch("/api/counterparties", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: form.name, type: form.type, tier: Number(form.tier),
          preferredTokens: form.preferredTokens, preferredChains: form.preferredChains,
          capacityUsd: form.capacityUsd, minBlockSizeUsd: form.minBlockSizeUsd,
          maxBlockSizeUsd: form.maxBlockSizeUsd,
          liquidityCapacity: Number(form.liquidityCapacity),
          executionReliability: Number(form.executionReliability),
          marketReputation: Number(form.marketReputation),
          tokenCoverage: Number(form.tokenCoverage),
          communicationSpeed: Number(form.communicationSpeed),
          contactName: form.contactName, contactChannel: form.contactChannel,
          relationshipWarmth: form.relationshipWarmth, notes: form.notes,
        }),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false)
      setForm(defaultForm)
      load()
    } catch (e: unknown) {
      setError(String(e))
    } finally {
      setSaving(false)
    }
  }

  const tier1 = counterparties.filter(c => c.tier === 1)
  const tier2 = counterparties.filter(c => c.tier !== 1)

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Counterparties</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Buy-side liquidity radar — OTC desks, market makers, credit providers</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => setOpen(true)}>
            <Building2 className="w-4 h-4 mr-2" />Add Counterparty
          </Button>
        </div>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading counterparties...</p>}

      {!loading && tier1.length > 0 && (
        <div>
          <h2 className="text-[12px] font-semibold text-white/35 uppercase tracking-[0.06em] mb-3 flex items-center gap-2">
            <Star className="w-4 h-4 text-orange-400" /> Tier 1 — Route High-Value Deals First
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {tier1.map((cp) => {
              const warmth = warmthConfig[cp.relationshipWarmth] || warmthConfig.NEW
              return (
                <Card key={cp.id} className="border-[#1e1e1e] hover:border-white/[0.1] transition-colors">
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-base font-bold">{cp.name}</span>
                          <Badge variant="outline" className="text-[10px]">{typeLabels[cp.type] || cp.type}</Badge>
                          <Badge variant={warmth.variant} className="text-[10px]">{warmth.label}</Badge>
                        </div>
                        <div className="flex flex-wrap gap-1 mt-2">
                          {cp.preferredTokens.map(t => <Badge key={t} variant="secondary" className="text-[10px]">{t}</Badge>)}
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2 mt-3">
                          <div><p className="text-[10px] text-white/35">Capacity</p><p className="text-[12px] font-semibold">{formatCurrency(cp.capacityUsd)}</p></div>
                          <div><p className="text-[10px] text-white/35">Block Range</p><p className="text-[12px] font-semibold">{formatCurrency(cp.minBlockSizeUsd)} – {formatCurrency(cp.maxBlockSizeUsd)}</p></div>
                          <div><p className="text-[10px] text-white/35">Channel</p><p className="text-[12px] font-semibold capitalize">{cp.contactChannel}</p></div>
                          <div><p className="text-[10px] text-white/35">Last Contact</p><p className="text-[12px] font-semibold">{cp.lastContacted ? new Date(cp.lastContacted).toLocaleDateString() : "Never"}</p></div>
                        </div>
                      </div>
                      <div className="flex flex-col items-center ml-4">
                        <div className={`w-14 h-14 rounded-sm flex flex-col items-center justify-center border ${cp.totalScore >= 21 ? 'bg-orange-500/8 ring-1 ring-orange-500/20' : cp.totalScore >= 16 ? 'bg-amber-500/12 ring-1 ring-amber-500/20' : 'bg-red-500/12 ring-1 ring-red-500/20'}`}>
                          <span className={`text-lg font-bold ${getScoreColor(cp.totalScore)}`}>{cp.totalScore}</span>
                          <span className="text-[8px] text-white/30">/25</span>
                        </div>
                        <span className="text-[9px] text-white/30 mt-1">OTC Score</span>
                      </div>
                    </div>
                    <div className="grid grid-cols-3 sm:grid-cols-5 gap-2 mt-3 pt-3 border-t border-white/[0.05]">
                      {[
                        { label: "Capacity", value: cp.liquidityCapacity }, { label: "Execution", value: cp.executionReliability },
                        { label: "Reputation", value: cp.marketReputation }, { label: "Coverage", value: cp.tokenCoverage },
                        { label: "Speed", value: cp.communicationSpeed },
                      ].map(s => (
                        <div key={s.label} className="text-center">
                          <div className={`text-[12px] font-bold ${getScoreColor(s.value, 5)}`}>{s.value}/5</div>
                          <div className="text-[8px] text-white/30">{s.label}</div>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </div>
      )}

      {!loading && tier2.length > 0 && (
        <div>
          <h2 className="text-[12px] font-semibold text-white/35 uppercase tracking-[0.06em] mb-3">Tier 2 — Standard Deals</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {tier2.map((cp) => {
              const warmth = warmthConfig[cp.relationshipWarmth] || warmthConfig.NEW
              return (
                <Card key={cp.id} className="border-[#1e1e1e]">
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-base font-bold">{cp.name}</span>
                          <Badge variant="outline" className="text-[10px]">{typeLabels[cp.type] || cp.type}</Badge>
                          <Badge variant={warmth.variant} className="text-[10px]">{warmth.label}</Badge>
                        </div>
                        <div className="flex flex-wrap gap-1 mt-2">
                          {cp.preferredTokens.map(t => <Badge key={t} variant="secondary" className="text-[10px]">{t}</Badge>)}
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 mt-2">
                          <p className="text-[10px] text-white/35">Capacity: {formatCurrency(cp.capacityUsd)}</p>
                          <p className="text-[10px] text-white/35">Score: <span className={`font-bold ${getScoreColor(cp.totalScore)}`}>{cp.totalScore}/25</span></p>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </div>
      )}

      {!loading && counterparties.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <Building2 className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No counterparties yet. Add your first one.</p>
        </div>
      )}

      {/* Modal */}
      <Modal open={open} onClose={() => setOpen(false)} title="Add Counterparty" description="Add a new OTC desk, market maker, or liquidity provider" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormGrid>
            <Field label="Name" required><Input value={form.name} onChange={e => set("name", e.target.value)} placeholder="Wintermute Trading" /></Field>
            <Field label="Type" required>
              <Select value={form.type} onChange={e => set("type", e.target.value)}>
                <option value="OTC_DESK">OTC Desk</option><option value="MARKET_MAKER">Market Maker</option>
                <option value="CREDIT_PROVIDER">Credit Provider</option><option value="EXECUTION_FIRM">Execution Firm</option>
                <option value="EXCHANGE">Exchange</option>
              </Select>
            </Field>
            <Field label="Tier">
              <Select value={form.tier} onChange={e => set("tier", e.target.value)}>
                <option value="1">Tier 1 — High Priority</option><option value="2">Tier 2 — Standard</option><option value="3">Tier 3 — Backup</option>
              </Select>
            </Field>
            <Field label="Relationship Warmth">
              <Select value={form.relationshipWarmth} onChange={e => set("relationshipWarmth", e.target.value)}>
                <option value="HOT">Hot</option><option value="WARM">Warm</option><option value="COLD">Cold</option><option value="NEW">New</option>
              </Select>
            </Field>
          </FormGrid>
          <FormGrid>
            <Field label="Preferred Tokens" hint="Comma-separated, e.g. ETH, SOL, RENDER"><Input value={form.preferredTokens} onChange={e => set("preferredTokens", e.target.value)} placeholder="ETH, SOL, ARB" /></Field>
            <Field label="Preferred Chains" hint="Comma-separated"><Input value={form.preferredChains} onChange={e => set("preferredChains", e.target.value)} placeholder="Ethereum, Solana" /></Field>
          </FormGrid>
          <FormGrid cols={3}>
            <Field label="Capacity (USD)"><Input type="number" value={form.capacityUsd} onChange={e => set("capacityUsd", e.target.value)} placeholder="500000000" /></Field>
            <Field label="Min Block (USD)"><Input type="number" value={form.minBlockSizeUsd} onChange={e => set("minBlockSizeUsd", e.target.value)} placeholder="1000000" /></Field>
            <Field label="Max Block (USD)"><Input type="number" value={form.maxBlockSizeUsd} onChange={e => set("maxBlockSizeUsd", e.target.value)} placeholder="50000000" /></Field>
          </FormGrid>
          <div>
            <p className="text-[10px] font-medium text-white/35 uppercase tracking-[0.06em] mb-2">Scoring (1–5 each)</p>
            <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
              {[
                { key: "liquidityCapacity", label: "Capacity" }, { key: "executionReliability", label: "Execution" },
                { key: "marketReputation", label: "Reputation" }, { key: "tokenCoverage", label: "Coverage" },
                { key: "communicationSpeed", label: "Speed" },
              ].map(({ key, label }) => (
                <Field key={key} label={label}>
                  <Select value={form[key as keyof typeof form]} onChange={e => set(key, e.target.value)}>
                    {[1,2,3,4,5].map(n => <option key={n} value={n}>{n}</option>)}
                  </Select>
                </Field>
              ))}
            </div>
          </div>
          <FormGrid>
            <Field label="Contact Name"><Input value={form.contactName} onChange={e => set("contactName", e.target.value)} placeholder="John Smith" /></Field>
            <Field label="Contact Channel">
              <Select value={form.contactChannel} onChange={e => set("contactChannel", e.target.value)}>
                <option value="TELEGRAM">Telegram</option><option value="SIGNAL">Signal</option>
                <option value="EMAIL">Email</option>
              </Select>
            </Field>
          </FormGrid>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Any additional context..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => setOpen(false)} loading={saving} submitLabel="Add Counterparty" />
        </form>
      </Modal>
    </div>
  )
}
