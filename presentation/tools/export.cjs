// Export pipeline: node tools/export.cjs
//  - dist/Hexagoal-TV.pdf            (vector PDF, one page per slide)
//  - build/bg/sNN.jpg                (each slide rendered without its text = PPTX backgrounds)
//  - build/text.json                 (every text block: position, runs, font, colour, browser line breaks)
const { chromium } = require('playwright');
const path = require('node:path'), fs = require('node:fs');
const ROOT = path.resolve(__dirname, '..');
const url = m => 'file://' + path.join(ROOT, 'deck.html') + '?mode=' + m;

(async () => {
  fs.mkdirSync(path.join(ROOT, 'dist'), { recursive: true });
  fs.mkdirSync(path.join(ROOT, 'build/bg'), { recursive: true });
  const b = await chromium.launch();

  // 0. bake CSS-filtered photos into JPEGs (otherwise Chrome embeds them as huge lossless rasters)
  fs.mkdirSync(path.join(ROOT, 'build/baked'), { recursive: true });
  const pk = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1.25 });
  await pk.goto(url('print')); await pk.waitForTimeout(300);
  const baked = await pk.evaluate(() => [...document.querySelectorAll('#stage > .slide img')]
    .map((im, i) => ({ i, f: getComputedStyle(im).filter })).filter(o => o.f !== 'none').map(o => o.i));
  await pk.addStyleTag({ content: '#stage .slide *{visibility:hidden!important} #stage .slide img.__bake{visibility:visible!important}' });
  const bakedFiles = {};
  for (const i of baked) {
    const loc = pk.locator('#stage > .slide img').nth(i);
    await loc.evaluate(el => el.classList.add('__bake'));
    const f = path.join(ROOT, `build/baked/img${i}.jpg`);
    await loc.screenshot({ path: f, type: 'jpeg', quality: 84 });
    await loc.evaluate(el => el.classList.remove('__bake'));
    bakedFiles[i] = 'file://' + f;
  }
  await pk.close();

  // 1. PDF
  const pp = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await pp.goto(url('print')); await pp.evaluate(() => document.fonts.ready); await pp.waitForTimeout(300);
  await pp.evaluate(async (map) => {
    const imgs = [...document.querySelectorAll('#stage > .slide img')];
    await Promise.all(Object.entries(map).map(([i, src]) => new Promise(res => {
      const im = imgs[+i]; im.style.setProperty('filter', 'none', 'important'); im.style.objectFit = 'fill'; im.style.objectPosition = '0 0'; im.style.setProperty('animation', 'none', 'important');
      im.onload = res; im.onerror = res; im.src = src;
    })));
  }, bakedFiles);
  await pp.pdf({ path: path.join(ROOT, 'dist/Hexagoal-TV.pdf'), width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });

  // 2. text geometry
  const text = await pp.evaluate(() => {
    const slides = [...document.querySelectorAll('#stage > .slide')];
    return slides.map(slide => {
      const sr = slide.getBoundingClientRect();
      const blocks = [];
      const done = new Set();
      const hasText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      const styleOf = el => {
        const c = getComputedStyle(el);
        return { family: c.fontFamily.split(',')[0].replace(/["']/g, '').trim(), weight: +c.fontWeight, italic: c.fontStyle === 'italic',
          size: parseFloat(c.fontSize), color: c.color, upper: c.textTransform === 'uppercase', spacing: c.letterSpacing === 'normal' ? 0 : parseFloat(c.letterSpacing) };
      };
      for (const el of slide.querySelectorAll('*')) {
        if (done.has(el) || !hasText(el)) continue;
        if ([...done].some(d => d.contains(el))) continue;
        done.add(el);
        const cs = getComputedStyle(el);
        // runs + browser line breaks, word by word
        const runs = []; let lastTop = null; const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
        const walk = (node, st) => {
          for (const n of node.childNodes) {
            if (n.nodeType === 3) {
              const t = n.textContent.replace(/\s+/g, ' ');
              const re = /\S+\s*|\s+/g; let m;
              while ((m = re.exec(t))) {
                const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].trimEnd().length || m.index + m[0].length);
                const rects = r.getClientRects(); const top = rects.length ? rects[0].top : lastTop;
                let word = m[0];
                if (lastTop !== null && top !== null && top - lastTop > lh * 0.5) { runs.push({ br: true }); }
                if (top !== null) lastTop = top;
                runs.push({ t: word, s: st });
              }
            } else if (n.nodeType === 1) {
              if (n.tagName === 'BR') { runs.push({ br: true }); lastTop = null; continue; }
              walk(n, styleOf(n));
            }
          }
        };
        walk(el, styleOf(el));
        // trim spaces around breaks, merge same-style neighbours
        const out = []; for (const r of runs) {
          if (r.br) { if (out.length && !out[out.length - 1].br) out[out.length - 1].t = out[out.length - 1].t.trimEnd(); if (out.length && !out[out.length-1].br) out.push(r); continue; }
          const prev = out[out.length - 1];
          if (prev && !prev.br && JSON.stringify(prev.s) === JSON.stringify(r.s)) prev.t += r.t; else out.push({ t: r.t, s: r.s });
        }
        if (out.length) { const l = out[out.length - 1]; if (!l.br) l.t = l.t.trimEnd(); }
        if (out.length && !out[0].br) out[0].t = out[0].t.trimStart();
        const rg = document.createRange(); rg.selectNodeContents(el); const rr = rg.getBoundingClientRect();
        blocks.push({ x: rr.left - sr.left, y: rr.top - sr.top, w: rr.width, h: rr.height, align: cs.textAlign, lineHeight: lh, runs: out });
      }
      return { name: slide.dataset.name, blocks };
    });
  });
  fs.writeFileSync(path.join(ROOT, 'build/text.json'), JSON.stringify(text, null, 1));

  // 3. backgrounds without text
  const pb = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1.5 });
  await pb.goto(url('bg')); await pb.evaluate(() => document.fonts.ready); await pb.waitForTimeout(300);
  const n = await pb.locator('#stage > .slide').count();
  for (let i = 0; i < n; i++) await pb.locator('#stage > .slide').nth(i).screenshot({ path: path.join(ROOT, `build/bg/s${String(i + 1).padStart(2, '0')}.jpg`), type: 'jpeg', quality: 88 });
  await b.close();
  console.log('slides', n, 'blocks', text.reduce((a, s) => a + s.blocks.length, 0));
})();
