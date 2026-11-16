#!/usr/bin/env node
/*
 * Capture the public screenshots from the running local web app.
 *
 *   PYTHONPATH=src python3.12 -m forge_voice.web.app &
 *   NODE_PATH=/path/to/node_modules node scripts/capture_proof.js
 */
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

(async () => {
  const webUrl = process.env.FORGE_WEB_URL || "http://127.0.0.1:8000";
  const outDir = path.resolve(process.env.PROOF_OUT || "docs/proof/screenshots");
  const chromePath = process.env.CHROME_PATH || "/usr/bin/google-chrome";
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ executablePath: chromePath, headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const shots = [
    ["/", "browser-demo.png", false],
    ["/dashboard", "dashboard.png", true],
    ["/dashboard?tenant=summit", "dashboard-summit.png", true],
    ["/calls/call_harborlight_showcase_01_book_drain", "call-booked.png", true],
    ["/calls/call_harborlight_showcase_07_emergency", "call-emergency.png", true],
    ["/review", "review.png", true],
    ["/admin", "admin.png", true],
    ["/admin/summit", "admin-summit.png", true],
  ];
  for (const [route, name, fullPage] of shots) {
    await page.goto(`${webUrl}${route}`, { waitUntil: "networkidle" });
    await page.screenshot({ path: path.join(outDir, name), fullPage });
    console.log(`captured ${route} -> ${name}`);
  }
  await browser.close();
})();
