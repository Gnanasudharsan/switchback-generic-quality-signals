import type { Metadata } from "next";
import { Callout, PageHeader, Section, Sources, Stat, Table } from "@/components/ui";
import { recallDemo } from "@/lib/data";
import { count } from "@/lib/format";

export const metadata: Metadata = { title: "Recall response" };

export default function RecallPage() {
  const r = recallDemo;
  return (
    <>
      <PageHeader
        title="Recall response (synthetic demo)"
        lede="Given a recall record, list the affected members and pharmacies, suggest products with the same Orange Book therapeutic-equivalence code from other manufacturers, and queue outreach drafts for human approval."
      />
      {r.caveats.map((c) => (
        <Callout key={c} tone="synthetic">
          {c}
        </Callout>
      ))}
      <Section id="demo" title={`Demo recall ${r.recall.recall_id}`}>
        <div className="grid gap-3 sm:grid-cols-4">
          <Stat label="Affected members" value={count(r.affected_members)} />
          <Stat label="Affected pharmacies" value={count(r.affected_pharmacies)} />
          <Stat label="Time to list" value={`${(r.time_to_list_seconds * 1000).toFixed(1)} ms`} />
          <Stat
            label="Outreach drafts"
            value={count(r.outreach.items)}
            detail={r.outreach.status.join(", ")}
          />
        </div>
        <Table
          caption="Alternatives: same molecule, strength, form and TE code, other fictional manufacturers."
          head={["Synthetic NDC", "Manufacturer (fictional)", "Molecule", "TE code"]}
          rows={r.alternatives.map((a) => [a.ndc, a.manufacturer, a.molecule, a.te_code])}
        />
        <Table
          caption="Outreach drafts by preferred language."
          head={["Language", "Drafts", "Template status"]}
          rows={Object.entries(r.outreach.by_language).map(([k, v]) => [
            k,
            count(v),
            r.outreach.translation_review[k] ?? "English template",
          ])}
        />
        <Callout tone="review">
          Spanish, Chinese and Vietnamese templates are unreviewed translations: demo only, not for
          member use. Every non-English draft starts with that label until a fluent speaker has
          checked it.
        </Callout>
      </Section>
      <Sources sources={r.sources} />
    </>
  );
}
