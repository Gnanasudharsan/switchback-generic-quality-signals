// Records a short screen video of the production site for the README GIF.
// Usage: node scripts/record-demo.mjs <output-dir>   (then ffmpeg turns the .webm into a GIF)
import { chromium } from "@playwright/test";

const SITE = "https://switchback-signals.vercel.app";
const STOPS = ["/", "/backtest/", "/signal-lab/", "/recall-drill/"];
const outDir = process.argv[2];
if (!outDir) throw new Error("usage: node scripts/record-demo.mjs <output-dir>");

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1200, height: 750 },
  colorScheme: "light",
  recordVideo: { dir: outDir, size: { width: 1200, height: 750 } },
});
const page = await context.newPage();

async function smoothScroll(pixels, steps = 20) {
  for (let i = 0; i < steps; i += 1) {
    await page.mouse.wheel(0, pixels / steps);
    await page.waitForTimeout(40);
  }
}

for (const path of STOPS) {
  await page.goto(SITE + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(1400);
  await smoothScroll(650);
  await page.waitForTimeout(1200);
}
await context.close();
await browser.close();
