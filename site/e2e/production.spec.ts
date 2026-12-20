import { expect, test } from "@playwright/test";

const PAGES = [
  { path: "/", heading: "Switchback" },
  { path: "/backtest/", heading: "Historical backtest" },
  { path: "/signal-lab/", heading: "Signal Lab" },
  { path: "/recall-drill/", heading: "Recall drill (synthetic demo)" },
  { path: "/pharmacists/", heading: "For pharmacists" },
  { path: "/methods/", heading: "Methods & data" },
  { path: "/responsible-use/", heading: "Responsible use" },
  { path: "/about/", heading: "About" },
];

// Dark and light backgrounds from the design tokens differ; we only check which side they fall on.
function luminance(rgb: string): number {
  const [r, g, b] = (rgb.match(/\d+/g) ?? ["0", "0", "0"]).slice(0, 3).map(Number);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

for (const page of PAGES) {
  test(`${page.path} renders without errors`, async ({ page: browser }, testInfo) => {
    const problems: string[] = [];
    browser.on("console", (message) => {
      if (message.type() === "error") problems.push(`console: ${message.text()}`);
    });
    browser.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
    browser.on("requestfailed", (request) => problems.push(`failed: ${request.url()}`));
    browser.on("response", (response) => {
      if (response.status() >= 400) problems.push(`${response.status()}: ${response.url()}`);
    });

    const response = await browser.goto(page.path, { waitUntil: "networkidle" });
    expect(response?.status()).toBe(200);
    await expect(browser.getByRole("heading", { level: 1 })).toHaveText(page.heading);

    // Standing caveats are on every page (footer).
    await expect(browser.locator("footer")).toContainText("not evidence of a quality defect");
    await expect(browser.locator("footer")).toContainText("Not medical advice");

    // Callout labels are not repeated by the caveat text (D-039).
    await expect(browser.locator("main")).not.toContainText(
      /(Synthetic data|For review|Note): (Synthetic data|For review|Note):/,
    );

    // No horizontal scrolling of the page itself (tables scroll inside their own box).
    const overflow = await browser.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);

    // The color scheme follows the system setting by default.
    const background = await browser.evaluate(
      () => getComputedStyle(document.body).backgroundColor,
    );
    const dark = testInfo.project.name.endsWith("dark");
    if (dark) expect(luminance(background)).toBeLessThan(80);
    else expect(luminance(background)).toBeGreaterThan(180);

    expect(problems).toEqual([]);
  });
}

test("theme toggle cycles system, light and dark", async ({ page }) => {
  await page.goto("/", { waitUntil: "networkidle" });
  const toggle = page.getByRole("button", { name: /Color theme/ });
  await expect(toggle).toHaveText("Theme: system");
  await toggle.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await toggle.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await toggle.click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", /.+/);
});

test("synthetic pages carry the synthetic-data label", async ({ page }) => {
  for (const path of ["/signal-lab/", "/recall-drill/", "/pharmacists/"]) {
    await page.goto(path);
    await expect(page.getByText("Synthetic data:", { exact: false }).first()).toBeVisible();
  }
});

test("the site icon loads", async ({ page, request }) => {
  await page.goto("/");
  const href = await page.locator('link[rel="icon"]').first().getAttribute("href");
  expect(href).toBeTruthy();
  const response = await request.get(href ?? "");
  expect(response.status()).toBe(200);
});
