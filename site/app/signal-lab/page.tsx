import type { Metadata } from "next";
import { Callout, caveatTone, PageHeader, Section, Sources, Table } from "@/components/ui";
import { signalLab } from "@/lib/data";
import { ciPct, count, pct } from "@/lib/format";

export const metadata: Metadata = { title: "Signal Lab" };

export default function SignalLabPage() {
  const methods = Object.entries(signalLab.methods);
  const families = Object.entries(signalLab.no_defect_family_wise);
  const passing = families.filter(([, v]) => v.fails_20_percent_rule === false);
  const acceptance = Object.entries(signalLab.acceptance.composite_detection);
  const detection = signalLab.detection.filter(
    (d) => d.method === "c_cox" || d.method === "composite",
  );
  return (
    <>
      <PageHeader
        title="Signal Lab"
        lede="A Monte Carlo test of behavioral signal methods on simulated dispensing data with planted defects of known size."
      />
      {signalLab.caveats.map((c) => (
        <Callout key={c} tone={caveatTone(c)}>
          {c}
        </Callout>
      ))}
      <p className="mt-4 text-sm text-slate">
        Simulation plan {signalLab.plan_version}. Fictional manufacturers:{" "}
        {signalLab.manufacturers.join(", ")}. Molecules: {signalLab.molecules.join(", ")}.
      </p>

      <Section id="finding" title="Finding">
        <p>
          {passing.length === 1 ? "Only " : ""}
          {passing.map(([key]) => signalLab.methods[key]).join(", ") || "No method"}{" "}
          {passing.length === 1 ? "passes" : "pass"} the pre-specified rule of at most 20% false
          alarms across a year of monitoring with no defect. The composite{" "}
          {signalLab.acceptance.met ? "met" : "did not meet"} its acceptance check of{" "}
          {pct(signalLab.acceptance.target, 0)} detection:
        </p>
        <Table
          caption="Composite detection in the acceptance scenarios (effect size, members, churn)."
          head={["Scenario", "Detected"]}
          rows={acceptance.map(([scenario, rate]) => [scenario, pct(rate, 0)])}
        />
      </Section>

      <Section id="false-alarms" title="False alarms when nothing is wrong">
        <Table
          caption="Share of no-defect simulations with at least one alarm on any product (Wilson 95% CI). A method above 20% fails the plan v2 rule."
          head={["Method", "Simulations with any alarm", "Rate (95% CI)", "Fails 20% rule"]}
          rows={methods.map(([key, label]) => {
            const v = signalLab.no_defect_family_wise[key];
            return [
              label,
              v ? `${count(v.with_any_alarm)}/${count(v.replicates)}` : "n/a",
              v ? `${pct(v.rate)} (${ciPct(v.ci95)})` : "n/a",
              v?.fails_20_percent_rule === undefined || v?.fails_20_percent_rule === null
                ? "rule not in this plan version"
                : v.fails_20_percent_rule
                  ? "yes"
                  : "no",
            ];
          })}
        />
      </Section>

      <Section id="detection" title="Detection of planted defects">
        <Table
          caption="Detection rate of the defective product within 26 weeks after the defect ends (Wilson 95% CI)."
          head={["Method", "Effect size", "Members", "Churn", "Detected (95% CI)", "Replicates"]}
          rows={detection.map((d) => [
            signalLab.methods[d.method],
            `RR ${d.effect_size}`,
            count(d.population),
            d.churn,
            `${pct(d.detection_rate)} (${ciPct(d.detection_ci95)})`,
            count(d.replicates),
          ])}
        />
        <Callout tone="info">
          A detection rate means little for a method that also alarms in most no-defect simulations:
          it would flag the planted product by chance.
        </Callout>
      </Section>
      <Sources sources={signalLab.sources} />
    </>
  );
}
