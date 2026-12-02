// Capture image par image (Chromium sans écran) → ffmpeg.
// usage : node render.cjs <film A|B> <sortie.mov | dossier/> [--scale=1] [--from=0] [--to=N] [--stills=t1,t2,…]
const { chromium } = require('playwright'); const http = require('http'); const fs = require('fs'); const path = require('path'); const { spawn } = require('child_process');
const ROOT = path.resolve(__dirname, '../../..'); const args = process.argv.slice(2);
const film = args[0], out = args[1]; const opt = Object.fromEntries(args.slice(2).map((a) => a.replace(/^--/, '').split('=')));
const scale = parseFloat(opt.scale || '1'); const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf' };
const srv = http.createServer((q, s) => { const p = path.join(ROOT, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { s.writeHead(404); return s.end(); }
  s.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(s); });
(async () => {
  await new Promise((r) => srv.listen(0, r)); const port = srv.address().port;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const vert = /(^|&)v(=|&|$)/.test(opt.q || ''); const w = Math.round((vert ? 1080 : 1920) * scale), h = Math.round((vert ? 1920 : 1080) * scale);
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text().slice(0, 300)); }); p.on('pageerror', (e) => console.log('[pageerror]', e.message));
  await p.goto(`http://localhost:${port}/pub-hexagoal-tv/07_production/moteur/index.html?film=${film}&scale=${scale}${opt.q ? '&' + opt.q : ''}`);
  const total = await p.evaluate(() => window.__ready);
  const t0 = Date.now();
  if (opt.stills) {
    fs.mkdirSync(out, { recursive: true });
    for (const s of opt.stills.split(',')) { const f = Math.round(parseFloat(s) * 25); await p.evaluate((f) => window.__render(f), f); await p.screenshot({ path: path.join(out, `${film}_${String(f).padStart(4, '0')}.png`) }); }
    console.log('stills', ((Date.now() - t0) / 1000).toFixed(1) + 's');
  } else {
    const from = parseInt(opt.from || '0'), to = parseInt(opt.to || total);
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', '25', '-c:v', 'png', '-i', '-', '-c:v', 'prores_ks', '-profile:v', '3', '-pix_fmt', 'yuv422p10le', '-vendor', 'apl0', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = from; f < to; f++) {
      await p.evaluate((f) => window.__render(f), f);
      const buf = await p.screenshot({ type: 'png' });
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
      if ((f - from) % 50 === 0) console.log(`frame ${f}/${to}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await new Promise((r) => ff.on('close', r)); console.log('done', ((Date.now() - t0) / 1000).toFixed(0) + 's');
  }
  await b.close(); srv.close();
})().catch((e) => { console.error(e); process.exit(1); });
