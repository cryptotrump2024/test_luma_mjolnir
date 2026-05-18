"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { BarChart3, Target, TrendingUp, AlertTriangle, CheckCircle2 } from "lucide-react"
import { formatCurrency, formatPercent } from "@/lib/utils"
import { mockWeeklyMetrics, mockFunnelData, mockRevenueData } from "@/lib/mock-data"

function MetricRow({ label, current, target, unit }: { label: string; current: number; target: number; unit?: string }) {
  const pct = (current / target) * 100
  const status: "success" | "warning" | "danger" = pct >= 80 ? "success" : pct >= 50 ? "warning" : "danger"
  const colors = { success: "bg-orange-500", warning: "bg-amber-500", danger: "bg-red-500" }
  return (
    <div className="py-3 border-b border-white/[0.05] last:border-0 space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] font-medium">{label}</p>
        <div className="flex items-center gap-2">
          <span className="text-[13px] font-bold font-mono">{unit === "$" ? formatCurrency(current) : current}</span>
          <span className="text-[11px] text-white/35">/ {unit === "$" ? formatCurrency(target) : target}</span>
          <Badge variant={status} className="text-[10px]">{pct.toFixed(0)}%</Badge>
        </div>
      </div>
      <div className="h-2.5 rounded-full bg-white/[0.06] overflow-hidden">
        <div className={`h-full rounded-full ${colors[status]}`} style={{ width: `${Math.min(pct, 100)}%` }} />
      </div>
    </div>
  )
}

export default function ScorecardPage() {
  const annualRevTarget = 1300000
  const ytdRev = mockRevenueData.reduce((sum, m) => sum + m.revenue, 0)
  const ytdDeals = mockRevenueData.reduce((sum, m) => sum + m.deals, 0)
  const monthlyTarget = annualRevTarget / 12

  const funnelHealth = [
    { label: "Signal \u2192 Qualified", actual: 34, healthy: 34, warning: 20 },
    { label: "Qualified \u2192 Negotiation", actual: 58, healthy: 58, warning: 40 },
    { label: "Negotiation \u2192 Execution", actual: 50, healthy: 50, warning: 35 },
  ]

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">4DX Scorecard</h1>
        <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">Execution discipline — WIG: Route $100M in digital asset liquidity annually</p>
      </div>

      {/* WIG Progress */}
      <Card className="border-[#1e1e1e] border-orange-500/10 glow-green">
        <CardContent className="p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <p className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Wildly Important Goal</p>
              <p className="text-lg font-bold">Route $100M in Digital Asset Liquidity</p>
            </div>
            <div className="text-right">
              <p className="text-2xl font-bold text-orange-400">{formatCurrency(23500000)}</p>
              <p className="text-[11px] text-white/35">of $100M (23.5%)</p>
            </div>
          </div>
          <div className="h-4 rounded-full bg-white/[0.06] overflow-hidden">
            <div className="h-full rounded-full bg-orange-500" style={{ width: "23.5%" }} />
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Weekly Lead Measures */}
        <Card className="border-[#1e1e1e]">
          <CardHeader className="pb-2">
            <CardTitle className="text-base font-semibold">Weekly Lead Measures</CardTitle>
          </CardHeader>
          <CardContent>
            <MetricRow label="Signals Detected" current={mockWeeklyMetrics.signalsDetected} target={10} />
            <MetricRow label="Qualified Discussions" current={mockWeeklyMetrics.qualifiedDiscussions} target={5} />
            <MetricRow label="Outreach Messages" current={mockWeeklyMetrics.outreachMessages} target={10} />
          </CardContent>
        </Card>

        {/* Revenue Tracking */}
        <Card className="border-[#1e1e1e]">
          <CardHeader className="pb-2">
            <CardTitle className="text-base font-semibold">Revenue Tracking</CardTitle>
          </CardHeader>
          <CardContent>
            <MetricRow label="YTD Revenue" current={ytdRev} target={annualRevTarget} unit="$" />
            <MetricRow label="YTD Deals" current={ytdDeals} target={35} />
            <MetricRow label="Avg Monthly Rev" current={ytdRev / 4} target={monthlyTarget} unit="$" />
          </CardContent>
        </Card>
      </div>

      {/* Desk Bandwidth */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-semibold">Desk Bandwidth Allocation</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {[
              { name: "Desk 1: Liquidity Routing", target: 60, actual: mockWeeklyMetrics.desk1Pct, color: "bg-orange-500" },
              { name: "Desk 2: Market Infrastructure", target: 25, actual: mockWeeklyMetrics.desk2Pct, color: "bg-blue-500" },
              { name: "Desk 3: Strategic Allocation", target: 15, actual: mockWeeklyMetrics.desk3Pct, color: "bg-purple-500" },
            ].map((desk) => {
              const drift = Math.abs(desk.actual - desk.target) > 5
              return (
                <div key={desk.name} className="space-y-1.5">
                  <div className="flex justify-between text-sm">
                    <span className="font-medium">{desk.name}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] text-white/35">Target: {desk.target}%</span>
                      <span className={`font-mono font-bold ${drift ? 'text-amber-400' : 'text-white'}`}>
                        {desk.actual}%
                        {drift && <AlertTriangle className="w-3 h-3 inline ml-1" />}
                      </span>
                    </div>
                  </div>
                  <div className="h-3 rounded-full bg-white/[0.06] overflow-hidden relative">
                    <div className={`h-full rounded-full ${desk.color}`} style={{ width: `${desk.actual}%` }} />
                    <div className="absolute top-0 h-full w-0.5 bg-white/50" style={{ left: `${desk.target}%` }} />
                  </div>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {/* Funnel Conversion Rates */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-semibold">Funnel Conversion Health</CardTitle>
        </CardHeader>
        <CardContent>
          {funnelHealth.map((f) => {
            const status: "success" | "warning" | "danger" = f.actual >= f.healthy ? "success" : f.actual >= f.warning ? "warning" : "danger"
            return (
              <div key={f.label} className="flex flex-wrap items-center gap-2 sm:gap-4 py-3 border-b border-white/[0.05] last:border-0">
                <div className="text-sm font-medium">{f.label}</div>
                <div className="flex items-center gap-2 sm:gap-3 ml-auto">
                  <Badge variant={status}>{formatPercent(f.actual)}</Badge>
                  <span className="text-[10px] sm:text-[11px] text-white/35">Healthy: &ge;{f.healthy}% | Warning: &lt;{f.warning}%</span>
                </div>
              </div>
            )
          })}
        </CardContent>
      </Card>
    </div>
  )
}
