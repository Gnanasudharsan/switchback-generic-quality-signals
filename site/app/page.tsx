import Link from "next/link";
import { Callout, PageHeader, Section, Stat } from "@/components/ui";
import { backtest, signalLab } from "@/lib/data";
import { ciPct, ciPoints, count, pct, points } from "@/lib/format";

export default function Home() {
  const h = backtest.headline;
  const cox = signalLab.no_defect_family_wise["c_cox"];
  return (
    <>
      <PageHeader
        title="Switchback"
        lede="Real-world quality signals for generic drugs, from the way patients actually use them. Built to be checked rather than believed."
      />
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
        <p className="mt-3">
          <Link className="text-accent underline" href="/backtest/">
            Read the backtest
          </Link>
        </p>
      </Section>
      <Section id="signal-lab-headline" title="Can behavioral signals find a planted defect?">
        <Callout tone="synthetic">
          Synthetic members and fictional manufacturers only (simulation plan{" "}
          {signalLab.plan_version}).
        </Callout>
        <p className="mt-3">
          The Cox comparison against concurrent manufacturers alarmed in {pct(cox?.rate)} of
          no-defect simulations ({ciPct(cox?.ci95)}).{" "}
          <Link className="text-accent underline" href="/signal-lab/">
            Open the Signal Lab
          </Link>
        </p>
      </Section>
      <Callout tone="review">
        Every signal is a signal for review, not evidence of a quality defect.
      </Callout>
    </>
  );
}
