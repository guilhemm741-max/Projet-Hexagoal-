// Usage: node tools/shoot.cjs <outdir> [mode] [scale]  -> one PNG per slide
const { chromium } = require('playwright');
const path = require('node:path'), fs = require('node:fs');
(async () => {
  const out = process.argv[2] || 'shots', mode = process.argv[3] || 'print', scale = +(process.argv[4] || 0.5);
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale });
  await p.goto('file://' + path.resolve(__dirname, '..', 'deck.html') + '?mode=' + mode);
  await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(400);
  const n = await p.locator('#stage > .slide').count();
  for (let i = 0; i < n; i++) await p.locator('#stage > .slide').nth(i).screenshot({ path: `${out}/s${String(i + 1).padStart(2, '0')}.png` });
  await b.close(); console.log('shots', n);
})();
