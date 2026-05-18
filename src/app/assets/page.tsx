"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Modal, Field, Input, Select, Textarea, FormGrid, FormActions } from "@/components/ui/modal"
import { Coins, TrendingUp, Building2, RefreshCw, Zap } from "lucide-react"
import { formatCurrency, formatPrice, parseEuCurrency, formatCurrencyInput } from "@/lib/utils"

type Asset = {
  id: string; symbol: string; name: string; chain: string; sector?: string;
  dailyVolumeUsd: number; marketCapUsd: number; price: number;
  exchangeCoverage: string[]; maxOtcBlock30Pct: number; activeMarketMakers: string[];
  nextUnlockDate?: string; nextUnlockSizeUsd?: number; notes?: string;
}

const defaultForm = {
  symbol: "", name: "", chain: "ETHEREUM", sector: "",
  dailyVolumeUsd: "", marketCapUsd: "", priceUsd: "",
  exchangeCoverage: "", activeMarketMakers: "",
  nextUnlockDate: "", nextUnlockSizeUsd: "", notes: "",
}

export default function AssetsPage() {
  const [assets, setAssets] = useState<Asset[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState(defaultForm)
  const [error, setError] = useState("")
  const [fetching, setFetching] = useState(false)
  const [fetchStatus, setFetchStatus] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/assets")
      const data = await res.json()
      setAssets(data.assets || [])
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  async function fetchFromCryptoRank() {
    if (!form.symbol.trim()) {
      setFetchStatus("Enter a token symbol first")
      return
    }
    setFetching(true)
    setFetchStatus("Fetching from CryptoRank...")
    try {
      const res = await fetch(`/api/cryptorank?action=token-data&symbol=${form.symbol.trim().toUpperCase()}`)
      const data = await res.json()

      if (!res.ok || !data.ok || !data.data) {
        setFetchStatus(data.error || "Token not found on CryptoRank")
        return
      }

      const token = data.data
      setForm(f => ({
        ...f,
        name: token.name || f.name,
        priceUsd: token.price ? formatCurrencyInput(token.price) : f.priceUsd,
        marketCapUsd: token.marketCap ? formatCurrencyInput(Math.round(token.marketCap)) : f.marketCapUsd,
        dailyVolumeUsd: token.volume24h ? formatCurrencyInput(Math.round(token.volume24h)) : f.dailyVolumeUsd,
      }))

      const hasUnlock = token.hasNextUnlock ? "Yes" : "No"
      setFetchStatus(`✓ Filled from CryptoRank — upcoming unlock: ${hasUnlock}`)
    } catch (e: unknown) {
      setFetchStatus(`Error: ${String(e)}`)
    } finally {
      setFetching(false)
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError("")
    if (!form.symbol.trim()) { setError("Symbol is required"); return }
    setSaving(true)
    try {
      const res = await fetch("/api/assets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          priceUsd: parseEuCurrency(form.priceUsd),
          marketCapUsd: parseEuCurrency(form.marketCapUsd),
          dailyVolumeUsd: parseEuCurrency(form.dailyVolumeUsd),
          nextUnlockSizeUsd: form.nextUnlockSizeUsd ? parseEuCurrency(form.nextUnlockSizeUsd) : undefined,
        }),
      })
      if (!res.ok) throw new Error(await res.text())
      setOpen(false); setForm(defaultForm); setFetchStatus(""); load()
    } catch (e: unknown) { setError(String(e)) } finally { setSaving(false) }
  }

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Assets</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Token intelligence for deal sizing and feasibility</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => { setOpen(true); setFetchStatus("") }}>
            <Coins className="w-4 h-4 mr-2" />Add Asset
          </Button>
        </div>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading assets...</p>}

      <div className="space-y-4">
        {assets.map((asset) => (
          <Card key={asset.id} className="border-[#1e1e1e] hover:border-white/[0.1] transition-colors">
            <CardContent className="p-5">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-lg font-bold">{asset.symbol}</span>
                    <span className="text-sm text-muted-foreground">{asset.name}</span>
                    <Badge variant="outline" className="text-[10px]">{asset.chain}</Badge>
                    {asset.sector && <Badge variant="secondary" className="text-[10px]">{asset.sector}</Badge>}
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mt-4">
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Price</p><p className="text-sm font-semibold">{formatPrice(asset.price)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Market Cap</p><p className="text-sm font-semibold">{formatCurrency(asset.marketCapUsd)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Daily Volume</p><p className="text-sm font-semibold">{formatCurrency(asset.dailyVolumeUsd)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Max OTC (30%)</p><p className="text-sm font-semibold text-orange-400">{formatCurrency(asset.maxOtcBlock30Pct)}</p></div>
                    <div><p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Next Unlock</p><p className="text-sm font-semibold">{asset.nextUnlockDate ? new Date(asset.nextUnlockDate).toLocaleDateString() : "N/A"}</p>{asset.nextUnlockSizeUsd && <p className="text-[10px] text-white/35">{formatCurrency(asset.nextUnlockSizeUsd)}</p>}</div>
                  </div>
                  <div className="flex items-center gap-4 mt-3">
                    {asset.exchangeCoverage?.length > 0 && <div className="flex items-center gap-1.5 text-[11px] text-white/35"><Building2 className="w-3 h-3" />Exchanges: {asset.exchangeCoverage.join(", ")}</div>}
                  </div>
                  {asset.activeMarketMakers?.length > 0 && <div className="flex items-center gap-1.5 mt-1 text-[11px] text-white/35"><TrendingUp className="w-3 h-3" />Market Makers: {asset.activeMarketMakers.join(", ")}</div>}
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {!loading && assets.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          <Coins className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No assets tracked yet. Add your first token.</p>
        </div>
      )}

      <Modal open={open} onClose={() => { setOpen(false); setFetchStatus("") }} title="Add Asset" description="Track a new token for deal sizing and unlock monitoring" size="lg">
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Symbol + CryptoRank fetch */}
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Field label="Symbol" required>
                <Input value={form.symbol} onChange={e => { set("symbol", e.target.value.toUpperCase()); setFetchStatus("") }} placeholder="RENDER" />
              </Field>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mb-0.5 border-violet-500/30 text-violet-400 hover:bg-violet-500/10 whitespace-nowrap"
              onClick={fetchFromCryptoRank}
              disabled={fetching}
            >
              <Zap className={`w-3 h-3 mr-1.5 ${fetching ? "animate-pulse" : ""}`} />
              {fetching ? "Fetching..." : "Fetch from CryptoRank"}
            </Button>
          </div>
          {fetchStatus && (
            <p className={`text-xs ${fetchStatus.startsWith("✓") ? "text-orange-400" : "text-amber-400"}`}>
              {fetchStatus}
            </p>
          )}

          <FormGrid>
            <Field label="Name"><Input value={form.name} onChange={e => set("name", e.target.value)} placeholder="Render Token" /></Field>
            <Field label="Chain">
              <Select value={form.chain} onChange={e => set("chain", e.target.value)}>
                <option value="ETHEREUM">Ethereum</option><option value="SOLANA">Solana</option>
                <option value="BASE">Base</option><option value="ARBITRUM">Arbitrum</option>
              </Select>
            </Field>
            <Field label="Sector"><Input value={form.sector} onChange={e => set("sector", e.target.value)} placeholder="AI / Infrastructure" /></Field>
          </FormGrid>
          <FormGrid cols={3}>
            <Field label="Price (USD)"><Input type="text" inputMode="numeric" value={form.priceUsd} onChange={e => set("priceUsd", e.target.value)} onBlur={() => set("priceUsd", formatCurrencyInput(form.priceUsd))} placeholder="5,20" /></Field>
            <Field label="Market Cap (USD)"><Input type="text" inputMode="numeric" value={form.marketCapUsd} onChange={e => set("marketCapUsd", e.target.value)} onBlur={() => set("marketCapUsd", formatCurrencyInput(form.marketCapUsd))} placeholder="2.000.000.000,00" /></Field>
            <Field label="Daily Volume (USD)"><Input type="text" inputMode="numeric" value={form.dailyVolumeUsd} onChange={e => set("dailyVolumeUsd", e.target.value)} onBlur={() => set("dailyVolumeUsd", formatCurrencyInput(form.dailyVolumeUsd))} placeholder="150.000.000,00" /></Field>
          </FormGrid>
          <FormGrid>
            <Field label="Exchange Coverage" hint="Comma-separated"><Input value={form.exchangeCoverage} onChange={e => set("exchangeCoverage", e.target.value)} placeholder="Binance, OKX, Bybit" /></Field>
            <Field label="Active Market Makers" hint="Comma-separated"><Input value={form.activeMarketMakers} onChange={e => set("activeMarketMakers", e.target.value)} placeholder="Wintermute, Jump" /></Field>
          </FormGrid>
          <FormGrid>
            <Field label="Next Unlock Date"><Input type="date" value={form.nextUnlockDate} onChange={e => set("nextUnlockDate", e.target.value)} /></Field>
            <Field label="Next Unlock Size (USD)"><Input type="text" inputMode="numeric" value={form.nextUnlockSizeUsd} onChange={e => set("nextUnlockSizeUsd", e.target.value)} onBlur={() => set("nextUnlockSizeUsd", formatCurrencyInput(form.nextUnlockSizeUsd))} placeholder="10.000.000,00" /></Field>
          </FormGrid>
          <Field label="Notes"><Textarea value={form.notes} onChange={e => set("notes", e.target.value)} placeholder="Any relevant context..." /></Field>
          {error && <p className="text-xs text-red-400">{error}</p>}
          <FormActions onCancel={() => { setOpen(false); setFetchStatus("") }} loading={saving} submitLabel="Add Asset" />
        </form>
      </Modal>
    </div>
  )
}
