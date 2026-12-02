export default function Home() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-16 sm:py-24">
      <h1 className="text-3xl font-semibold tracking-tight">Switchback</h1>
      <p className="mt-3 font-serif text-xl leading-relaxed text-slate">
        Real-world quality signals for generic drugs, from the way patients actually use them.
      </p>
      <section className="mt-10 border-t border-line pt-6" aria-labelledby="status">
        <h2 id="status" className="text-lg font-semibold">
          Project status
        </h2>
        <p className="mt-2 leading-relaxed">
          Foundation phase. No results are published yet. Numbers will appear here only once they
          are generated from results files in the repository.
        </p>
      </section>
      <section className="mt-8 border-t border-line pt-6" aria-labelledby="use">
        <h2 id="use" className="text-lg font-semibold">
          Responsible use
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed">
          <li>No real patient data. Member-level data is synthetic.</li>
          <li>
            Real manufacturers appear only with public FDA records, each linked to its source.
          </li>
          <li>Every signal is a signal for review, not evidence of a quality defect.</li>
          <li>Not medical advice. Talk to your pharmacist or prescriber.</li>
        </ul>
      </section>
    </main>
  );
}
