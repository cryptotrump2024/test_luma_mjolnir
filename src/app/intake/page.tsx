"use client"

import { useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { FileCheck, AlertTriangle, CheckCircle2, XCircle, ArrowRight } from "lucide-react"
import { useRouter } from "next/navigation"
import { parseEuCurrency, formatCurrencyInput } from "@/lib/utils"

type IntakeStep = "asset" | "block" | "feasibility" | "scoring" | "result"

const FACTORS = ["Treasury Size", "Token Liquidity", "Unlock Pressure", "Counterparty Demand", "Execution Feasibility"]
const FACTOR_KEYS = ["treasuryScore", "liquidityScore", "unlockPressureScore", "demandScore", "feasibilityScore"]

export default function IntakePage() {
  const router = useRouter()
  const [step, setStep] = useState<IntakeStep>("asset")
  const [token, setToken] = useState("")
  const [chain, setChain] = useState("Ethereum")
  const [sellerType, setSellerType] = useState("VC_FUND")
  const [blockSize, setBlockSize] = useState("")
  const [dailyVolume, setDailyVolume] = useState("")
  const [scores, setScores] = useState<Record<string, number>>({ treasuryScore: 3, liquidityScore: 3, unlockPressureScore: 3, demandScore: 3, feasibilityScore: 3 })
  const [saving, setSaving] = useState(false)
  const [savedId, setSavedId] = useState("")

  const blockPct = dailyVolume && blockSize ? (parseEuCurrency(blockSize) / parseEuCurrency(dailyVolume)) * 100 : 0
  const isOverVolume = blockPct > 30
  const totalScore = Object.values(scores).reduce((s, v) => s + v, 0)
  const priority = totalScore >= 20 ? "High" : totalScore >= 15 ? "Medium" : "Low"

  async function createOpportunity() {
    setSaving(true)
    try {
      const res = await fetch("/api/opportunities", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token, chain, sellerType,
          estimatedBlockSizeUsd: parseEuCurrency(blockSize),
          dailyVolumeUsd: parseEuCurrency(dailyVolume),
          ...scores,
          notes: `Created via Deal Intake. Block/Vol: ${blockPct.toFixed(1).replace(".", ",")}%. Priority: ${priority}.`,
        }),
      })
      const data = await res.json()
      setSavedId(data.opportunityId || data.id || "created")
    } finally { setSaving(false) }
  }

  return (
    <div className="p-4 md:p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-[14px] font-bold tracking-[0.12em] text-white uppercase">Deal Intake</h1>
        <p className="text-[10px] text-white/30 tracking-[0.06em] uppercase mt-1">5-minute qualification — Mjolnir Deal Intake Sheet</p>
      </div>

      {/* Progress Steps */}
      <div className="flex items-center gap-2">
        {["Asset ID", "Block Details", "Feasibility", "Scoring", "Result"].map((s, i) => {
          const steps: IntakeStep[] = ["asset", "block", "feasibility", "scoring", "result"]
          const isActive = steps.indexOf(step) >= i
          return (
            <div key={s} className="flex items-center gap-2 flex-1">
              <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${isActive ? 'bg-orange-500 text-white' : 'bg-white/[0.06] text-white/40'}`}>{i + 1}</div>
              <span className={`text-[12px] ${isActive ? 'text-white' : 'text-white/40'}`}>{s}</span>
              {i < 4 && <div className={`flex-1 h-0.5 ${isActive ? 'bg-orange-500' : 'bg-white/[0.06]'}`} />}
            </div>
          )
        })}
      </div>

      <Card className="border-[#1e1e1e]">
        <CardHeader>
          <CardTitle className="text-base font-semibold">
            {step === "asset" && "1. Asset Identification"}
            {step === "block" && "2. Block Details"}
            {step === "feasibility" && "3. OTC Feasibility Check"}
            {step === "scoring" && "4. Liquidity Opportunity Score"}
            {step === "result" && "5. Qualification Result"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {step === "asset" && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Token Symbol</label>
                  <input type="text" value={token} onChange={e => setToken(e.target.value.toUpperCase())} className="mt-1 w-full px-3 py-2 rounded-lg bg-white/[0.03] border border-[#1e1e1e] text-sm focus:outline-none focus:ring-2 focus:ring-orange-500/50" placeholder="e.g. RENDER" />
                </div>
                <div>
                  <label className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Chain</label>
                  <select value={chain} onChange={e => setChain(e.target.value)} className="mt-1 w-full px-3 py-2 rounded-lg bg-white/[0.03] border border-[#1e1e1e] text-sm focus:outline-none focus:ring-2 focus:ring-orange-500/50">
                    <option value="ETHEREUM">Ethereum</option><option value="SOLANA">Solana</option><option value="BASE">Base</option><option value="ARBITRUM">Arbitrum</option>
                  </select>
                </div>
                <div>
                  <label className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Seller Type</label>
                  <select value={sellerType} onChange={e => setSellerType(e.target.value)} className="mt-1 w-full px-3 py-2 rounded-lg bg-white/[0.03] border border-[#1e1e1e] text-sm focus:outline-none focus:ring-2 focus:ring-orange-500/50">
                    <option value="VC_FUND">VC Fund</option><option value="DAO_TREASURY">DAO Treasury</option>
                    <option value="PROJECT_TEAM">Project Team</option><option value="WHALE">Whale</option><option value="MARKET_MAKER">Market Maker</option>
                  </select>
                </div>
              </div>
              <Button onClick={() => setStep("block")} className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" disabled={!token}>
                Next <ArrowRight className="w-4 h-4 ml-2" />
              </Button>
            </>
          )}

          {step === "block" && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Block Size (USD)</label>
                  <input type="text" inputMode="numeric" value={blockSize} onChange={e => setBlockSize(e.target.value)} onBlur={() => setBlockSize(formatCurrencyInput(blockSize))} className="mt-1 w-full px-3 py-2 rounded-lg bg-white/[0.03] border border-[#1e1e1e] text-sm focus:outline-none focus:ring-2 focus:ring-orange-500/50" placeholder="8.000.000,00" />
                </div>
                <div>
                  <label className="text-[9px] text-orange-500/50 uppercase tracking-[0.12em]">Daily Volume (USD)</label>
                  <input type="text" inputMode="numeric" value={dailyVolume} onChange={e => setDailyVolume(e.target.value)} onBlur={() => setDailyVolume(formatCurrencyInput(dailyVolume))} className="mt-1 w-full px-3 py-2 rounded-lg bg-white/[0.03] border border-[#1e1e1e] text-sm focus:outline-none focus:ring-2 focus:ring-orange-500/50" placeholder="45.000.000,00" />
                </div>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => setStep("asset")}>Back</Button>
                <Button onClick={() => setStep("feasibility")} className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20">Next <ArrowRight className="w-4 h-4 ml-2" /></Button>
              </div>
            </>
          )}

          {step === "feasibility" && (
            <>
              <div className={`p-4 rounded-sm border ${isOverVolume ? 'bg-red-500/12 border-red-500/10' : 'bg-orange-500/8 border-orange-500/10'}`}>
                <div className="flex items-center gap-3">
                  {isOverVolume ? <AlertTriangle className="w-6 h-6 text-red-400" /> : <CheckCircle2 className="w-6 h-6 text-orange-400" />}
                  <div>
                    <p className="font-semibold">{token || "TOKEN"} — Block/Volume: {blockPct.toFixed(1).replace(".", ",")}%</p>
                    <p className="text-[13px] text-white/40 mt-1">
                      {isOverVolume ? "Block exceeds 30% of daily volume. Route to Structured Liquidation." : "Block within 30% threshold. Eligible for OTC Block Trade."}
                    </p>
                  </div>
                </div>
                <Badge variant={isOverVolume ? "danger" : "success"} className="mt-3">
                  Recommended: {isOverVolume ? "Structured Liquidation" : "OTC Block Trade"}
                </Badge>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => setStep("block")}>Back</Button>
                <Button onClick={() => setStep("scoring")} className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20">Next <ArrowRight className="w-4 h-4 ml-2" /></Button>
              </div>
            </>
          )}

          {step === "scoring" && (
            <>
              <p className="text-[13px] text-white/40">Rate each factor 1–5 for <strong>{token || "this token"}</strong>:</p>
              <div className="space-y-3">
                {FACTORS.map((factor, i) => {
                  const key = FACTOR_KEYS[i]
                  return (
                    <div key={factor} className="flex items-center gap-2 sm:gap-4">
                      <span className="w-28 sm:w-48 text-xs sm:text-sm shrink-0">{factor}</span>
                      <div className="flex gap-1">
                        {[1,2,3,4,5].map(n => (
                          <button
                            key={n} type="button"
                            onClick={() => setScores(s => ({ ...s, [key]: n }))}
                            className={`w-8 h-8 sm:w-10 sm:h-10 rounded-lg border text-xs sm:text-sm font-bold transition-colors ${scores[key] === n ? 'bg-orange-500/30 border-orange-500 text-orange-400' : 'bg-white/[0.03] border-[#1e1e1e] hover:bg-orange-500/20 hover:border-orange-500/30'}`}
                          >{n}</button>
                        ))}
                      </div>
                      <span className="text-[11px] text-white/35">{scores[key]}/5</span>
                    </div>
                  )
                })}
              </div>
              <p className="text-[13px]">Total: <strong className={totalScore >= 20 ? 'text-orange-400' : totalScore >= 15 ? 'text-amber-400' : 'text-red-400'}>{totalScore}/25</strong></p>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => setStep("feasibility")}>Back</Button>
                <Button onClick={() => setStep("result")} className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20">Calculate Score <ArrowRight className="w-4 h-4 ml-2" /></Button>
              </div>
            </>
          )}

          {step === "result" && (
            <div className="text-center py-6">
              <div className={`w-20 h-20 rounded-sm flex flex-col items-center justify-center mx-auto border ${totalScore >= 20 ? 'bg-orange-500/8 ring-1 ring-orange-500/20' : totalScore >= 15 ? 'bg-amber-500/12 ring-1 ring-amber-500/20' : 'bg-red-500/12 ring-1 ring-red-500/20'}`}>
                <span className={`text-3xl font-bold ${totalScore >= 20 ? 'text-orange-400' : totalScore >= 15 ? 'text-amber-400' : 'text-red-400'}`}>{totalScore}</span>
                <span className="text-[10px] text-white/30">/25</span>
              </div>
              <p className="text-lg font-bold mt-3">{priority} Priority</p>
              <p className="text-[13px] text-white/40">
                {priority === "High" ? "Proceed immediately. Run counterparty pre-check." : priority === "Medium" ? "Worth investigating. Gather more data." : "Below threshold. Flag and monitor."}
              </p>
              {savedId ? (
                <div className="mt-4">
                  <p className="text-sm text-orange-400 font-semibold">✓ Opportunity {savedId} created in Airtable</p>
                  <div className="flex justify-center gap-3 mt-3">
                    <Button variant="outline" onClick={() => { setStep("asset"); setToken(""); setBlockSize(""); setDailyVolume(""); setScores({ treasuryScore: 3, liquidityScore: 3, unlockPressureScore: 3, demandScore: 3, feasibilityScore: 3 }); setSavedId("") }}>Start New</Button>
                    <Button className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" onClick={() => router.push("/opportunities")}>View Opportunities</Button>
                  </div>
                </div>
              ) : (
                <div className="flex justify-center gap-3 mt-4">
                  <Button variant="outline" onClick={() => setStep("asset")}>Start New</Button>
                  <Button className="bg-orange-500 hover:bg-orange-400 shadow-sm shadow-orange-500/20" disabled={saving} onClick={createOpportunity}>
                    {saving ? "Creating..." : "Create Opportunity"}
                  </Button>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Anti-Patterns */}
      <Card className="border-[#1e1e1e] border-amber-500/10">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-semibold flex items-center gap-2"><AlertTriangle className="w-4 h-4 text-amber-400" />Anti-Patterns to Watch</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {[
              { title: "Structuring Without Demand", desc: "Never proceed past Stage 2.5 without confirmed buy-side interest" },
              { title: "Toxic Inventory", desc: "Token liquidity score <2 = likely toxic. Flag explicitly." },
              { title: "Fake Broker Detection", desc: "No proof of custody or KYC = potential fake. Do not engage." },
              { title: "Desk 3 Creep", desc: "Strategic allocation masquerading as liquidity routing. Call it out." },
              { title: "Size Inflation", desc: "Verify stated block sizes against on-chain data where possible." },
            ].map(ap => (
              <div key={ap.title} className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/10">
                <p className="text-[11px] font-semibold text-amber-400">{ap.title}</p>
                <p className="text-[10px] text-white/35 mt-1">{ap.desc}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
