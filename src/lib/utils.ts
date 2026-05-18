import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

// ─── European number formatting (dots=thousands, comma=decimal) ──────────────
// Rule: ALL monetary values → full number, 2 decimal places, European locale
// e.g. $1.000.000,00 / $8.500.000,00 / $50.500,00 / $0,00
const euFull   = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const euPrice4 = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const euInt    = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 0, maximumFractionDigits: 0 })

/** Full European currency with 2 decimal places: $1.000.000,00 */
export function formatCurrency(value: number | null | undefined): string {
  if (value == null) return "$0,00"
  return `$${euFull.format(value)}`
}

/**
 * Parse a European-formatted currency string back to a number.
 * Handles raw numbers ("100000"), EU thousands ("100.000"), and full EU ("1.000.000,00").
 * Examples: "1.000.000,00" → 1000000 | "100000" → 100000 | "0,9099" → 0.9099
 */
export function parseEuCurrency(str: string): number {
  if (!str || str.trim() === "") return 0
  // Remove dots (EU thousands separator), replace comma with dot (decimal separator)
  const cleaned = str.trim().replace(/\./g, "").replace(",", ".")
  return parseFloat(cleaned) || 0
}

/**
 * Format a raw value for display inside a currency input field.
 * Always produces European 2-decimal format: 1000000 → "1.000.000,00"
 * Returns empty string for null/undefined/empty.
 */
export function formatCurrencyInput(value: string | number | null | undefined): string {
  if (value == null || value === "") return ""
  const num = typeof value === "string" ? parseEuCurrency(value) : value
  if (isNaN(num)) return ""
  return euFull.format(num)
}

/** Token price with up to 4 decimal places: $0,0041 / $5,2300 */
export function formatPrice(value: number | null | undefined): string {
  if (value == null) return "$0,00"
  return `$${euPrice4.format(value)}`
}

/** European-formatted plain integer: 1.500.000 */
export function formatNumber(value: number | null | undefined): string {
  if (value == null) return "0"
  return euInt.format(value)
}

/** Percentage with comma decimal: 3,5% */
export function formatPercent(value: number | null | undefined): string {
  if (value == null) return "0%"
  return `${value.toFixed(1).replace(".", ",")}%`
}

export function getScoreColor(score: number, max: number = 25): string {
  const pct = score / max
  if (pct >= 0.8) return "text-emerald-400"
  if (pct >= 0.6) return "text-amber-400"
  if (pct >= 0.4) return "text-orange-400"
  return "text-red-400"
}

export function getScoreBgColor(score: number, max: number = 25): string {
  const pct = score / max
  if (pct >= 0.8) return "bg-emerald-500/20 border-emerald-500/30"
  if (pct >= 0.6) return "bg-amber-500/20 border-amber-500/30"
  if (pct >= 0.4) return "bg-orange-500/20 border-orange-500/30"
  return "bg-red-500/20 border-red-500/30"
}

export function getStrengthLabel(strength: number): string {
  const labels: Record<number, string> = {
    5: "Critical",
    4: "Strong",
    3: "Moderate",
    2: "Weak",
    1: "Noise",
  }
  return labels[strength] || "Unknown"
}

export function getSignalTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    TOKEN_UNLOCK: "Token Unlock",
    VC_DISTRIBUTION: "VC Distribution",
    TREASURY_SHORTAGE: "Treasury Shortage",
    LISTING_PREP: "Listing Prep",
    EXCHANGE_INFLOW: "Exchange Inflow",
    MM_ROTATION: "MM Rotation",
    CAPITAL_FORMATION: "Capital Formation",
    GOVERNANCE_PROPOSAL: "Governance Proposal",
    STABLECOIN_DEPEG: "Stablecoin De-peg",
    BRIDGE_ACTIVITY: "Bridge Activity",
    TOKEN_BUYBACK: "Token Buyback",
    REGULATORY_FILING: "Regulatory Filing",
  }
  return labels[type] || type
}

export function getDealTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    OTC_BLOCK: "OTC Block Trade",
    TOKEN_LOAN: "Token-Backed Loan",
    STRUCTURED_LIQUIDATION: "Structured Liquidation",
    STRATEGIC_ALLOCATION: "Strategic Allocation",
  }
  return labels[type] || type
}

export function getDealStageLabel(stage: string): string {
  const labels: Record<string, string> = {
    NEGOTIATING: "Negotiating",
    TERM_SHEET: "Term Sheet",
    SETTLEMENT: "Settlement",
    COMPLETED: "Completed",
    FAILED: "Failed",
  }
  return labels[stage] || stage
}

export function generateId(prefix: string): string {
  const year = new Date().getFullYear()
  const num = Math.floor(Math.random() * 9999).toString().padStart(4, "0")
  return `${prefix}-${year}-${num}`
}
