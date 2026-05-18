"use client"

import { useState } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { cn } from "@/lib/utils"
import { useTheme, type Theme } from "@/components/theme-provider"
import {
  Activity,
  BarChart3,
  BriefcaseBusiness,
  Building2,
  Coins,
  FileCheck,
  Handshake,
  LayoutDashboard,
  Menu,
  Target,
  Users,
  X,
  Zap,
} from "lucide-react"

const navigation = [
  {
    label: "COMMAND CENTER",
    items: [
      { name: "Dashboard",      href: "/",              icon: LayoutDashboard, code: "01" },
      { name: "Signals",        href: "/signals",       icon: Zap,             code: "02" },
      { name: "Pipeline",       href: "/pipeline",      icon: Activity,        code: "03" },
    ],
  },
  {
    label: "DEAL FLOW",
    items: [
      { name: "Opportunities",  href: "/opportunities", icon: Target,          code: "04" },
      { name: "Active Deals",   href: "/deals",         icon: Handshake,       code: "05" },
      { name: "Deal Intake",    href: "/intake",        icon: FileCheck,       code: "06" },
    ],
  },
  {
    label: "CRM",
    items: [
      { name: "Counterparties", href: "/counterparties",icon: Building2,       code: "07" },
      { name: "Clients",        href: "/clients",       icon: Users,           code: "08" },
      { name: "Assets",         href: "/assets",        icon: Coins,           code: "09" },
    ],
  },
  {
    label: "INTELLIGENCE",
    items: [
      { name: "4DX Scorecard",  href: "/scorecard",     icon: BarChart3,       code: "10" },
      { name: "Strategic Deals",href: "/strategic",      icon: BriefcaseBusiness,code:"11" },
    ],
  },
]

const themeOptions: { id: Theme; label: string; title: string; color: string }[] = [
  { id: "bloomberg", label: "BLM", title: "Bloomberg Terminal", color: "#f97316" },
  { id: "dark",      label: "DRK", title: "Dark Premium",      color: "#10b981" },
  { id: "glass",     label: "GLS", title: "Glassmorphism",     color: "#818cf8" },
  { id: "mixed",     label: "MIX", title: "Cyberpunk Neon",    color: "#ff006e" },
  { id: "idk",       label: "IDK", title: "Midnight Journal",  color: "#14b8a6" },
]

// Flat nav items for IDK horizontal nav
const flatNavItems = navigation.flatMap(g => g.items)

export function Sidebar() {
  const pathname = usePathname()
  const { theme, setTheme } = useTheme()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [idkMenuOpen, setIdkMenuOpen] = useState(false)

  const isBloomberg = theme === "bloomberg"
  const isGlass     = theme === "glass"
  const isDark      = theme === "dark"
  const isMixed     = theme === "mixed"
  const isIdk       = theme === "idk"

  const closeMobile = () => setMobileOpen(false)

  // ── IDK: Horizontal Top Navigation Bar ──────────────────
  if (isIdk) {
    return (
      <>
        <header
          className="fixed top-0 left-0 right-0 h-14 z-40 flex items-center border-b"
          style={{
            background: "rgba(14,17,24,0.96)",
            borderColor: "rgba(20,184,166,0.12)",
            backdropFilter: "blur(20px)",
            WebkitBackdropFilter: "blur(20px)",
          }}
        >
          {/* Logo */}
          <div className="flex items-center gap-2.5 px-4 sm:px-6 shrink-0">
            <div
              className="w-8 h-8 rounded-xl flex items-center justify-center"
              style={{ background: "linear-gradient(135deg, #14b8a6, #e11d48)", boxShadow: "0 2px 8px rgba(20,184,166,0.3)" }}
            >
              <span className="text-white text-xs font-bold">M</span>
            </div>
            <span className="text-[13px] font-semibold text-white/90 hidden sm:inline">Mjolnir</span>
          </div>

          {/* Desktop Nav */}
          <nav className="hidden md:flex items-center gap-1 flex-1 px-2 overflow-x-auto">
            {flatNavItems.map((item) => {
              const isActive = pathname === item.href
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-[12px] font-medium whitespace-nowrap transition-all"
                  style={{
                    background: isActive ? "rgba(20,184,166,0.12)" : "transparent",
                    color: isActive ? "#14b8a6" : "rgba(255,255,255,0.5)",
                    borderRadius: "0.75rem",
                  }}
                  onMouseEnter={(e) => { if (!isActive) { (e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.04)"; (e.currentTarget as HTMLElement).style.color = "rgba(255,255,255,0.8)"; } }}
                  onMouseLeave={(e) => { if (!isActive) { (e.currentTarget as HTMLElement).style.background = "transparent"; (e.currentTarget as HTMLElement).style.color = "rgba(255,255,255,0.5)"; } }}
                >
                  <item.icon style={{ width: 14, height: 14 }} />
                  <span>{item.name}</span>
                </Link>
              )
            })}
          </nav>

          {/* Mobile hamburger */}
          <button
            className="md:hidden ml-auto mr-2 p-2"
            onClick={() => setIdkMenuOpen(!idkMenuOpen)}
            style={{ color: "#14b8a6" }}
          >
            {idkMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>

          {/* Theme toggle (desktop) */}
          <div className="hidden md:flex items-center gap-1 px-4 shrink-0">
            {themeOptions.map((opt) => {
              const isSelected = theme === opt.id
              return (
                <button
                  key={opt.id}
                  onClick={() => setTheme(opt.id)}
                  title={opt.title}
                  className="px-2 py-1 text-[8px] font-bold tracking-wider uppercase transition-all"
                  style={{
                    background: isSelected ? `${opt.color}18` : "transparent",
                    color: isSelected ? opt.color : "rgba(255,255,255,0.22)",
                    border: `1px solid ${isSelected ? opt.color + "60" : "rgba(255,255,255,0.06)"}`,
                    borderRadius: "0.5rem",
                  }}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>
        </header>

        {/* IDK Mobile dropdown */}
        {idkMenuOpen && (
          <>
            <div className="fixed inset-0 z-30 bg-black/50 md:hidden" onClick={() => setIdkMenuOpen(false)} />
            <div
              className="fixed top-14 left-0 right-0 z-35 border-b md:hidden"
              style={{
                background: "rgba(14,17,24,0.98)",
                borderColor: "rgba(20,184,166,0.12)",
                zIndex: 35,
              }}
            >
              <nav className="grid grid-cols-2 gap-1 p-3">
                {flatNavItems.map((item) => {
                  const isActive = pathname === item.href
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setIdkMenuOpen(false)}
                      className="flex items-center gap-2 px-3 py-2.5 text-[12px] font-medium transition-all"
                      style={{
                        background: isActive ? "rgba(20,184,166,0.12)" : "transparent",
                        color: isActive ? "#14b8a6" : "rgba(255,255,255,0.5)",
                        borderRadius: "0.75rem",
                      }}
                    >
                      <item.icon style={{ width: 14, height: 14 }} />
                      <span>{item.name}</span>
                    </Link>
                  )
                })}
              </nav>
              {/* Mobile theme toggle */}
              <div className="flex items-center gap-1 px-4 py-3 border-t" style={{ borderColor: "rgba(20,184,166,0.08)" }}>
                <span className="text-[9px] text-white/25 uppercase tracking-wider mr-2">Theme</span>
                {themeOptions.map((opt) => {
                  const isSelected = theme === opt.id
                  return (
                    <button
                      key={opt.id}
                      onClick={() => setTheme(opt.id)}
                      title={opt.title}
                      className="px-2 py-1 text-[8px] font-bold tracking-wider uppercase"
                      style={{
                        background: isSelected ? `${opt.color}18` : "transparent",
                        color: isSelected ? opt.color : "rgba(255,255,255,0.22)",
                        border: `1px solid ${isSelected ? opt.color + "60" : "rgba(255,255,255,0.06)"}`,
                        borderRadius: "0.5rem",
                      }}
                    >
                      {opt.label}
                    </button>
                  )
                })}
              </div>
            </div>
          </>
        )}
      </>
    )
  }

  // ── Standard left sidebar (Bloomberg / Dark / Glass / Mixed) ──
  return (
    <>
      {/* ── Mobile Header ──────────────────────────────────── */}
      <div
        className="fixed top-0 left-0 right-0 h-12 z-30 flex items-center justify-between px-4 border-b md:hidden"
        style={{ background: "var(--sb-bg)", borderColor: "var(--sb-border)" }}
      >
        <button
          onClick={() => setMobileOpen(true)}
          className="p-1.5"
          style={{ color: "var(--sb-accent)" }}
        >
          <Menu className="w-5 h-5" />
        </button>
        <span
          className="text-[12px] font-bold tracking-[0.12em] uppercase"
          style={{ color: "var(--sb-accent)" }}
        >
          MJOLNIR CAPITAL
        </span>
        <div className="w-5" /> {/* spacer */}
      </div>

      {/* ── Mobile Backdrop ────────────────────────────────── */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-35 md:hidden"
          onClick={closeMobile}
          style={{ zIndex: 35 }}
        />
      )}

      {/* ── Sidebar ────────────────────────────────────────── */}
      <aside
        className={cn(
          "fixed left-0 top-0 z-40 h-screen w-[240px] border-r flex flex-col transition-transform duration-300 ease-in-out",
          mobileOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"
        )}
        style={{
          background: "var(--sb-bg)",
          borderColor: "var(--sb-border)",
          backdropFilter: (isGlass || isMixed) ? "blur(40px)" : undefined,
          WebkitBackdropFilter: (isGlass || isMixed) ? "blur(40px)" : undefined,
        }}
      >
        {/* ── Header ──────────────────────────────────────── */}
        <div
          className="px-4 py-4 border-b flex items-center justify-between"
          style={{ borderColor: "var(--sb-divider)" }}
        >
          <div>
            {isBloomberg ? (
              <>
                <div className="flex items-center gap-2 mb-1">
                  <div className="w-2 h-2 animate-pulse-dot" style={{ background: "var(--sb-accent)" }} />
                  <span className="text-[9px] tracking-[0.2em] uppercase font-medium" style={{ color: "var(--sb-accent-dim)" }}>LIVE</span>
                </div>
                <div className="text-[15px] font-bold tracking-[0.08em] uppercase" style={{ color: "var(--sb-accent)" }}>MJOLNIR</div>
                <div className="text-[9px] tracking-[0.18em] uppercase mt-0.5" style={{ color: "var(--sb-section)" }}>CAPITAL · LIQUIDITY DESK</div>
              </>
            ) : isMixed ? (
              <>
                <div className="flex items-center gap-2 mb-1">
                  <div className="w-2 h-2 animate-pulse-dot" style={{ background: "#00f5d4" }} />
                  <span className="text-[9px] tracking-[0.2em] uppercase" style={{ color: "rgba(0,245,212,0.6)" }}>ONLINE</span>
                </div>
                <div className="text-[15px] font-bold tracking-[0.06em]" style={{ color: "#ff006e" }}>MJOLNIR</div>
                <div className="text-[9px] tracking-[0.15em] uppercase mt-0.5" style={{ color: "#00f5d4" }}>CAPITAL · LIQUIDITY DESK</div>
              </>
            ) : (
              <div className="flex items-center gap-3">
                <div
                  className="flex items-center justify-center w-9 h-9"
                  style={{
                    background: isGlass ? "rgba(129,140,248,0.12)" : "rgba(16,185,129,0.12)",
                    borderRadius: "0.75rem",
                    border: isGlass ? "1px solid rgba(129,140,248,0.2)" : "1px solid rgba(16,185,129,0.2)",
                  }}
                >
                  <span className="text-[15px]" style={{ color: "var(--sb-accent)" }}>⚡</span>
                </div>
                <div>
                  <div className="text-[14px] font-semibold" style={{ color: "rgba(255,255,255,0.9)" }}>Mjolnir Capital</div>
                  <div className="text-[10px] uppercase tracking-[0.1em] mt-0.5" style={{ color: "var(--sb-section)" }}>Liquidity Desk</div>
                </div>
              </div>
            )}
          </div>
          {/* Mobile close button */}
          <button
            onClick={closeMobile}
            className="p-1 md:hidden"
            style={{ color: "var(--sb-text)" }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* ── Navigation ──────────────────────────────────── */}
        <nav className="flex-1 overflow-y-auto py-2">
          {navigation.map((group) => (
            <div key={group.label} className="mb-1">
              <div className={cn("flex items-center gap-2 px-4", (isBloomberg || isMixed) ? "py-1.5" : "py-2")}>
                <span
                  className="text-[9px] tracking-[0.18em] font-medium uppercase"
                  style={{ color: isMixed ? "rgba(0,245,212,0.35)" : "var(--sb-section)" }}
                >
                  {group.label}
                </span>
                {(isBloomberg || isMixed) && <div className="flex-1 h-px" style={{ background: "var(--sb-divider)" }} />}
              </div>

              {group.items.map((item) => {
                const isActive = pathname === item.href
                const useBorderLeft = isBloomberg || isMixed
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    title={item.name}
                    onClick={closeMobile}
                    className={cn(
                      "flex items-center gap-3 px-4 transition-all",
                      useBorderLeft ? "py-[7px] text-[11px] font-medium tracking-wide border-l-2" : "py-[8px] text-[13px] font-medium",
                    )}
                    style={{
                      background: isActive ? "var(--sb-active-bg)" : "transparent",
                      color: isActive ? "var(--sb-accent)" : "var(--sb-text)",
                      borderLeftColor: useBorderLeft ? (isActive ? "var(--sb-active-border)" : "transparent") : undefined,
                      borderRadius: (isDark || isGlass) && isActive ? (isGlass ? "0.75rem" : "0.5rem") : undefined,
                      margin: (isDark || isGlass) ? "0 0.5rem" : undefined,
                      paddingLeft: (isDark || isGlass) ? "0.75rem" : undefined,
                      boxShadow: isActive
                        ? isDark
                          ? "inset 0 0 0 1px rgba(16,185,129,0.15)"
                          : isGlass
                            ? "inset 0 0 0 1px rgba(129,140,248,0.15), 0 0 12px rgba(129,140,248,0.08)"
                            : isMixed
                              ? "0 0 10px rgba(255,0,110,0.2)"
                              : undefined
                        : undefined,
                    }}
                    onMouseEnter={(e) => {
                      if (!isActive) {
                        (e.currentTarget as HTMLElement).style.color = "var(--sb-text-hover)"
                        ;(e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.03)"
                      }
                    }}
                    onMouseLeave={(e) => {
                      if (!isActive) {
                        (e.currentTarget as HTMLElement).style.color = "var(--sb-text)"
                        ;(e.currentTarget as HTMLElement).style.background = "transparent"
                      }
                    }}
                  >
                    {(isBloomberg || isMixed) && (
                      <span
                        className="text-[9px] font-mono w-5 shrink-0"
                        style={{ color: isActive ? "var(--sb-accent-dim)" : "rgba(255,255,255,0.12)" }}
                      >
                        {item.code}
                      </span>
                    )}
                    <item.icon
                      className="shrink-0"
                      style={{
                        width: (isBloomberg || isMixed) ? 13 : 15,
                        height: (isBloomberg || isMixed) ? 13 : 15,
                        color: isActive ? "var(--sb-accent)" : "var(--sb-text)",
                      }}
                    />
                    <span>{(isBloomberg || isMixed) ? item.name.toUpperCase() : item.name}</span>
                  </Link>
                )
              })}
            </div>
          ))}
        </nav>

        {/* ── Divider ─────────────────────────────────────── */}
        <div className="h-px" style={{ background: "var(--sb-divider)" }} />

        {/* ── WIG Progress ────────────────────────────────── */}
        <div className="px-4 py-3" style={{ background: "var(--sb-footer-bg)" }}>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[9px] tracking-[0.15em] uppercase" style={{ color: isMixed ? "rgba(0,245,212,0.35)" : "var(--sb-section)" }}>
              WIG TARGET
            </span>
            <span className="text-[10px] font-bold" style={{ color: "var(--sb-accent)" }}>22%</span>
          </div>
          <div
            className="h-[3px] w-full"
            style={{
              background: isBloomberg ? "#1a1a1a" : "rgba(255,255,255,0.06)",
              borderRadius: (isDark || isGlass || isMixed) ? "9999px" : 0,
            }}
          >
            <div
              className="h-full w-[22%] transition-all duration-500"
              style={{
                background: isMixed
                  ? "linear-gradient(90deg, #ff006e, #00f5d4)"
                  : isGlass
                    ? "linear-gradient(90deg, #818cf8, #a5b4fc)"
                    : isDark
                      ? "linear-gradient(90deg, #10b981, #34d399)"
                      : "var(--sb-progress)",
                borderRadius: (isDark || isGlass || isMixed) ? "9999px" : 0,
                boxShadow: isMixed
                  ? "0 0 10px rgba(255,0,110,0.5), 0 0 20px rgba(0,245,212,0.3)"
                  : isGlass
                    ? "0 0 8px rgba(129,140,248,0.5)"
                    : isDark
                      ? "0 0 8px rgba(16,185,129,0.4)"
                      : "none",
              }}
            />
          </div>
          <div className="flex items-center gap-1.5 mt-2.5">
            <div
              className="w-1.5 h-1.5 animate-pulse-dot"
              style={{
                background: isMixed ? "#00f5d4" : "#22c55e",
                borderRadius: "9999px",
                boxShadow: isMixed ? "0 0 6px rgba(0,245,212,0.6)" : undefined,
              }}
            />
            <span className="text-[9px] tracking-[0.12em] uppercase" style={{ color: isMixed ? "rgba(0,245,212,0.35)" : "var(--sb-section)" }}>
              SYSTEM ONLINE
            </span>
          </div>
        </div>

        {/* ── Theme Toggle ────────────────────────────────── */}
        <div className="px-4 py-3 border-t" style={{ borderColor: "var(--sb-divider)" }}>
          <div className="text-[9px] tracking-[0.15em] uppercase mb-2" style={{ color: "var(--sb-section)" }}>
            LAYOUT
          </div>
          <div className="grid grid-cols-5 gap-1">
            {themeOptions.map((opt) => {
              const isSelected = theme === opt.id
              return (
                <button
                  key={opt.id}
                  onClick={() => setTheme(opt.id)}
                  title={opt.title}
                  className="py-1.5 text-[8px] font-bold tracking-[0.06em] uppercase transition-all duration-150"
                  style={{
                    background: isSelected ? `${opt.color}18` : "transparent",
                    color: isSelected ? opt.color : "rgba(255,255,255,0.22)",
                    border: `1px solid ${isSelected ? opt.color + "60" : "rgba(255,255,255,0.06)"}`,
                    borderRadius: opt.id === "bloomberg" ? 0 : opt.id === "dark" ? "0.375rem" : opt.id === "glass" ? "0.625rem" : "0.25rem",
                    boxShadow: isSelected && opt.id === "mixed"
                      ? `0 0 10px ${opt.color}30, 0 0 20px rgba(0,245,212,0.1)`
                      : isSelected
                        ? `0 0 8px ${opt.color}25`
                        : "none",
                  }}
                  onMouseEnter={(e) => {
                    if (!isSelected) {
                      (e.currentTarget as HTMLElement).style.color = "rgba(255,255,255,0.45)"
                      ;(e.currentTarget as HTMLElement).style.borderColor = `${opt.color}40`
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!isSelected) {
                      (e.currentTarget as HTMLElement).style.color = "rgba(255,255,255,0.22)"
                      ;(e.currentTarget as HTMLElement).style.borderColor = "rgba(255,255,255,0.06)"
                    }
                  }}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>
        </div>
      </aside>
    </>
  )
}
