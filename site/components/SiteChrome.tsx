import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";

export const NAV = [
  { href: "/backtest/", label: "Backtest" },
  { href: "/signal-lab/", label: "Signal Lab" },
  { href: "/recall-drill/", label: "Recall drill" },
  { href: "/pharmacists/", label: "For pharmacists" },
  { href: "/methods/", label: "Methods & data" },
  { href: "/responsible-use/", label: "Responsible use" },
  { href: "/about/", label: "About" },
];

export function SiteHeader() {
  return (
    <header className="border-b border-line bg-surface">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-surface focus:px-2"
      >
        Skip to content
      </a>
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="font-semibold tracking-tight">
          Switchback
        </Link>
        <nav aria-label="Main" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className="text-slate hover:text-accent">
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto">
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto max-w-5xl px-4 py-6 text-sm text-slate">
        <p>
          Every signal is a signal for review, not evidence of a quality defect. FAERS reports do
          not establish causation. Behavioral signals use synthetic members and fictional
          manufacturers only. Not medical advice: talk to your pharmacist or prescriber.
        </p>
      </div>
    </footer>
  );
}
