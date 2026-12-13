import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Responsible use" };

export default function ResponsibleUsePage() {
  return (
    <>
      <PageHeader title="Responsible use" lede="What Switchback is, and what it is not." />
      <Section id="rules" title="Rules this project follows">
        <ul className="list-disc space-y-2 pl-5">
          <li>No real patient data. Member-level data is synthetic.</li>
          <li>
            Real manufacturers appear only through public FDA records, each linked to its source.
          </li>
          <li>
            Behavioral scores exist only for fictional manufacturers in synthetic data. No
            behavioral score is attached to a real manufacturer.
          </li>
          <li>Every signal is a signal for review, not evidence of a quality defect.</li>
          <li>FAERS reports do not establish causation.</li>
          <li>
            Not medical advice. Outreach drafts say &ldquo;talk to your pharmacist or
            prescriber&rdquo; and need human approval before anything is sent.
          </li>
        </ul>
      </Section>
    </>
  );
}
