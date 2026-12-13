import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/ui";
import { backtest } from "@/lib/data";

export const metadata: Metadata = { title: "Responsible use" };

const DOC =
  "https://github.com/Gnanasudharsan/switchback-generic-quality-signals/blob/main/docs/responsible-use.md";

export default function ResponsibleUsePage() {
  return (
    <>
      <PageHeader title="Responsible use" lede="What Switchback is, and what it is not." />
      <Section id="rules" title="Rules this project follows">
        <ul className="list-disc space-y-2 pl-5">
          <li>No real patient data. Member-level data is synthetic.</li>
          <li>
            Real manufacturers appear only through public FDA records, each linked to its source.
            This site shows aggregates only; it names no real manufacturer.
          </li>
          <li>
            Behavioral scores exist only for fictional manufacturers in synthetic data. No
            behavioral score is attached to a real manufacturer.
          </li>
          <li>Every signal is a signal for review, not evidence of a quality defect.</li>
          <li>FAERS reports do not establish causation.</li>
          <li>
            Not medical advice. Outreach drafts say &ldquo;talk to your pharmacist or
            prescriber&rdquo; and need human approval before anything is sent. The project sends
            nothing.
          </li>
          <li>
            Spanish, Chinese and Vietnamese outreach templates are unreviewed translations: demo
            only, not for member use, until a fluent speaker has checked them.
          </li>
          <li>Public data sources are used within their terms and rate limits, and cached.</li>
        </ul>
      </Section>
      <Section id="not" title="What Switchback is not">
        <ul className="list-disc space-y-2 pl-5">
          <li>It is not a recall system and does not replace FDA or manufacturer notices.</li>
          <li>It does not tell anyone to stop, start or change a medicine.</li>
          <li>
            It makes no claim to predict recalls. The pre-registered backtest decision on public
            data was: &ldquo;{backtest.headline.decision}&rdquo;.
          </li>
        </ul>
        <p className="mt-4">
          <a className="text-accent underline" href={DOC}>
            Full responsible-use policy
          </a>
        </p>
      </Section>
    </>
  );
}
