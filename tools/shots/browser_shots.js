// Takes shots 4 and 5 (1280x800) of site/gazebo.html, the replay of the recorded Gazebo run, in Chromium.
// Needs Docker; runs in Microsoft's Playwright image, which has Chromium, with playwright-core 1.66.0:
//
//   docker run --rm -v "$PWD:/r" -w /r/tools/shots mcr.microsoft.com/playwright:v1.66.0-noble \
//     bash -c "npm install --no-save --no-audit --no-fund playwright-core@1.66.0 && node browser_shots.js"
"use strict";
const path = require("path");
const { chromium } = require("playwright-core");
const ROOT = path.resolve(__dirname, "..", "..");

async function shotAt(page, fraction, file) {
  await page.evaluate((f) => {
    const seek = document.getElementById("seek");
    seek.value = Math.round(f * Number(seek.max));
    seek.dispatchEvent(new Event("input"));
  }, fraction);
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(ROOT, "shots", file) });
  console.log("wrote shots/" + file);
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await page.goto("file://" + path.join(ROOT, "site", "gazebo.html"));
  await page.waitForTimeout(800);
  await shotAt(page, 0.45, "4-gazebo-run-midway.png");
  await shotAt(page, 1, "5-gazebo-run-goal.png");
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
