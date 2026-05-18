"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { Users, AlertTriangle, RefreshCw } from "lucide-react"
import { formatCurrency, formatPercent } from "@/lib/utils"

const statusConfig: Record<string, { variant: "success" | "warning" | "info" | "outline"; label: string }> = {
  PROSPECT: { variant: "outline", label: "Prospect" }, ENGAGED: { variant: "info", label: "Engaged" },
  ACTIVE_MANDATE: { variant: "success", label: "Active Mandate" }, CHURNED: { variant: "warning", label: "Churned" },
}
const typeLabels: Record<string, string> = {
  TOKEN_TREASURY: "Token Treasury", DAO: "DAO", VC_FUND: "VC Fund",
}

type Client = {
  id: string; name: string; type: string; treasurySizeUsd: number; stablecoinPct?: number;
  nativeTokenPct?: number; chain?: string; sector?: string; relationshipStatus: string;
  contactName?: string; dealsCompleted: number; totalRevenueFromClient: number; notes?: string;
}

const defaultForm = {
  name: "", type: "TOKEN_TREASURY", treasurySizeUsd: "", stablecoinPct: "",
  nativeTokenPct: "", chain: "", sector: "", relationshipStatus: "PROSPECT",
  contactName: "", notes: "",
}

export default function ClientsPage() {
  const [clients, setClients] = useState<Client[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/clients")
      const data = await res.json()
      setClients(data.clients || [])
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!form.name.trim()) { setError("Name is required"); return }
    setSaving(true)
    try {
      const res = await fetch("/api/clients", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false); setForm(defaultForm); load()
    } catch (e: unknown) { setError(String(e)) } finally { setSaving(false) }
  }

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Clients</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Token treasuries, DAOs, and VC funds</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => setOpen(true)}>
            <Users className="w-4 h-4 mr-2" />Add Client
          </Button>
        </div>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading clients...</p>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {clients.map((client) => {
          const config = statusConfig[client.relationshipStatus] || statusConfig.PROSPECT
          const lowStablecoins = (client.stablecoinPct || 0) < 10 && client.type !== "VC_FUND"
          return (
            <Card key={client.id} className={`border-[#1e1e1e] ${lowStablecoins ? 'border-amber-500/10' : ''}`}>
              <CardContent className="p-5">
                <div className="flex items-center gap-2 mb-3 flex-wrap">
                  <span className="text-base font-bold">{client.name}</span>
                  <Badge variant="outline" className="text-[10px]">{typeLabels[client.type] || client.type}</Badge>
                  <Badge variant={config.variant} className="text-[10px]">{config.label}</Badge>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Treasury Size</p><p className="text-sm font-semibold">{formatCurrency(client.treasurySizeUsd)}</p></div>
                  {client.stablecoinPct != null && (
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Stablecoin %</p>
                      <p className={`text-sm font-semibold flex items-center gap-1 ${lowStablecoins ? 'text-amber-400' : 'text-orange-400'}`}>
                        {formatPercent(client.stablecoinPct)}{lowStablecoins && <AlertTriangle className="w-3 h-3" />}
                      </p>
                    </div>
                  )}
                  <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Deals Done</p><p className="text-sm font-semibold">{client.dealsCompleted}</p></div>
                  <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Revenue</p><p className="text-sm font-semibold text-orange-400">{formatCurrency(client.totalRevenueFromClient)}</p></div>
                </div>
                {lowStablecoins && (
                  <div className="mt-3 p-2 rounded-lg bg-amber-500/10 border border-amber-500/10">
                    <p className="text-[12px] text-amber-400 flex items-center gap-1.5"><AlertTriangle className="w-3 h-3" />Treasury shortage signal: {formatPercent(client.nativeTokenPct)} native token concentration</p>
                  </div>
                )}
                {(client.chain || client.sector) && (
                  <div className="flex items-center gap-2 mt-3">
                    {client.chain && <Badge variant="secondary" className="text-[10px]">{client.chain}</Badge>}
                    {client.sector && <Badge variant="secondary" className="text-[10px]">{client.sector}</Badge>}
                  </div>
                )}
              </CardContent>
            </Card>
          )
        })}
      </div>

      {!loading && clients.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <Users className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No clients yet. Add your first one.</p>
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Add Client" description="Add a token treasury, DAO, or VC fund to your CRM" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormGrid>
            <Field label="Name" required><Input value={form.name} onChange={e => set("name", e.target.value)} placeholder="Aave Foundation" /></Field>
            <Field label="Type" required>
              <Select value={form.type} onChange={e => set("type", e.target.value)}>
                <option value="TOKEN_TREASURY">Token Treasury</option><option value="DAO">DAO</option><option value="VC_FUND">VC Fund</option>
              </Select>
            </Field>
            <Field label="Relationship Status">
              <Select value={form.relationshipStatus} onChange={e => set("relationshipStatus", e.target.value)}>
                <option value="PROSPECT">Prospect</option><option value="ENGAGED">Engaged</option>
                <option value="ACTIVE_MANDATE">Active Mandate</option><option value="CHURNED">Churned</option>
              </Select>
            </Field>
            <Field label="Contact Name"><Input value={form.contactName} onChange={e => set("contactName", e.target.value)} placeholder="Jane Doe" /></Field>
          </FormGrid>
          <FormGrid cols={3}>
            <Field label="Treasury Size (USD)"><Input type="number" value={form.treasurySizeUsd} onChange={e => set("treasurySizeUsd", e.target.value)} placeholder="50000000" /></Field>
            <Field label="Stablecoin %" hint="0-100"><Input type="number" value={form.stablecoinPct} onChange={e => set("stablecoinPct", e.target.value)} placeholder="30" /></Field>
            <Field label="Native Token %" hint="0-100"><Input type="number" value={form.nativeTokenPct} onChange={e => set("nativeTokenPct", e.target.value)} placeholder="60" /></Field>
          </FormGrid>
          <FormGrid>
            <Field label="Chain">
              <Select value={form.chain} onChange={e => set("chain", e.target.value)}>
                <option value="">— Select Chain —</option>
                <option value="ETHEREUM">Ethereum</option><option value="SOLANA">Solana</option><option value="BASE">Base</option><option value="ARBITRUM">Arbitrum</option>
              </Select>
            </Field>
            <Field label="Sector"><Input value={form.sector} onChange={e => set("sector", e.target.value)} placeholder="DeFi" /></Field>
          </FormGrid>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Context, relationship history..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => setOpen(false)} loading={saving} submitLabel="Add Client" />
        </form>
      </Modal>
    </div>
  )
}
