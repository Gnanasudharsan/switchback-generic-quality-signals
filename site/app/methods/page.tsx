import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Methods" };

const REPO = "https://github.com/Gnanasudharsan/switchback-generic-quality-signals/blob/main";

export default function MethodsPage() {
  return (
    <>
      <PageHeader
        title="Methods"
        lede="How the backtest and the simulation were designed, and where the full pre-registered texts live."
      />
      <Section id="protocol" title="Pre-registered backtest protocol">
        <p>
          The protocol was committed and tagged before any outcome data was examined. Every later
          change is logged as a deviation before the changed analysis is run.{" "}
          <a className="text-accent underline" href={`${REPO}/docs/protocol.md`}>
            Protocol
          </a>
          ,{" "}
          <a className="text-accent underline" href={`${REPO}/docs/deviations.md`}>
            deviations
          </a>
          ,{" "}
          <a className="text-accent underline" href={`${REPO}/docs/backtest-results.md`}>
            full results
          </a>
          .
        </p>
      </Section>
      <Section id="simulation" title="Simulation plans">
        <p>
          The simulation plans were frozen by SHA-256 before any replicate.{" "}
          <a className="text-accent underline" href={`${REPO}/docs/simulation-plan-v2.md`}>
            Plan v2
          </a>{" "}
          fixes a simulator start-up bug found in v1 and adds a family-wise false-alarm rule;{" "}
          <a className="text-accent underline" href={`${REPO}/docs/simulation-results.md`}>
            results
          </a>
          .
        </p>
      </Section>
    </>
  );
}
