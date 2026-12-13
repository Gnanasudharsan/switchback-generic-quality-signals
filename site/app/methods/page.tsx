import type { Metadata } from "next";
import { PageHeader, Section, Table } from "@/components/ui";

export const metadata: Metadata = { title: "Methods & data" };

const REPO = "https://github.com/Gnanasudharsan/switchback-generic-quality-signals/blob/main";

const DOCS: [string, string, string][] = [
  [
    "Pre-registered backtest protocol",
    "Committed and tagged before any outcome data",
    "protocol.md",
  ],
  [
    "Deviations",
    "Every bug, fix and method change, logged before the changed analysis",
    "deviations.md",
  ],
  ["Backtest results", "Full write-up with every pre-specified analysis", "backtest-results.md"],
  ["Simulation plan v2", "Frozen by SHA-256 before any replicate", "simulation-plan-v2.md"],
  ["Simulation results", "Plan v2 results with the v1 comparison", "simulation-results.md"],
  ["Recall drill, FHIR and CDS Hooks", "Phase 7 write-up", "recall-response.md"],
  ["Numbers trace", "Where every published number comes from", "numbers-trace.md"],
  ["Data catalog", "Tables, sources and refresh", "data-catalog.md"],
];

const SOURCES: [string, string, string][] = [
  [
    "openFDA enforcement reports",
    "Recalls (Class I and II)",
    "https://open.fda.gov/apis/drug/enforcement/",
  ],
  [
    "FAERS via openFDA",
    "Report counts only; reports do not establish causation",
    "https://open.fda.gov/apis/drug/event/",
  ],
  [
    "FDA warning letters",
    "Issue and posting dates; cited regulations",
    "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters",
  ],
  [
    "FDA import alerts 66-40 and 99-32",
    "Additions",
    "https://www.accessdata.fda.gov/cms_ia/ialist.html",
  ],
  ["FDA inspection classifications", "OAI inspections", "https://datadashboard.fda.gov/"],
  [
    "Orange Book",
    "Therapeutic-equivalence codes",
    "https://www.fda.gov/drugs/drug-approvals-and-databases/orange-book-data-files",
  ],
  ["NDC directory", "Products and labelers", "https://open.fda.gov/apis/drug/ndc/"],
  ["RxNorm (RxNav)", "Dose forms and drug concepts", "https://lhncbc.nlm.nih.gov/RxNav/"],
  [
    "Medicaid State Drug Utilization Data",
    "Quarterly units (market share)",
    "https://www.medicaid.gov/medicaid/prescription-drugs/state-drug-utilization-data",
  ],
  [
    "Synthea",
    "Synthetic patients for the simulation",
    "https://github.com/synthetichealth/synthea",
  ],
];

function DocLink({ file, children }: { file: string; children: React.ReactNode }) {
  return (
    <a className="text-accent underline" href={`${REPO}/docs/${file}`}>
      {children}
    </a>
  );
}

export default function MethodsPage() {
  return (
    <>
      <PageHeader
        title="Methods & data"
        lede="How the backtest and the simulation were designed, where the data comes from, and where to check every number."
      />
      <Section id="backtest" title="Backtest: did public signals rise before real recalls?">
        <p>
          The protocol fixed the events (real Class I and II recalls of generic oral solids), the
          matched comparison products, the five public signals, the windows, the metrics and the
          decision rule before any outcome data was examined. Every later change is logged as a
          deviation before the changed analysis is run, and analyses added after results are
          labelled post hoc. <DocLink file="protocol.md">Protocol</DocLink>,{" "}
          <DocLink file="backtest-results.md">results</DocLink>.
        </p>
      </Section>
      <Section id="simulation" title="Signal Lab: can behavioral signals find a planted defect?">
        <p>
          Synthetic members (Synthea) fill prescriptions for products from four fictional
          manufacturers. A simulator plants defects of known size and plays out switches,
          discontinuations, add-on therapy and emergency visits, with pharmacy-driven switches
          (stockouts, contracts) kept apart from patient-driven ones. Each method is scored on false
          alarms when nothing is wrong and on detection when something is. The plans were frozen by
          SHA-256 before any replicate. <DocLink file="simulation-plan-v2.md">Plan v2</DocLink>,{" "}
          <DocLink file="simulation-results.md">results</DocLink>.
        </p>
      </Section>
      <Section id="recall" title="Recall drill and pharmacist cards">
        <p>
          The recall drill and the CDS Hooks service run on the same synthetic data, with synthetic
          NDCs checked to be absent from the real NDC directory, and FHIR R4 output validated on a
          HAPI FHIR server. <DocLink file="recall-response.md">Write-up</DocLink>.
        </p>
      </Section>
      <Section id="documents" title="Documents">
        <Table
          caption="Full texts in the repository."
          head={["Document", "What it holds"]}
          rows={DOCS.map(([name, what, file]) => [
            <DocLink key={file} file={file}>
              {name}
            </DocLink>,
            what,
          ])}
        />
      </Section>
      <Section id="sources" title="Data sources">
        <p>
          Public data for the backtest; synthetic data for everything member-level. Every query is
          cached, and every results file records its git commit, source versions and seeds.
        </p>
        <Table
          caption="Sources used, what is taken from each, and where it comes from."
          head={["Source", "Used for", "Link"]}
          rows={SOURCES.map(([name, use, href]) => [
            name,
            use,
            <a key={href} className="text-accent underline" href={href}>
              source
            </a>,
          ])}
        />
      </Section>
    </>
  );
}
