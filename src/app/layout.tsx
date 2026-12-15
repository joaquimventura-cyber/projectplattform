import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { MenuUtilizador } from "@/components/menu-utilizador";
import "./globals.css";

export const metadata: Metadata = {
  title: "Gestão de Projectos",
  description: "TAP, cronograma, custos, EVM e alertas num só lugar.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="pt">
      <body className="min-h-screen bg-zinc-50 text-zinc-900 antialiased dark:bg-zinc-950 dark:text-zinc-100">
        <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
          <nav className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3 text-sm">
            <Link href="/projetos" className="font-semibold">Gestão de Projectos</Link>
            <Link href="/projetos" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400">Projectos</Link>
            <Suspense fallback={null}>
              <MenuUtilizador />
            </Suspense>
          </nav>
        </header>
        <main className="mx-auto max-w-5xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
