"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Zap, ArrowUpDown, ExternalLink, Clock, TrendingUp, AlertTriangle, CheckCircle2, XCircle, Eye, RefreshCw, Calendar } from "lucide-react"
import { formatCurrency, getSignalTypeLabel, getStrengthLabel } from "@/lib/utils"

const signalTypeColors: Record<string, string> = {
  TOKEN_UNLOCK: "bg-purple-500/20 text-purple-400 border-purple-500/30",
  VC_DISTRIBUTION: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  TREASURY_SHORTAGE: "bg-red-500/20 text-red-400 border-red-500/30",
  LISTING_PREP: "bg-cyan-500/20 text-cyan-400 border-cyan-500/30",
  EXCHANGE_INFLOW: "bg-orange-500/20 text-orange-400 border-orange-500/30",
  MM_ROTATION: "bg-yellow-500/20 text-yellow-400 border-yellow-500/30",
  CAPITAL_FORMATION: "bg-orange-500/20 text-orange-400 border-orange-500/30",
  GOVERNANCE_PROPOSAL: "bg-indigo-500/20 text-indigo-400 border-indigo-500/30",
  TOKEN_BUYBACK: "bg-teal-500/20 text-teal-400 border-teal-500/30",
  BRIDGE_ACTIVITY: "bg-pink-500/20 text-pink-400 border-pink-500/30",
  STABLECOIN_DEPEG: "bg-rose-500/20 text-rose-400 border-rose-500/30",
  REGULATORY_FILING: "bg-slate-500/20 text-slate-400 border-slate-500/30",
}

const statusIcons: Record<string, React.ElementType> = {
  NEW: Zap, QUALIFIED: CheckCircle2, CONVERTED: TrendingUp, STALE: Clock, NOISE: XCircle,
}
const statusVariants: Record<string, "success" | "warning" | "danger" | "info" | "secondary" | "outline"> = {
  NEW: "info", QUALIFIED: "success", CONVERTED: "success", STALE: "warning", NOISE: "outline",
}

type Signal = {
  id: string; signalId: string; token: string; chain: string; type: string; status: string;
  strength: number; estimatedSizeUsd: number; source: string; sourceUrl?: string;
  dateDetected: string; notes?: string;
}

type UnlockCandidate = {
  token: string; tokenName: string; key: string; strength: number;
  marketCap: number; volume24h: number; percentChange24h: number;
  hasVesting: boolean; sourceUrl: string; notes: string;
}

type ScanResult = {
  tokenomist: { status: "ok" | "error"; count?: number; error?: string };
  cryptorank: { status: "ok" | "error"; scanned?: number; saved?: number; savedTokens?: string[]; error?: string };
}

export default function SignalsPage() {
  const [signals, setSignals] = useState<Signal[]>([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [scanResult, setScanResult] = useState<ScanResult | null>(null)
  const [filter, setFilter] = useState("all")
  const [sortBy, setSortBy] = useState<"strength" | "date" | "size">("strength")
  const [actionId, setActionId] = useState<string | null>(null)
  const [unlockCandidates, setUnlockCandidates] = useState<UnlockCandidate[]>([])
  const [loadingCalendar, setLoadingCalendar] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/signals")
      const data = await res.json()
      setSignals(data.signals || [])
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  async function updateStatus(id: string, status: string) {
    setActionId(id)
    try {
      await fetch("/api/signals", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, status }),
      })
      setSignals(prev => prev.map(s => s.id === id ? { ...s, status } : s))
    } finally { setActionId(null) }
  }

  async function runScan() {
    setScanning(true)
    setScanResult(null)
    try {
      // Run both sources in parallel
      const [tokenomistRes, cryptorankRes] = await Promise.allSettled([
        fetch("/api/tokenomist?action=upcoming-unlocks"),
        fetch("/api/cryptorank?action=scan-and-save&minMcap=50000000"),
      ])

      const result: ScanResult = {
        tokenomist: { status: "error", error: "Failed" },
        cryptorank: { status: "error", error: "Failed" },
      }

      if (tokenomistRes.status === "fulfilled" && tokenomistRes.value.ok) {
        const d = await tokenomistRes.value.json()
        result.tokenomist = { status: "ok", count: d.count || d.signals?.length || 0 }
      } else if (tokenomistRes.status === "rejected") {
        result.tokenomist = { status: "error", error: tokenomistRes.reason?.message }
      }

      if (cryptorankRes.status === "fulfilled") {
        const d = await cryptorankRes.value.json()
        if (d.ok) {
          result.cryptorank = { status: "ok", scanned: d.scanned, saved: d.saved, savedTokens: d.savedTokens }
        } else {
          result.cryptorank = { status: "error", error: d.error }
        }
      } else if (cryptorankRes.status === "rejected") {
        result.cryptorank = { status: "error", error: cryptorankRes.reason?.message }
      }

      setScanResult(result)
      await load()
    } finally { setScanning(false) }
  }

  async function loadUnlockCalendar() {
    setLoadingCalendar(true)
    try {
      const res = await fetch("/api/cryptorank?action=upcoming-unlocks&minMcap=50000000")
      const data = await res.json()
      if (data.ok && data.signals) {
        setUnlockCandidates(data.signals.slice(0, 20))
      }
    } finally { setLoadingCalendar(false) }
  }

  async function createSignalFromUnlock(candidate: UnlockCandidate) {
    await fetch("/api/signals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: candidate.token,
        type: "TOKEN_UNLOCK",
        chain: "ETHEREUM",
        estimatedSizeUsd: candidate.marketCap * 0.03,
        source: "cryptorank",
        sourceUrl: candidate.sourceUrl,
        strength: candidate.strength,
        notes: candidate.notes,
      }),
    })
    await load()
  }

  const filtered = signals
    .filter(s => filter === "all" || s.status === filter)
    .sort((a, b) => {
      if (sortBy === "strength") return b.strength - a.strength
      if (sortBy === "size") return (b.estimatedSizeUsd || 0) - (a.estimatedSizeUsd || 0)
      return new Date(b.dateDetected).getTime() - new Date(a.dateDetected).getTime()
    })

  const byType = signals.reduce((acc, s) => { acc[s.type] = (acc[s.type] || 0) + 1; return acc }, {} as Record<string, number>)

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Signal Detection</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Liquidity event intelligence across all data sources</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} />Refresh
          </Button>
          <Button variant="outline" size="sm" onClick={() => setSortBy(sortBy === "strength" ? "date" : sortBy === "date" ? "size" : "strength")}>
            <ArrowUpDown className="w-4 h-4 mr-2" />Sort: {sortBy === "strength" ? "Strength" : sortBy === "date" ? "Date" : "Size"}
          </Button>
          <Button size="sm" className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={runScan} disabled={scanning}>
            <Zap className={`w-4 h-4 mr-2 ${scanning ? "animate-pulse" : ""}`} />
            {scanning ? "Scanning..." : "Run Morning Scan"}
          </Button>
        </div>
      </div>

      {/* Scan result summary */}
      {scanResult && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Card className={`border ${scanResult.tokenomist.status === "ok" ? "border-orange-500/30 bg-orange-500/5" : "border-red-500/30 bg-red-500/5"}`}>
            <CardContent className="p-3 flex items-center gap-3">
              {scanResult.tokenomist.status === "ok"
                ? <CheckCircle2 className="w-4 h-4 text-orange-400 shrink-0" />
                : <XCircle className="w-4 h-4 text-red-400 shrink-0" />}
              <div>
                <p className="text-xs font-semibold">Tokenomist</p>
                <p className="text-[11px] text-muted-foreground">
                  {scanResult.tokenomist.status === "ok"
                    ? `${scanResult.tokenomist.count || 0} signals processed`
                    : scanResult.tokenomist.error || "Error"}
                </p>
              </div>
            </CardContent>
          </Card>
          <Card className={`border ${scanResult.cryptorank.status === "ok" ? "border-orange-500/30 bg-orange-500/5" : "border-red-500/30 bg-red-500/5"}`}>
            <CardContent className="p-3 flex items-center gap-3">
              {scanResult.cryptorank.status === "ok"
                ? <CheckCircle2 className="w-4 h-4 text-orange-400 shrink-0" />
                : <XCircle className="w-4 h-4 text-red-400 shrink-0" />}
              <div>
                <p className="text-xs font-semibold">CryptoRank</p>
                <p className="text-[11px] text-muted-foreground">
                  {scanResult.cryptorank.status === "ok"
                    ? `Scanned ${scanResult.cryptorank.scanned}, saved ${scanResult.cryptorank.saved} new signals`
                    : scanResult.cryptorank.error || "Error"}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Signal Type Overview */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
        {Object.entries(byType).map(([type, count]) => (
          <Card key={type} className="border-[#1e1e1e] cursor-pointer hover:border-white/[0.1] transition-colors" onClick={() => setFilter(type)}>
            <CardContent className="p-3 text-center">
              <p className="text-lg font-bold">{count}</p>
              <p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">{getSignalTypeLabel(type)}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Tabs */}
      <Tabs value={filter} onValueChange={setFilter}>
        <TabsList>
          <TabsTrigger value="all">All ({signals.length})</TabsTrigger>
          <TabsTrigger value="NEW">New ({signals.filter(s => s.status === "NEW").length})</TabsTrigger>
          <TabsTrigger value="QUALIFIED">Qualified ({signals.filter(s => s.status === "QUALIFIED").length})</TabsTrigger>
          <TabsTrigger value="STALE">Stale ({signals.filter(s => s.status === "STALE").length})</TabsTrigger>
        </TabsList>
      </Tabs>

      {loading && <p className="text-sm text-muted-foreground">Loading signals...</p>}

      <div className="space-y-3">
        {filtered.map((signal) => {
          const StatusIcon = statusIcons[signal.status] || Zap
          const isActing = actionId === signal.id
          return (
            <Card key={signal.id} className="border-[#1e1e1e] hover:border-white/[0.1] transition-colors">
              <CardContent className="p-4">
                <div className="flex items-start gap-4">
                  <div className={`flex flex-col items-center justify-center w-14 h-14 rounded-sm text-lg font-bold border shrink-0 ${
                    signal.strength >= 5 ? 'bg-red-500/12 text-red-400 ring-1 ring-red-500/20' :
                    signal.strength >= 4 ? 'bg-amber-500/12 text-amber-400 ring-1 ring-amber-500/20' :
                    signal.strength >= 3 ? 'bg-blue-500/12 text-blue-400 ring-1 ring-blue-500/20' :
                    'bg-white/[0.02] text-white/40 border border-white/[0.05]'
                  }`}>
                    {signal.strength}
                    <span className="text-[8px] uppercase tracking-wider">{getStrengthLabel(signal.strength)}</span>
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-base font-bold">{signal.token}</span>
                      <Badge variant="outline" className="text-[10px]">{signal.chain}</Badge>
                      <Badge className={`text-[10px] border ${signalTypeColors[signal.type] || ''}`}>{getSignalTypeLabel(signal.type)}</Badge>
                      <Badge variant={statusVariants[signal.status] || "outline"} className="text-[10px]">
                        <StatusIcon className="w-3 h-3 mr-1" />{signal.status}
                      </Badge>
                      {signal.source === "cryptorank" && (
                        <Badge variant="outline" className="text-[10px] border-violet-500/30 text-violet-400">CryptoRank</Badge>
                      )}
                      {signal.source === "tokenomist" && (
                        <Badge variant="outline" className="text-[10px] border-blue-500/30 text-blue-400">Tokenomist</Badge>
                      )}
                    </div>
                    {signal.notes && <p className="text-sm text-muted-foreground mt-2">{signal.notes}</p>}
                    <div className="flex items-center gap-4 mt-3 flex-wrap">
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <TrendingUp className="w-3 h-3" />Est. Size: <span className="font-semibold text-foreground">{formatCurrency(signal.estimatedSizeUsd)}</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <Eye className="w-3 h-3" />Source: <span className="font-semibold text-foreground">{signal.source}</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                        <Clock className="w-3 h-3" />{new Date(signal.dateDetected).toLocaleDateString()}
                      </div>
                      {signal.sourceUrl && (
                        <a href={signal.sourceUrl} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-xs text-orange-400 hover:text-orange-300">
                          <ExternalLink className="w-3 h-3" />Source Link
                        </a>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-col gap-2 shrink-0">
                    {signal.status === "NEW" && (
                      <Button variant="outline" size="sm" className="text-xs" disabled={isActing} onClick={() => updateStatus(signal.id, "QUALIFIED")}>
                        {isActing ? "..." : "Qualify"}
                      </Button>
                    )}
                    {signal.status !== "NOISE" && signal.status !== "CONVERTED" && (
                      <Button variant="ghost" size="sm" className="text-xs text-muted-foreground" disabled={isActing} onClick={() => updateStatus(signal.id, "NOISE")}>
                        Dismiss
                      </Button>
                    )}
                    {signal.status === "NOISE" && (
                      <Button variant="ghost" size="sm" className="text-xs text-muted-foreground" disabled={isActing} onClick={() => updateStatus(signal.id, "NEW")}>
                        Restore
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>
      {!loading && filtered.length === 0 && (
        <div className="text-center py-12 text-muted-foreground"><Zap className="w-8 h-8 mx-auto mb-2 opacity-50" /><p>No signals found.</p></div>
      )}

      {/* CryptoRank Unlock Calendar */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-base font-semibold flex items-center gap-2">
                <Calendar className="w-4 h-4 text-violet-400" />
                Unlock Watch — CryptoRank Universe
              </CardTitle>
              <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Tokens with upcoming unlock events (37,000+ coin universe)</p>
            </div>
            <Button variant="outline" size="sm" onClick={loadUnlockCalendar} disabled={loadingCalendar}>
              <RefreshCw className={`w-4 h-4 mr-2 ${loadingCalendar ? "animate-spin" : ""}`} />
              {loadingCalendar ? "Loading..." : "Load Calendar"}
            </Button>
          </div>
        </CardHeader>
        {unlockCandidates.length > 0 && (
          <CardContent className="space-y-2">
            {unlockCandidates.map((candidate) => (
              <div key={candidate.key} className="flex items-center gap-4 p-3 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a] hover:border-white/[0.1] transition-colors">
                <div className={`flex flex-col items-center justify-center w-10 h-10 rounded-lg text-sm font-bold border shrink-0 ${
                  candidate.strength >= 5 ? 'bg-red-500/12 text-red-400 ring-1 ring-red-500/20' :
                  candidate.strength >= 4 ? 'bg-amber-500/12 text-amber-400 ring-1 ring-amber-500/20' :
                  candidate.strength >= 3 ? 'bg-blue-500/12 text-blue-400 ring-1 ring-blue-500/20' :
                  'bg-white/[0.02] text-white/40 border border-white/[0.05]'
                }`}>
                  {candidate.strength}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-bold text-sm">{candidate.token}</span>
                    <span className="text-[11px] text-white/35">{candidate.tokenName}</span>
                    {candidate.hasVesting && <Badge variant="outline" className="text-[10px] border-violet-500/30 text-violet-400">Vesting</Badge>}
                  </div>
                  <div className="flex items-center gap-4 mt-1">
                    <span className="text-[11px] text-white/35">Mcap: <span className="text-white font-medium">{formatCurrency(candidate.marketCap)}</span></span>
                    <span className="text-[11px] text-white/35">24h Vol: <span className="text-white font-medium">{formatCurrency(candidate.volume24h)}</span></span>
                    <span className={`text-xs font-medium ${candidate.percentChange24h >= 0 ? 'text-orange-400' : 'text-red-400'}`}>
                      {candidate.percentChange24h >= 0 ? '+' : ''}{candidate.percentChange24h.toFixed(1).replace(".", ",")}%
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <a href={candidate.sourceUrl} target="_blank" rel="noopener noreferrer" className="text-[12px] text-violet-400 hover:text-violet-300 flex items-center gap-1">
                    <ExternalLink className="w-3 h-3" />View
                  </a>
                  <Button
                    variant="outline"
                    size="sm"
                    className="text-xs border-orange-500/30 text-orange-400 hover:bg-orange-500/8"
                    onClick={() => createSignalFromUnlock(candidate)}
                  >
                    + Signal
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        )}
        {!loadingCalendar && unlockCandidates.length === 0 && (
          <CardContent>
            <p className="text-[11px] text-white/35 text-center py-4">Click "Load Calendar" to fetch unlock candidates from CryptoRank</p>
          </CardContent>
        )}
      </Card>
    </div>
  )
}
