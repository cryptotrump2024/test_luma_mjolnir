import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "inline-flex items-center justify-center whitespace-nowrap text-[11px] font-semibold tracking-[0.08em] uppercase ring-offset-background transition-all duration-75 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-orange-500 focus-visible:ring-offset-1 disabled:pointer-events-none disabled:opacity-40 active:scale-[0.97]",
  {
    variants: {
      variant: {
        default: "bg-orange-500 text-black hover:bg-orange-400 border border-orange-400/50",
        destructive: "bg-red-600 text-white hover:bg-red-500 border border-red-500/50",
        outline: "border border-[#2a2a2a] bg-transparent text-white/50 hover:border-orange-500/50 hover:text-orange-400",
        secondary: "bg-[#141414] border border-[#2a2a2a] text-white/60 hover:bg-[#1a1a1a] hover:text-white/80",
        ghost: "text-white/40 hover:bg-white/[0.04] hover:text-white/70",
        link: "text-orange-400 underline-offset-4 hover:underline",
      },
      size: {
        default: "h-8 px-4 py-2",
        sm: "h-7 px-3 text-[10px]",
        lg: "h-9 px-6",
        icon: "h-8 w-8",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    )
  }
)
Button.displayName = "Button"

export { Button, buttonVariants }
