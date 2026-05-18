"use client"

import { createContext, useContext, useEffect, useState } from "react"

export type Theme = "bloomberg" | "dark" | "glass" | "mixed" | "idk"

interface ThemeContextValue {
  theme: Theme
  setTheme: (t: Theme) => void
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "bloomberg",
  setTheme: () => {},
})

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<Theme>("mixed")
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    const saved = localStorage.getItem("mjolnir-theme") as Theme
    if (saved && ["bloomberg", "dark", "glass", "mixed", "idk"].includes(saved)) {
      setThemeState(saved)
      document.documentElement.setAttribute("data-theme", saved)
    } else {
      document.documentElement.setAttribute("data-theme", "bloomberg")
    }
    setMounted(true)
  }, [])

  const setTheme = (t: Theme) => {
    setThemeState(t)
    document.documentElement.setAttribute("data-theme", t)
    localStorage.setItem("mjolnir-theme", t)
  }

  return (
    <ThemeContext.Provider value={{ theme: mounted ? theme : "mixed", setTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export const useTheme = () => useContext(ThemeContext)
