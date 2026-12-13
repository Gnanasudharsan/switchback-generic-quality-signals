import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "About" };

export default function AboutPage() {
  return (
    <>
      <PageHeader
        title="About"
        lede="Switchback is an open, reproducible project by Gnanasudharsan Ashokumar, built on a $0 budget."
      />
      <Section id="code" title="Code and data">
        <p>
          Source, results files, the pre-registered protocol and every deviation are in the{" "}
          <a
            className="text-accent underline"
            href="https://github.com/Gnanasudharsan/switchback-generic-quality-signals"
          >
            repository
          </a>
          . MIT license.
        </p>
      </Section>
    </>
  );
}
