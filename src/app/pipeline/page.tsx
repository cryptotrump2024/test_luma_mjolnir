"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import {
  Activity,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  Target,
  Zap,
} from "lucide-react"
import { formatCurrency } from "@/lib/utils"
import { mockSignals, mockOpportunities, mockDeals, mockFunnelData } from "@/lib/mock-data"

function FunnelStage({ label, count, target, weeklyCount, color }: {
  label: string; count: number; target: number; weeklyCount: number; color: string
}) {
  const pct = (count / target) * 100
  const isHealthy = pct >= 70
  return (
    <div className="flex-1">
      <Card className={`border-[#1e1e1e] ${isHealthy ? "" : "border-amber-500/10"}`}>
        <CardContent className="p-4 text-center">
          <p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em] mb-1">{label}</p>
          <p className="text-3xl font-bold">{count}</p>
          <p className="text-[11px] text-white/35">/{target} target</p>
          <div className="mt-2 h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
            <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(pct, 100)}%` }} />
          </div>
          <p className="text-[12px] mt-2">
            <span className="font-mono font-medium">+{weeklyCount}</span>
            <span className="text-white/40"> this week</span>
          </p>
        </CardContent>
      </Card>
    </div>
  )
}

export default function PipelinePage() {
  const conversionRates = [
    { from: "Signal", to: "Qualified", rate: ((98/350)*100).toFixed(0), healthy: 34 },
    { from: "Qualified", to: "Negotiation", rate: ((52/98)*100).toFixed(0), healthy: 58 },
    { from: "Negotiation", to: "Execution", rate: ((22/52)*100).toFixed(0), healthy: 50 },
  ]

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Pipeline Overview</h1>
        <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">
          Deal funnel progression and conversion analytics
        </p>
      </div>

      {/* Funnel Visualization */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <FunnelStage label="Signals" count={350} target={350} weeklyCount={8} color="bg-blue-500" />
        <FunnelStage label="Qualified" count={98} target={120} weeklyCount={3} color="bg-purple-500" />
        <FunnelStage label="Negotiating" count={52} target={70} weeklyCount={2} color="bg-amber-500" />
        <FunnelStage label="Executed" count={22} target={35} weeklyCount={1} color="bg-orange-500" />
      </div>

      {/* Conversion Rates */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">Conversion Rates</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {conversionRates.map((cr) => {
              const isHealthy = parseInt(cr.rate) >= cr.healthy
              return (
                <div key={cr.from} className="text-center p-4 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a]">
                  <p className="text-[11px] text-white/35">{cr.from} → {cr.to}</p>
                  <p className={`text-3xl font-bold mt-1 ${isHealthy ? "text-orange-400" : "text-amber-400"}`}>{cr.rate}%</p>
                  <p className="text-[11px] text-white/35 mt-1">Target: {cr.healthy}%+</p>
                  <div className="flex items-center justify-center gap-1 mt-1">
                    {isHealthy ? (
                      <TrendingUp className="w-3 h-3 text-orange-400" />
                    ) : (
                      <TrendingDown className="w-3 h-3 text-amber-400" />
                    )}
                    <span className={`text-[12px] ${isHealthy ? "text-orange-400" : "text-amber-400"}`}>
                      {isHealthy ? "Healthy" : "Below Target"}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {/* Recent Activity */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold">Recent Pipeline Activity</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {[
              { time: "2h ago", event: "RENDER OTC Block moved to Settlement", type: "deal", token: "RENDER" },
              { time: "5h ago", event: "ONDO opportunity qualified — demand pre-check started", type: "opp", token: "ONDO" },
              { time: "1d ago", event: "FET treasury shortage signal scored 5/5 — Critical", type: "signal", token: "FET" },
              { time: "1d ago", event: "PYTH VC distribution detected — 4 Tier 1 VC wallets active", type: "signal", token: "PYTH" },
              { time: "2d ago", event: "SOL OTC Block completed — $10.5K fee captured", type: "deal", token: "SOL" },
              { time: "3d ago", event: "LINK Token Loan completed via Nexo — $240K fee captured", type: "deal", token: "LINK" },
            ].map((item, i) => (
              <div key={i} className="flex items-center gap-3 p-3 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a]">
                <div className={`w-2 h-2 rounded-full shrink-0 ${
                  item.type === "deal" ? "bg-orange-500" :
                  item.type === "opp" ? "bg-amber-500" : "bg-blue-500"
                }`} />
                <div className="flex-1">
                  <p className="text-sm">{item.event}</p>
                </div>
                <Badge variant="outline" className="text-[10px] font-mono shrink-0">{item.token}</Badge>
                <span className="text-[11px] text-white/35 shrink-0">{item.time}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
