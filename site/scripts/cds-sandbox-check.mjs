// Public CDS Hooks sandbox check for the deployed Switchback CDS Hooks demo (Phase 8, U-34).
//
// Opens https://sandbox.cds-hooks.org with our discovery URL, goes to Rx View, selects two orders
// and records what the sandbox sent to our service and what it got back:
//   - metformin hydrochloride 500 MG Oral Tablet (RxNorm 861007): expect one info card;
//   - amlodipine 5 MG Oral Tablet (RxNorm 197361): no synthetic recall, expect no card.
// Writes results/deploy/cds_sandbox_check.json and a screenshot under docs/img/. No login needed.
//
// Usage (from site/): node scripts/cds-sandbox-check.mjs [discoveryUrl]

import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const ROOT = path.resolve(import.meta.dirname, "..", "..");
const DISCOVERY = process.argv[2] ?? "https://switchback-cds-hooks.vercel.app/cds-services";
const SANDBOX = `https://sandbox.cds-hooks.org/?serviceDiscoveryURL=${DISCOVERY}`;
const SERVICE_SUFFIX = "/cds-services/switchback-generic-quality";
const ORDERS = [
  { label: "Metformin hydrochloride 500 MG Oral Tablet", expectCards: 1 },
  { label: "amlodipine 5 MG Oral Tablet", expectCards: 0 },
];

function git(args) {
  return execSync(`git ${args}`, { cwd: ROOT }).toString().trim();
}

async function runOrder(browser, order) {
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const calls = [];
  page.on("response", async (response) => {
    if (response.url().endsWith(SERVICE_SUFFIX) && response.request().method() === "POST") {
      calls.push({
        status: response.status(),
        request: JSON.parse(response.request().postData() ?? "{}"),
        response: JSON.parse(await response.text()),
      });
    }
  });
  await page.goto(SANDBOX, { waitUntil: "networkidle", timeout: 60000 });
  await page.getByText("Rx View", { exact: true }).first().click();
  await page.waitForTimeout(2000);
  await page.locator('input[name="medication-input"]').fill(order.label.split(" ")[0]);
  await page.waitForTimeout(3000);
  const exact = new RegExp(`^${order.label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}$`, "i");
  await page.locator('div[role="button"]', { hasText: exact }).first().click();
  await page.waitForTimeout(6000);
  const last = calls.at(-1);
  const medication = last?.request?.context?.draftOrders?.entry?.[0]?.resource;
  const coding = medication?.medicationCodeableConcept?.coding?.[0] ?? null;
  const cards = last?.response?.cards ?? [];
  const shown = await page
    .locator("body")
    .innerText()
    .then((text) => cards.every((card) => text.includes(card.summary)));
  if (order.expectCards > 0) {
    await page.screenshot({ path: path.join(ROOT, "docs", "img", "cds-sandbox-card.png") });
  }
  await page.close();
  return {
    order: order.label,
    hook: last?.request?.hook ?? null,
    fhir_server: last?.request?.fhirServer ?? null,
    coding,
    service_calls: calls.length,
    http_status: last?.status ?? null,
    cards: cards.map((card) => ({ summary: card.summary, indicator: card.indicator })),
    cards_rendered_in_sandbox: shown,
    expected_cards: order.expectCards,
    pass: last?.status === 200 && cards.length === order.expectCards && shown,
  };
}

// Tree state before this script writes anything.
const status = git("status --porcelain");
const commit = git("rev-parse HEAD");
const browser = await chromium.launch();
fs.mkdirSync(path.join(ROOT, "docs", "img"), { recursive: true });
const checks = [];
for (const order of ORDERS) checks.push(await runOrder(browser, order));
await browser.close();

const result = {
  provenance: {
    git_commit: commit,
    git_tree_clean: status === "",
    generated_at_utc: new Date().toISOString().replace(/\.\d+Z$/, "+00:00"),
    tool: `@playwright/test chromium, sandbox ${SANDBOX}`,
  },
  discovery_url: DISCOVERY,
  checks,
  pass: checks.every((check) => check.pass),
};
const out = path.join(ROOT, "results", "deploy", "cds_sandbox_check.json");
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(result, null, 2) + "\n");
console.log(
  JSON.stringify({
    pass: result.pass,
    checks: checks.map((c) => [c.order, c.cards.length, c.pass]),
  }),
);
process.exit(result.pass ? 0 : 1);
