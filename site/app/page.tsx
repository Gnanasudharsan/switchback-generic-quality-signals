import Link from "next/link";
import { Callout, PageHeader, Section, Stat } from "@/components/ui";
import { backtest, pharmacists, recallDemo, signalLab } from "@/lib/data";
import { ciPct, ciPoints, count, pct, points } from "@/lib/format";

function LinkOut({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <p className="mt-3">
      <Link className="text-accent underline" href={href}>
        {children}
      </Link>
    </p>
  );
}

export default function Home() {
  const h = backtest.headline;
  const families = Object.entries(signalLab.no_defect_family_wise);
  const passing = families.filter(([, v]) => v.fails_20_percent_rule === false);
  const cox = signalLab.no_defect_family_wise["c_cox"];
  return (
    <>
      <PageHeader
        title="Switchback"
        lede="Real-world quality signals for generic drugs, from the way patients actually use them. Built to be checked rather than believed."
      />
      <Callout tone="review">
        Every signal is a signal for review, not evidence of a quality defect. Not medical advice.
      </Callout>

      <Section id="backtest-headline" title="Did public signals rise before real recalls?">
        <p>
          Across {count(h.events)} real Class I and II recalls of generic oral solids, the
          pre-registered composite of five public signals fired before{" "}
          {pct(h.composite.events.value)} of recalls ({ciPct(h.composite.events.ci95)}) and for{" "}
          {pct(h.composite.controls.value)} of matched products without a recall (
          {ciPct(h.composite.controls.ci95)}). Difference {points(h.composite.delta)} points (
          {ciPoints(h.composite.delta_ci95)}).
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <Stat label="Decision (pre-registered rule)" value={h.decision} />
          <Stat
            label="Recalled products with a signal"
            value={pct(h.composite.events.value)}
            detail={ciPct(h.composite.events.ci95)}
          />
          <Stat
            label="Comparison products with a signal"
            value={pct(h.composite.controls.value)}
            detail={ciPct(h.composite.controls.ci95)}
          />
        </div>
        <LinkOut href="/backtest/">Read the backtest</LinkOut>
      </Section>

      <Section id="signal-lab-headline" title="Can behavioral signals find a planted defect?">
        <Callout tone="synthetic">
          Synthetic members and fictional manufacturers only (simulation plan{" "}
          {signalLab.plan_version}).
        </Callout>
        <p className="mt-3">
          Of {families.length} methods, {passing.length === 1 ? "only " : ""}
          {passing.map(([key]) => signalLab.methods[key]).join(", ") || "none"}{" "}
          {passing.length === 1 ? "keeps" : "keep"} false alarms under the pre-specified 20% rule:
          the Cox comparison alarmed in {pct(cox?.rate)} of no-defect simulations (
          {ciPct(cox?.ci95)}). The composite {signalLab.acceptance.met ? "met" : "did not meet"} its
          acceptance check.
        </p>
        <LinkOut href="/signal-lab/">Open the Signal Lab</LinkOut>
      </Section>

      <Section id="recall-headline" title="What happens in the first hour after a recall?">
        <p>
          In a synthetic drill, the recall of one fictional product reached{" "}
          {count(recallDemo.affected_members)} members at {count(recallDemo.affected_pharmacies)}{" "}
          pharmacies, listed in {(recallDemo.time_to_list_seconds * 1000).toFixed(1)} ms, with{" "}
          {count(recallDemo.outreach.items)} outreach drafts waiting for human approval.
        </p>
        <LinkOut href="/recall-drill/">Run through the recall drill</LinkOut>
      </Section>

      <Section id="pharmacists-headline" title="For pharmacists">
        <p>
          A CDS Hooks service shows a card when a product under recall, or with an open review
          signal, is selected. The public CDS Hooks sandbox check{" "}
          {pharmacists.sandbox_check.pass ? "passed" : "failed"}.
        </p>
        <LinkOut href="/pharmacists/">See the cards</LinkOut>
      </Section>
    </>
  );
}
