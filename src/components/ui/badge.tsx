import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex items-center border px-1.5 py-0.5 text-[10px] font-semibold leading-none tracking-[0.08em] uppercase",
  {
    variants: {
      variant: {
        default: "border-orange-500/40 bg-orange-500/10 text-orange-400",
        secondary: "border-[#2a2a2a] bg-[#141414] text-white/50",
        destructive: "border-red-500/40 bg-red-500/10 text-red-400",
        outline: "border-[#2a2a2a] text-white/40",
        success: "border-green-500/30 bg-green-500/8 text-green-400",
        warning: "border-amber-500/30 bg-amber-500/8 text-amber-400",
        danger: "border-red-500/30 bg-red-500/8 text-red-400",
        info: "border-blue-500/30 bg-blue-500/8 text-blue-400",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface BadgeProps extends React.HTMLAttributes<HTMLDivElement>, VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
