// Boots a floppy image in v86 0.4.0 (headless Chromium) and prints what the program sent to COM1.
// usage: node harness/run.js <image> <milliseconds> [scancode hex ...]
// Scancodes are sent with the emulator's keyboard_send_scancodes once the program has sent 'P'.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [img, ms, ...codes] = process.argv.slice(2);
  const root = __dirname, types = { '.js': 'text/javascript', '.html': 'text/html' };
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.route('http://probe.local/**', route => {
    const p = decodeURIComponent(new URL(route.request().url()).pathname);
    if (p === '/disk.img') return route.fulfill({ body: fs.readFileSync(img) });
    const f = path.join(root, p);
    if (!f.startsWith(root + path.sep) || !fs.existsSync(f)) return route.fulfill({ status: 404, body: '' });
    route.fulfill({ body: fs.readFileSync(f), contentType: types[path.extname(f)] || 'application/octet-stream' });
  });
  let crash = '';
  page.on('pageerror', e => { crash = e.message; });
  await page.goto('http://probe.local/probe.html?img=/disk.img');
  await page.waitForFunction(() => window.emu, null, { timeout: 30000 });
  if (codes.length) {
    await page.waitForFunction(() => window.serial.includes('P'), null, { timeout: 30000 });
    await page.evaluate(c => window.emu.keyboard_send_scancodes(c), codes.map(h => parseInt(h, 16)));
  }
  await page.waitForTimeout(+ms);
  const { s, t } = await page.evaluate(() => ({ s: window.serial, t: window.stamps }));
  const shown = [...s.slice(0, 300)].map(c => { const n = c.charCodeAt(0);
    return n === 10 ? '\\n' : n >= 32 && n < 127 && c !== '\\' ? c : '\\x' + n.toString(16).toUpperCase().padStart(2, '0'); }).join('');
  console.log('serial:', shown + (s.length > 300 ? ` ... (${s.length - 300} more bytes)` : ''));
  const marks = process.env.GAPS || 'T';   // characters whose spacing in time is reported
  const ts = [...s].map((c, i) => [c, t[i]]).filter(([c]) => marks.includes(c));
  if (ts.length > 1) console.log('ms between ' + marks + ':', ts.slice(1).map(([c, x], i) => c + Math.round(x - ts[i][1])).join(' '));
  if (process.env.DUMP) fs.writeFileSync(process.env.DUMP, Buffer.from([...s].map(c => c.charCodeAt(0) & 255)));
  console.log(crash ? 'CRASH: ' + crash : 'no crash');
  await browser.close();
})();
