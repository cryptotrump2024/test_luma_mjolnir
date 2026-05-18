import type { Metadata } from "next";
import "./globals.css";
import { Sidebar } from "@/components/sidebar";
import { ThemeProvider } from "@/components/theme-provider";

export const metadata: Metadata = {
  title: "Mjolnir Capital | Liquidity Intelligence Desk",
  description: "Digital Asset Treasury Liquidity Desk - Intelligence, Pipeline, Execution",
};

// Inline script that runs before React hydration to prevent theme flash
const themeScript = `
(function() {
  try {
    var t = localStorage.getItem('mjolnir-theme');
    if (t === 'dark' || t === 'glass' || t === 'bloomberg' || t === 'mixed' || t === 'idk') {
      document.documentElement.setAttribute('data-theme', t);
    } else {
      document.documentElement.setAttribute('data-theme', 'mixed');
    }
  } catch(e) {
    document.documentElement.setAttribute('data-theme', 'mixed');
  }
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full" data-theme="mixed">
      <head>
        {/* Flash-prevention: sets data-theme before paint */}
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen bg-background text-foreground flex">
        <ThemeProvider>
          <Sidebar />
          <main className="flex-1 ml-0 md:ml-[240px] pt-12 md:pt-0 min-h-screen overflow-y-auto">
            {children}
          </main>
        </ThemeProvider>
      </body>
    </html>
  );
}
