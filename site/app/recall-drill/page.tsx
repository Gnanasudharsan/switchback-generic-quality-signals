import type { Metadata } from "next";
import Link from "next/link";
import { Callout, caveatTone, PageHeader, Section, Sources, Stat, Table } from "@/components/ui";
import { recallDemo } from "@/lib/data";
import { count } from "@/lib/format";

export const metadata: Metadata = { title: "Recall drill" };

export default function RecallDrillPage() {
  const r = recallDemo;
  const readability = r.outreach.english_readability;
  return (
    <>
      <PageHeader
        title="Recall drill (synthetic demo)"
        lede="A drill of the first hour after a recall: given a recall record, list the affected members and pharmacies, suggest products with the same Orange Book therapeutic-equivalence code from other manufacturers, and queue outreach drafts for human approval."
      />
      {r.caveats.map((c) => (
        <Callout key={c} tone={caveatTone(c)}>
          {c}
        </Callout>
      ))}

      <Section id="record" title="The recall record">
        <Table
          caption="Synthetic recall used for the drill. No real recall, product or manufacturer is involved."
          head={["Recall", "Class", "Synthetic NDCs", "Starts (synthetic week)"]}
          rows={[
            [
              r.recall.recall_id,
              r.recall.classification,
              r.recall.ndcs.join(", "),
              String(r.recall.initiation_week),
            ],
          ]}
        />
        <p className="mt-3 text-sm text-slate">
          Data: {count(r.data.members)} synthetic members, {count(r.data.pharmacies)} synthetic
          pharmacies, {count(r.data.fills)} fills from one simulator run.
        </p>
      </Section>

      <Section id="demo" title="What the drill produces">
        <div className="grid gap-3 sm:grid-cols-4">
          <Stat label="Affected members" value={count(r.affected_members)} />
          <Stat label="Affected pharmacies" value={count(r.affected_pharmacies)} />
          <Stat
            label="Time to list"
            value={`${(r.time_to_list_seconds * 1000).toFixed(1)} ms`}
            detail="one run on a laptop"
          />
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
      </Section>

      <Section id="outreach" title="Outreach drafts">
        <p>
          One draft per affected member, in the member&rsquo;s preferred language. Every draft says
          &ldquo;talk to your pharmacist or prescriber&rdquo;, gives no medical advice, and waits
          for a person to approve it. Nothing is sent.
        </p>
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
        {readability ? (
          <p className="mt-3 text-sm text-slate">
            English template readability: Flesch Reading Ease{" "}
            {readability.flesch_reading_ease?.toFixed(1)}, Flesch&ndash;Kincaid grade{" "}
            {readability.flesch_kincaid_grade?.toFixed(1)}. Drafts written by a local language model
            passed the same checks but were not easier to read, so the templates stay the default.
          </p>
        ) : null}
      </Section>

      <p className="mt-6">
        <Link className="text-accent underline" href="/pharmacists/">
          See how a pharmacist would meet this recall at the point of dispensing
        </Link>
      </p>
      <Sources sources={r.sources} />
    </>
  );
}
