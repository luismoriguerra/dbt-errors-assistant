import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { ThemeProvider } from "next-themes";
import { NuqsAdapter } from "nuqs/adapters/next/app";
import { Toaster } from "sonner";
import { BackgroundAnalysisProvider } from "@/contexts/background-analysis-context";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "DBT Debug Agent",
  description: "AI-powered dbt error analysis and debugging",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={inter.className}>
        <NuqsAdapter>
          <ThemeProvider
            attribute="class"
            defaultTheme="system"
            enableSystem
            disableTransitionOnChange
          >
            <BackgroundAnalysisProvider>
              <main className="min-h-screen bg-background">{children}</main>
            </BackgroundAnalysisProvider>
            <Toaster position="top-right" />
          </ThemeProvider>
        </NuqsAdapter>
      </body>
    </html>
  );
}
