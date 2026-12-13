import type { Metadata } from "next";
import { PageHeader, Section, Table } from "@/components/ui";

export const metadata: Metadata = { title: "Data sources" };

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
    "Issue and posting dates",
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

export default function DataSourcesPage() {
  return (
    <>
      <PageHeader
        title="Data sources"
        lede="Public data for the backtest; synthetic data for everything member-level. Every query is cached and every results file records its source versions."
      />
      <Section id="list" title="Sources">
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
