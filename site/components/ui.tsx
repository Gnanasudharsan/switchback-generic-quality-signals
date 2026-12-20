import type { ReactNode } from "react";
import type { Source } from "@/lib/data";

export function PageHeader({ title, lede }: { title: string; lede: ReactNode }) {
  return (
    <header className="border-b border-line pb-6">
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-3 max-w-3xl font-serif text-lg leading-relaxed text-slate">{lede}</p>
    </header>
  );
}

export function Section({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="mt-10" aria-labelledby={id}>
      <h2 id={id} className="text-xl font-semibold">
        {title}
      </h2>
      <div className="mt-3 leading-relaxed">{children}</div>
    </section>
  );
}

type Tone = "review" | "synthetic" | "info";

const TONE: Record<Tone, { label: string; className: string }> = {
  review: { label: "For review", className: "border-review" },
  synthetic: { label: "Synthetic data", className: "border-accent" },
  info: { label: "Note", className: "border-line" },
};

/** Label a caveat by what it says: synthetic-data notes, review-signal notes, or plain notes. */
export function caveatTone(text: string): Tone {
  if (/synthetic/i.test(text)) return "synthetic";
  if (/for review/i.test(text)) return "review";
  return "info";
}

/** Drop a leading "Label:" from caveat text when the callout already shows that label. */
export function withoutLabel(text: string, label: string): string {
  const prefix = `${label}:`;
  return text.toLowerCase().startsWith(prefix.toLowerCase())
    ? text.slice(prefix.length).trimStart()
    : text;
}

export function Callout({ tone, children }: { tone: Tone; children: ReactNode }) {
  const t = TONE[tone];
  const body = typeof children === "string" ? withoutLabel(children, t.label) : children;
  return (
    <aside
      className={`mt-4 rounded-md border-l-4 bg-surface px-4 py-3 text-sm leading-relaxed ${t.className}`}
    >
      <span className="font-semibold">{t.label}: </span>
      {body}
    </aside>
  );
}

export function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="rounded-md border border-line bg-surface p-4">
      <p className="text-sm text-slate">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
      {detail ? <p className="mt-1 text-sm text-slate">{detail}</p> : null}
    </div>
  );
}

export function Table({
  caption,
  head,
  rows,
}: {
  caption: string;
  head: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="mt-4 overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <caption className="mb-2 text-left text-slate">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-left">
            {head.map((h) => (
              <th key={h} scope="col" className="py-2 pr-4 font-semibold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-line align-top">
              {row.map((cell, j) => (
                <td key={j} className="py-2 pr-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Sources({ sources }: { sources: Source[] }) {
  return (
    <p className="mt-8 text-xs text-slate">
      Numbers on this page are read from{" "}
      {sources.map((s, i) => (
        <span key={s.file}>
          {i > 0 ? ", " : ""}
          <code className="font-mono">{s.file}</code>
          {s.git_commit ? ` (commit ${s.git_commit.slice(0, 7)})` : ""}
        </span>
      ))}
      .
    </p>
  );
}
