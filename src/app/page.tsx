"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import {
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  Zap,
  Target,
  Handshake,
  DollarSign,
  TrendingUp,
  Clock,
  AlertTriangle,
} from "lucide-react"
import { formatCurrency, formatNumber, getSignalTypeLabel, getScoreColor } from "@/lib/utils"
import { mockSignals, mockDeals, mockOpportunities, mockWeeklyMetrics, mockFunnelData, mockRevenueData } from "@/lib/mock-data"

function MetricCard({ title, value, subtitle, icon: Icon, trend, trendUp }: {
  title: string
  value: string
  subtitle: string
  icon: React.ElementType
  trend?: string
  trendUp?: boolean
}) {
  return (
    <Card className="border-[#1e1e1e] hover:border-white/[0.1]">
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div className="space-y-1.5">
            <p className="text-[11px] font-medium text-white/35 uppercase tracking-[0.06em]">{title}</p>
            <p className="text-2xl font-semibold tracking-tight text-white">{value}</p>
            <div className="flex items-center gap-2">
              {trend && (
                <span className={`flex items-center text-[11px] font-medium ${trendUp ? 'text-orange-400' : 'text-red-400'}`}>
                  {trendUp ? <ArrowUpRight className="w-3 h-3 mr-0.5" /> : <ArrowDownRight className="w-3 h-3 mr-0.5" />}
                  {trend}
                </span>
              )}
              <span className="text-[11px] text-white/30">{subtitle}</span>
            </div>
          </div>
          <div className="flex items-center justify-center w-9 h-9 rounded-sm bg-orange-500/8 ring-1 ring-orange-500/15">
            <Icon className="w-4 h-4 text-orange-400/80" />
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

function LeadMeasureBar({ label, current, target }: { label: string; current: number; target: number }) {
  const pct = Math.min((current / target) * 100, 100)
  const color = pct >= 80 ? "bg-orange-500" : pct >= 50 ? "bg-amber-500" : "bg-red-500"
  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-[12px]">
        <span className="text-white/45">{label}</span>
        <span className="font-mono font-semibold text-white/70">{current}/{target}</span>
      </div>
      <div className="h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const activeSignals = mockSignals.filter(s => s.status === "NEW" || s.status === "QUALIFIED")
  const prioritySignals = mockSignals.filter(s => s.strength >= 4)
  const ytdRevenue = mockRevenueData.reduce((sum, m) => sum + m.revenue, 0)
  const ytdDeals = mockRevenueData.reduce((sum, m) => sum + m.deals, 0)
  const activeDeals = mockDeals.filter(d => d.stage !== "COMPLETED" && d.stage !== "FAILED")

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Command Center</h1>
          <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">
            Mjolnir Capital Liquidity Intelligence Dashboard
          </p>
        </div>
        <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[0.03] ring-1 ring-white/[0.06]">
          <div className="w-1.5 h-1.5 rounded-full bg-orange-400 animate-pulse-dot" />
          <span className="text-[11px] text-white/40 font-mono">
            {new Date().toLocaleDateString("en-US", { weekday: "long", year: "numeric", month: "long", day: "numeric" })}
          </span>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Active Signals"
          value={activeSignals.length.toString()}
          subtitle="this week"
          icon={Zap}
          trend="+3"
          trendUp={true}
        />
        <MetricCard
          title="Active Deals"
          value={activeDeals.length.toString()}
          subtitle="in pipeline"
          icon={Handshake}
          trend="1 in settlement"
          trendUp={true}
        />
        <MetricCard
          title="YTD Revenue"
          value={formatCurrency(ytdRevenue)}
          subtitle={`${ytdDeals} deals closed`}
          icon={DollarSign}
          trend={`${formatNumber((ytdRevenue / 1300000) * 100)}% of target`}
          trendUp={ytdRevenue > 325000}
        />
        <MetricCard
          title="Liquidity Routed"
          value={formatCurrency(23500000)}
          subtitle="YTD total"
          icon={TrendingUp}
          trend="23,5% of $100.000.000,00"
          trendUp={true}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Priority Signals */}
        <div className="lg:col-span-2">
          <Card className="border-[#1e1e1e]">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base font-semibold">Priority Signals (Score 4+)</CardTitle>
                <Badge variant="warning">{prioritySignals.length} Active</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {prioritySignals.map((signal) => (
                <div key={signal.id} className="flex items-start gap-3 p-3 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a] hover:border-white/[0.1] transition-colors">
                  <div className={`flex items-center justify-center w-7 h-7 rounded-lg text-[12px] font-bold ${signal.strength === 5 ? 'bg-red-500/12 text-red-400 ring-1 ring-red-500/20' : 'bg-amber-500/12 text-amber-400 ring-1 ring-amber-500/20'}`}>
                    {signal.strength}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">{signal.token}</span>
                      <Badge variant="outline" className="text-[10px]">{signal.chain}</Badge>
                      <Badge variant="info" className="text-[10px]">{getSignalTypeLabel(signal.type)}</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-1">{signal.notes}</p>
                    <div className="flex items-center gap-3 mt-2">
                      <span className="text-xs text-muted-foreground">Est: {formatCurrency(signal.estimatedSizeUsd)}</span>
                      <span className="text-xs text-muted-foreground">Source: {signal.source}</span>
                    </div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* 4DX Lead Measures */}
        <div>
          <Card className="border-[#1e1e1e]">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-semibold">4DX Lead Measures</CardTitle>
              <p className="text-[11px] text-white/35">Weekly Progress</p>
            </CardHeader>
            <CardContent className="space-y-4">
              <LeadMeasureBar label="Signals Detected" current={mockWeeklyMetrics.signalsDetected} target={mockWeeklyMetrics.signalsTarget} />
              <LeadMeasureBar label="Qualified Discussions" current={mockWeeklyMetrics.qualifiedDiscussions} target={mockWeeklyMetrics.discussionsTarget} />
              <LeadMeasureBar label="Outreach Messages" current={mockWeeklyMetrics.outreachMessages} target={mockWeeklyMetrics.outreachTarget} />

              <div className="pt-3 border-t border-white/[0.05]">
                <p className="text-[10px] font-medium text-white/35 uppercase tracking-[0.06em] mb-3">Desk Bandwidth</p>
                <div className="space-y-2">
                  <div className="flex justify-between text-[12px]">
                    <span className="text-white/40">Desk 1: Liquidity</span>
                    <span className="font-mono text-orange-400">{mockWeeklyMetrics.desk1Pct}%</span>
                  </div>
                  <div className="flex justify-between text-[12px]">
                    <span className="text-white/40">Desk 2: Infrastructure</span>
                    <span className="font-mono text-blue-400">{mockWeeklyMetrics.desk2Pct}%</span>
                  </div>
                  <div className="flex justify-between text-[12px]">
                    <span className="text-white/40">Desk 3: Strategic</span>
                    <span className={`font-mono ${mockWeeklyMetrics.desk3Pct > 20 ? 'text-red-400' : 'text-amber-400'}`}>{mockWeeklyMetrics.desk3Pct}%</span>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Conversion Funnel & Active Deals */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Funnel */}
        <Card className="border-[#1e1e1e]">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold">Conversion Funnel</CardTitle>
            <p className="text-[13px] text-white/40">Annual targets vs. actual</p>
          </CardHeader>
          <CardContent className="space-y-4">
            {mockFunnelData.map((stage, i) => {
              const pct = (stage.count / stage.target) * 100
              const color = pct >= 80 ? "bg-orange-500" : pct >= 50 ? "bg-amber-500" : "bg-red-500"
              return (
                <div key={stage.stage} className="space-y-1.5">
                  <div className="flex justify-between text-[12px]">
                    <span className="font-medium">{stage.stage}</span>
                    <div className="flex items-center gap-3">
                      <span className="text-white/40">This week: {stage.weeklyCount}</span>
                      <span className="font-mono">{stage.count}/{stage.target}</span>
                    </div>
                  </div>
                  <div className="h-3 rounded-full bg-white/[0.06] overflow-hidden">
                    <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${Math.min(pct, 100)}%` }} />
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>

        {/* Active Deals */}
        <Card className="border-[#1e1e1e]">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base font-semibold">Active Deals</CardTitle>
              <Badge variant="success">{mockDeals.filter(d => d.stage === "COMPLETED").length} Completed</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {mockDeals.map((deal) => (
              <div key={deal.id} className="flex items-center gap-4 p-3 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a]">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm">{deal.token}</span>
                    <Badge variant={deal.stage === "COMPLETED" ? "success" : deal.stage === "SETTLEMENT" ? "warning" : "info"} className="text-[10px]">
                      {deal.stage}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">{deal.dealType.replace("_", " ")} — {formatCurrency(deal.blockSizeUsd)}</p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-semibold text-orange-400">{formatCurrency(deal.feeAmountUsd)}</p>
                  <p className="text-[10px] text-muted-foreground">fee capture</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Revenue Progress */}
      <Card className="border-[#1e1e1e]">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-base font-semibold">Revenue Tracker</CardTitle>
              <p className="text-[11px] text-white/35 mt-1">Target: $1.300.000,00 Annual | $108.333,33 Monthly</p>
            </div>
            <div className="text-right">
              <p className="text-xl font-bold text-orange-400">{formatCurrency(ytdRevenue)}</p>
              <p className="text-[11px] text-white/35">YTD Revenue</p>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {mockRevenueData.map((month) => {
              const pct = (month.revenue / month.target) * 100
              return (
                <div key={month.month} className="text-center space-y-2">
                  <div className="h-24 rounded-lg bg-white/[0.015] border-b border-[#1a1a1a] flex flex-col items-center justify-end p-2 relative overflow-hidden">
                    <div
                      className={`absolute bottom-0 left-0 right-0 rounded-b-lg ${pct >= 100 ? 'bg-orange-500/30' : 'bg-amber-500/20'}`}
                      style={{ height: `${Math.min(pct, 100)}%` }}
                    />
                    <span className="relative text-sm font-bold">{formatCurrency(month.revenue)}</span>
                    <span className="relative text-[10px] text-white/30">{month.deals} deals</span>
                  </div>
                  <p className="text-[12px] font-medium">{month.month}</p>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
