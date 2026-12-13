import type { Metadata } from "next";
import { Callout, caveatTone, PageHeader, Section, Sources, Stat, Table } from "@/components/ui";
import { backtest } from "@/lib/data";
import { ciPct, ciPoints, count, magnitude, pct, points, pValue, weeks } from "@/lib/format";

export const metadata: Metadata = { title: "Backtest" };

export default function BacktestPage() {
  const h = backtest.headline;
  const s4 = backtest.posthoc.s4_corrected;
  const s5 = backtest.posthoc.s5_symmetric;
  return (
    <>
      <PageHeader
        title="Historical backtest"
        lede="A pre-registered test on real public FDA and Medicaid data: did five public signals fire in the 52 weeks before real recalls more often than for matched products without a recall?"
      />
      {backtest.caveats.map((c) => (
        <Callout key={c} tone={caveatTone(c)}>
          {c}
        </Callout>
      ))}

      <Section id="headline" title="Headline">
        <div className="grid gap-3 sm:grid-cols-4">
          <Stat label="Decision" value={h.decision} />
          <Stat label="Recalls (events)" value={count(h.events)} />
          <Stat label="Matched controls" value={count(h.controls)} />
          <Stat
            label="Δ composite, points"
            value={points(h.composite.delta)}
            detail={`95% CI ${ciPoints(h.composite.delta_ci95)}; p = ${pValue(h.composite.permutation_p)}`}
          />
        </div>
        <p className="mt-4">
          The study could detect a difference of about {magnitude(h.minimum_detectable_delta)}{" "}
          points with 80% power, so a smaller real advantage may have been missed.
        </p>
      </Section>

      <Section id="signals" title="Each signal">
        <Table
          caption="Hit rates in the 52 weeks before the index date (Wilson 95% CI); Δ with firm-cluster bootstrap CI; Holm-adjusted permutation p."
          head={["Signal", "Recalled products", "Controls", "Δ, points (95% CI)", "Holm p"]}
          rows={backtest.signals.map((s) => [
            s.label,
            `${count(s.events.hits)}/${count(s.events.n)} (${pct(s.events.value)})`,
            `${count(s.controls.hits)}/${count(s.controls.n)} (${pct(s.controls.value)})`,
            `${points(s.delta)} (${ciPoints(s.delta_ci95)})`,
            pValue(s.holm_p),
          ])}
        />
        <Callout tone="info">
          S5 (regulatory actions) is the only Holm-informative signal, but part of its advantage is
          built into control selection: controls cannot have a warning letter or import alert in the
          window. The post-hoc comparison below removes that asymmetry.
        </Callout>
      </Section>

      <Section id="lead-time" title="Lead time">
        <p>
          Among the {count(h.lead_time_data_date.n)} recalls where the composite fired, the median
          lead time was {weeks(h.lead_time_data_date.median_weeks)} by data date and{" "}
          {weeks(h.lead_time_availability_adjusted.median_weeks)} after adjusting for publication
          lags. {h.lead_time_caveat}
        </p>
      </Section>

      <Section id="sensitivity" title="Sensitivity analyses">
        <Table
          caption="Decision and composite Δ in each pre-specified sensitivity analysis."
          head={[
            "Analysis",
            "Decision",
            "Composite Δ, points (95% CI)",
            "Conclusions that changed",
          ]}
          rows={backtest.sensitivity.map((a) => [
            a.description,
            a.decision ?? "no controls (descriptive)",
            `${points(a.composite_delta)} (${ciPoints(a.composite_delta_ci95)})`,
            a.changed_conclusions.length ? a.changed_conclusions.join(", ") : "none",
          ])}
        />
      </Section>

      <Section id="posthoc" title="Post-hoc analyses (not pre-specified)">
        <Callout tone="info">{backtest.posthoc.label}</Callout>
        <Table
          caption="Corrected S4 for a bug found after the results (D-026)."
          head={[
            "Variant",
            "S4 recalled",
            "S4 controls",
            "S4 Δ (95% CI)",
            "Composite Δ (95% CI)",
            "Decision",
          ]}
          rows={Object.entries(s4).map(([name, v]) => [
            name.replaceAll("_", " "),
            `${pct(v.s4.events.value)} (${ciPct(v.s4.events.ci95)})`,
            `${pct(v.s4.controls.value)} (${ciPct(v.s4.controls.ci95)})`,
            `${points(v.s4.delta)} (${ciPoints(v.s4.delta_ci95)})`,
            `${points(v.composite.delta)} (${ciPoints(v.composite.delta_ci95)})`,
            v.decision,
          ])}
        />
        <Table
          caption="S5 without the control-selection asymmetry."
          head={["Comparison", "Recalled", "Controls", "Δ, points (95% CI)", "p (unadjusted)"]}
          rows={Object.values(s5).map((v) => [
            v.definition,
            `${count(v.s5.events.hits)}/${count(v.s5.events.n)} (${pct(v.s5.events.value)})`,
            `${count(v.s5.controls.hits)}/${count(v.s5.controls.n)} (${pct(v.s5.controls.value)})`,
            `${points(v.s5.delta)} (${ciPoints(v.s5.delta_ci95)})`,
            pValue(v.s5.permutation_p),
          ])}
        />
      </Section>
      <Sources sources={backtest.sources} />
    </>
  );
}
