// Summarize the Playwright production run (test-results/production.json) into
// results/deploy/playwright_production.json with provenance. Run right after `npx playwright test`.

import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..", "..");
const report = JSON.parse(
  fs.readFileSync(path.join(ROOT, "site", "test-results", "production.json"), "utf-8"),
);

function git(args) {
  return execSync(`git ${args}`, { cwd: ROOT }).toString().trim();
}

const tests = [];
function walk(suite) {
  for (const spec of suite.specs ?? []) {
    for (const test of spec.tests) {
      const last = test.results.at(-1);
      tests.push({
        title: spec.title,
        project: test.projectName,
        status: test.status,
        attempts: test.results.length,
        error: last?.error?.message?.split("\n")[0] ?? null,
      });
    }
  }
  for (const child of suite.suites ?? []) walk(child);
}
for (const suite of report.suites) walk(suite);

const status = git("status --porcelain");
const summary = {
  provenance: {
    git_commit: git("rev-parse HEAD"),
    git_tree_clean: status === "",
    generated_at_utc: new Date().toISOString().replace(/\.\d+Z$/, "+00:00"),
    tool: `@playwright/test ${report.config.version}`,
  },
  base_url: report.config.projects[0]?.use?.baseURL ?? null,
  projects: report.config.projects.map((p) => p.name),
  stats: report.stats,
  pass: report.stats.unexpected === 0 && report.stats.flaky === 0,
  tests,
};
const out = path.join(ROOT, "results", "deploy", "playwright_production.json");
fs.writeFileSync(out, JSON.stringify(summary, null, 2) + "\n");
console.log(JSON.stringify({ pass: summary.pass, stats: report.stats }));
