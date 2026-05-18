"use client"

import { useEffect, useRef } from "react"
import { X } from "lucide-react"
import { cn } from "@/lib/utils"

interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: React.ReactNode
  size?: "sm" | "md" | "lg"
}

export function Modal({ open, onClose, title, description, children, size = "md" }: ModalProps) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose() }
    if (open) document.addEventListener("keydown", handleKey)
    return () => document.removeEventListener("keydown", handleKey)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/80 backdrop-blur-sm" onClick={onClose} />
      {/* Panel */}
      <div
        ref={ref}
        className={cn(
          "relative z-10 bg-[#0a0a0a] border border-[#2a2a2a] shadow-2xl shadow-black/60 flex flex-col max-h-[90vh] mx-3 sm:mx-0",
          size === "sm" && "w-full max-w-md",
          size === "md" && "w-full max-w-lg",
          size === "lg" && "w-full max-w-2xl",
        )}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-[#1e1e1e] shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-1 h-5 bg-orange-500" />
            <div>
              <h2 className="text-[12px] font-bold tracking-[0.1em] text-white uppercase">{title}</h2>
              {description && <p className="text-[10px] text-white/30 mt-0.5 tracking-wide">{description}</p>}
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-white/25 hover:text-white/60 hover:bg-white/[0.04] p-1 transition-colors"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5">
          {children}
        </div>
      </div>
    </div>
  )
}

interface FieldProps {
  label: string
  required?: boolean
  hint?: string
  children: React.ReactNode
}

export function Field({ label, required, hint, children }: FieldProps) {
  return (
    <div>
      <label className="block text-[10px] font-semibold text-orange-500/70 uppercase tracking-[0.12em] mb-1.5">
        {label}{required && <span className="text-red-400 ml-0.5">*</span>}
      </label>
      {children}
      {hint && <p className="text-[10px] text-white/20 mt-1">{hint}</p>}
    </div>
  )
}

const inputClass =
  "w-full px-3 py-2 bg-[#0f0f0f] border border-[#1e1e1e] text-[12px] text-white/90 placeholder:text-white/20 focus:outline-none focus:ring-1 focus:ring-orange-500/50 focus:border-orange-500/40 transition-all font-mono"

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn(inputClass, props.className)} />
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} rows={props.rows ?? 3} className={cn(inputClass, "resize-none", props.className)} />
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select {...props} className={cn(inputClass, "cursor-pointer bg-[#0f0f0f]", props.className)}>
      {props.children}
    </select>
  )
}

export function FormGrid({ children, cols = 2 }: { children: React.ReactNode; cols?: number }) {
  return (
    <div className={cn("grid gap-3", cols === 2 ? "grid-cols-1 sm:grid-cols-2" : cols === 3 ? "grid-cols-1 sm:grid-cols-3" : "grid-cols-1")}>
      {children}
    </div>
  )
}

export function FormActions({ onCancel, loading, submitLabel = "Save" }: {
  onCancel: () => void
  loading?: boolean
  submitLabel?: string
}) {
  return (
    <div className="flex justify-end gap-2 mt-5 pt-4 border-t border-[#1e1e1e]">
      <button
        type="button"
        onClick={onCancel}
        className="px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-white/40 hover:text-white/70 border border-[#2a2a2a] hover:border-[#333] transition-all"
      >
        CANCEL
      </button>
      <button
        type="submit"
        disabled={loading}
        className="px-4 py-2 text-[11px] font-bold uppercase tracking-[0.08em] bg-orange-500 hover:bg-orange-400 text-black border border-orange-400/50 transition-all disabled:opacity-40 disabled:cursor-not-allowed active:scale-[0.97]"
      >
        {loading ? "SAVING..." : submitLabel.toUpperCase()}
      </button>
    </div>
  )
}
