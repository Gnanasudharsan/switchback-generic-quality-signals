import type { Metadata } from "next";
import { Callout, caveatTone, PageHeader, Section, Sources, Table } from "@/components/ui";
import { pharmacists, type Card } from "@/lib/data";

export const metadata: Metadata = { title: "For pharmacists" };

const INDICATOR: Record<string, string> = {
  warning: "border-review",
  info: "border-accent",
  critical: "border-review",
};

function CardView({ card }: { card: Card }) {
  return (
    <article
      className={`mt-3 rounded-md border border-line border-l-4 bg-surface p-4 ${INDICATOR[card.indicator] ?? "border-line"}`}
    >
      <p className="text-xs uppercase tracking-wide text-slate">{card.indicator}</p>
      <h3 className="mt-1 font-semibold">{card.summary}</h3>
      <p className="mt-2 whitespace-pre-line text-sm leading-relaxed">{card.detail}</p>
      <p className="mt-2 text-xs text-slate">Source: {card.source.label}</p>
    </article>
  );
}

export default function PharmacistsPage() {
  const p = pharmacists;
  const service = p.discovery.services[0];
  return (
    <>
      <PageHeader
        title="For pharmacists"
        lede="How Switchback would show up in a pharmacy system: a CDS Hooks card when a product under recall, or with an open review signal, is selected."
      />
      {p.caveats.map((c) => (
        <Callout key={c} tone={caveatTone(c)}>
          {c}
        </Callout>
      ))}

      <Section id="what" title="What you would see">
        <p>
          The service answers the CDS Hooks <code className="font-mono">{p.service.hook}</code>{" "}
          hook. When a selected product (by NDC) is under a recall, it returns a warning card with
          products that share the Orange Book therapeutic-equivalence code. When a product has an
          open behavioral signal, it returns an information card that says the signal is for review.
          The cards below were produced by the service code itself.
        </p>
        {p.examples.map((example) => (
          <div key={example.label} className="mt-6">
            <p className="text-sm text-slate">
              {example.label}: {example.code_system}{" "}
              <code className="font-mono">{example.code}</code>
            </p>
            {example.cards.map((card) => (
              <CardView key={card.summary} card={card} />
            ))}
          </div>
        ))}
      </Section>

      <Section id="how-to-read" title="How to read a card">
        <ul className="list-disc space-y-2 pl-5">
          <li>A signal is a reason to look closer, not evidence of a quality defect.</li>
          <li>
            Any change to a patient&rsquo;s medicine is the pharmacist&rsquo;s and
            prescriber&rsquo;s decision. The cards give no medical advice.
          </li>
          <li>
            Alternatives are listed only when they share the therapeutic-equivalence code; the list
            does not rank them.
          </li>
          <li>
            In this demo every product, NDC and manufacturer is synthetic or fictional. No card
            refers to a real manufacturer.
          </li>
        </ul>
      </Section>

      <Section id="try" title="Try the service">
        <Table
          caption="The deployed demo service (no login, no real data)."
          head={["Endpoint", "URL"]}
          rows={[
            [
              "Discovery",
              <code key="d" className="break-all font-mono">
                {p.service.discovery_url}
              </code>,
            ],
            [
              `Service (${service?.id ?? "n/a"})`,
              <code key="s" className="break-all font-mono">
                {p.service.service_url}
              </code>,
            ],
          ]}
        />
        <p className="mt-3">
          In the public{" "}
          <a className="text-accent underline" href="https://sandbox.cds-hooks.org/">
            CDS Hooks sandbox
          </a>
          , add the discovery URL as a CDS service and open Rx View. The sandbox codes orders with
          RxNorm, not NDC, so the demo matches its two products by molecule and says so on the card.
        </p>
        <Table
          caption={`Public sandbox check (${p.sandbox_check.generated_at_utc.slice(0, 10)}): ${p.sandbox_check.pass ? "passed" : "failed"}.`}
          head={["Order in the sandbox", "RxNorm", "Cards returned", "Expected", "Result"]}
          rows={p.sandbox_check.checks.map((c) => [
            c.order,
            c.coding?.code ?? "n/a",
            c.cards.length ? c.cards.map((card) => card.summary).join("; ") : "none",
            String(c.expected_cards),
            c.pass ? "pass" : "fail",
          ])}
        />
      </Section>
      <Sources sources={p.sources} />
    </>
  );
}
