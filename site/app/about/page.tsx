import type { Metadata } from "next";
import { PageHeader, Section, Table } from "@/components/ui";
import { pharmacists } from "@/lib/data";

export const metadata: Metadata = { title: "About" };

const REPO = "https://github.com/Gnanasudharsan/switchback-generic-quality-signals";

export default function AboutPage() {
  return (
    <>
      <PageHeader
        title="About"
        lede="Switchback is an open, reproducible project by Gnanasudharsan Ashokumar, built on a $0 budget."
      />
      <Section id="why" title="Why">
        <p>
          Generic drugs come from many manufacturers. Patients sometimes notice a problem with a
          product before a recall: they stop it, get switched back, need add-on therapy, or end up
          in the emergency room. Switchback asks whether public regulatory data and dispensing
          behavior can raise a signal for review earlier, and reports the answer honestly, including
          when it is no.
        </p>
      </Section>
      <Section id="code" title="Code, data and services">
        <Table
          caption="Everything is public."
          head={["What", "Where"]}
          rows={[
            [
              "Source, results files, protocol, deviations",
              <a key="repo" className="text-accent underline" href={REPO}>
                GitHub repository (MIT license)
              </a>,
            ],
            [
              "CDS Hooks demo service",
              <code key="cds" className="break-all font-mono">
                {pharmacists.service.discovery_url}
              </code>,
            ],
            [
              "Changes and releases",
              <a key="cl" className="text-accent underline" href={`${REPO}/blob/main/CHANGELOG.md`}>
                CHANGELOG
              </a>,
            ],
          ]}
        />
      </Section>
      <Section id="contact" title="Corrections">
        <p>
          Found an error? Please open an issue in the{" "}
          <a className="text-accent underline" href={`${REPO}/issues`}>
            repository
          </a>
          . Corrections are logged in the deviations file with the commit that fixes them.
        </p>
      </Section>
    </>
  );
}
