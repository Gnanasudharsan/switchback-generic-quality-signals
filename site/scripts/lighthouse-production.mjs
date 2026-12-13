// Lighthouse on every production page, mobile and desktop (Phase 8 acceptance: every category >= 90).
//
// Runs Lighthouse's Node API against Playwright's Chromium, one cold run per page and form factor,
// and writes a summary (scores per category, failing audits below 0.9) to
// results/deploy/lighthouse_production.json. Full reports go to test-results/lighthouse/ (ignored).
//
// Usage (from site/): node scripts/lighthouse-production.mjs [baseUrl]

import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";
import * as chromeLauncher from "chrome-launcher";
import lighthouse from "lighthouse";
import desktopConfig from "lighthouse/core/config/desktop-config.js";

const ROOT = path.resolve(import.meta.dirname, "..", "..");
const BASE = process.argv[2] ?? "https://switchback-signals.vercel.app";
const PAGES = [
  "/",
  "/backtest/",
  "/signal-lab/",
  "/recall-drill/",
  "/pharmacists/",
  "/methods/",
  "/responsible-use/",
  "/about/",
];
const CATEGORIES = ["performance", "accessibility", "best-practices", "seo"];
const THRESHOLD = 90;
const REPORTS = path.join(ROOT, "site", "test-results", "lighthouse");

function git(args) {
  return execSync(`git ${args}`, { cwd: ROOT }).toString().trim();
}

const status = git("status --porcelain");
const commit = git("rev-parse HEAD");
fs.mkdirSync(REPORTS, { recursive: true });
const chrome = await chromeLauncher.launch({
  chromePath: chromium.executablePath(),
  chromeFlags: ["--headless=new", "--no-sandbox"],
});

const runs = [];
let version = null;
try {
  for (const formFactor of ["mobile", "desktop"]) {
    for (const page of PAGES) {
      const options = { port: chrome.port, output: "json", onlyCategories: CATEGORIES };
      const config = formFactor === "desktop" ? desktopConfig : undefined;
      const result = await lighthouse(`${BASE}${page}`, options, config);
      const lhr = result.lhr;
      version = lhr.lighthouseVersion;
      const scores = Object.fromEntries(
        CATEGORIES.map((c) => [c, Math.round((lhr.categories[c]?.score ?? 0) * 100)]),
      );
      const weak = Object.values(lhr.audits)
        .filter((a) => a.score !== null && a.score < 0.9 && a.scoreDisplayMode !== "informative")
        .filter((a) => a.scoreDisplayMode !== "notApplicable" && a.scoreDisplayMode !== "manual")
        .map((a) => ({ id: a.id, score: a.score, display: a.displayValue ?? null }));
      const name = `${formFactor}${page.replaceAll("/", "_")}.json`;
      fs.writeFileSync(path.join(REPORTS, name), result.report);
      runs.push({
        page,
        form_factor: formFactor,
        scores,
        pass: Object.values(scores).every((s) => s >= THRESHOLD),
        audits_below_0_9: weak,
      });
      console.log(formFactor, page, JSON.stringify(scores));
    }
  }
} finally {
  await chrome.kill();
}

const minimum = Object.fromEntries(
  CATEGORIES.map((c) => [c, Math.min(...runs.map((r) => r.scores[c]))]),
);
const summary = {
  provenance: {
    git_commit: commit,
    git_tree_clean: status === "",
    generated_at_utc: new Date().toISOString().replace(/\.\d+Z$/, "+00:00"),
    tool: `lighthouse ${version}, Chromium ${chromium.executablePath().split("/").slice(-6, -5)}`,
    note: "One cold run per page and form factor; scores vary a few points between runs.",
  },
  base_url: BASE,
  threshold: THRESHOLD,
  minimum_by_category: minimum,
  pass: runs.every((r) => r.pass),
  runs,
};
const out = path.join(ROOT, "results", "deploy", "lighthouse_production.json");
fs.writeFileSync(out, JSON.stringify(summary, null, 2) + "\n");
console.log(JSON.stringify({ pass: summary.pass, minimum }));
process.exit(summary.pass ? 0 : 1);
