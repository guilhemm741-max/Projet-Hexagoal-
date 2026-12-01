// Capture de l'interface réelle (hexagoal-tv.pages.dev) pour les plans produit du film B.
// Les photos d'illustration du site (Wikimedia/Unsplash : tifos, marques tierces) sont remplacées à la volée
// par des images réelles fournies par le client (photogrammes du film modèle), dont il détient les droits.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const OUT = path.resolve(__dirname, '../../06_ressources/ui'); const ST = path.resolve(__dirname, '../../06_ressources/images_reelles/fixes');
const plates = fs.readdirSync(ST).filter((f) => f.endsWith('.jpg')).map((f) => fs.readFileSync(path.join(ST, f)));
(async () => {
  const b = await chromium.launch(); let n = 0;
  const shots = [
    ['mob_home', 'mob', '/', 2400], ['mob_matchs', 'mob', '/matchs', 2400], ['mob_l1', 'mob', '/competitions/ligue-1', 2400], ['mob_l2', 'mob', '/competitions/ligue-2', 2400], ['mob_l3', 'mob', '/competitions/ligue-3', 2400],
    ['desk_home', 'desk', '/', 900], ['desk_matchs', 'desk', '/matchs', 900], ['desk_l1', 'desk', '/competitions/ligue-1', 1800], ['desk_abo', 'desk', '/abonnements', 1800],
  ];
  for (const [name, kind, url, hgt] of shots) {
    const mob = kind === 'mob';
    const ctx = await b.newContext({ viewport: mob ? { width: 390, height: 844 } : { width: 1440, height: 900 }, deviceScaleFactor: mob ? 3 : 2, locale: 'fr-FR', isMobile: mob, hasTouch: mob, reducedMotion: 'reduce' });
    await ctx.route(/upload\.wikimedia\.org|images\.unsplash\.com|parcdesprinces\.jpg/, (r) => r.fulfill({ status: 200, contentType: 'image/jpeg', body: plates[n++ % plates.length] }));
    const p = await ctx.newPage();
    await p.goto('https://hexagoal-tv.pages.dev' + url, { waitUntil: 'networkidle', timeout: 60000 }).catch((e) => console.log(name, e.message));
    await p.waitForTimeout(1500);
    const H = await p.evaluate(() => document.documentElement.scrollHeight);
    // fait défiler pour déclencher les apparitions au scroll, puis revient en haut
    for (let y = 0; y < Math.min(H, hgt + 900); y += 400) { await p.evaluate((y) => window.scrollTo(0, y), y); await p.waitForTimeout(120); }
    await p.evaluate(() => window.scrollTo(0, 0)); await p.waitForTimeout(500);
    await p.screenshot({ path: path.join(OUT, name + '.png'), fullPage: true, clip: { x: 0, y: 0, width: mob ? 390 : 1440, height: Math.min(H, hgt) } });
    console.log(name, 'page', H); await ctx.close();
  }
  await b.close();
})();
