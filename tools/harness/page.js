// Page side of tools/run: boots the floppy in v86 0.4.0, records the serial stream, answers SYNC lines,
// runs the plan's actions, takes screenshots from the screen canvas and decides when the run is over.
// It uses only these emulator interfaces: the V86Starter constructor, keyboard_send_scancodes, serial0_send,
// add_listener ('serial0-output-char', 'pcspeaker-*', lifecycle events) and the pixels of the screen canvas.
// tools/run (Node) reads the finished record from window.R.

globalThis.DEBUG = false; // v86 0.4.0 reads a global DEBUG flag after every serial byte

const R = window.R = {
  ready: false, finished: false, status: null, reason: null,
  t_end: null, partial: null, bytes: [], times: [], text: '', lines: [], partial: null,
  syncs: [], on_text: [], shots: [], speaker: [], lifecycle: [],
  crashes: [], crash: null, page_errors: [], error: null, stop: null, hang: null,
};
let t0 = 0;
let lastActivity = 0, busy = 0;   // idle_ms: time of the last serial byte (or of the end of a step run); busy = step runs in progress
let lineStart = 0, lineT = null;
let onTextM = [], stopM = null;
const now = () => Math.round((performance.now() - t0) * 10) / 10;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fromB64 = s => { const t = atob(s), a = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) a[i] = t.charCodeAt(i); return a; };
const toB64 = a => { let s = ''; for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode.apply(null, a.subarray(i, i + 8192)); return btoa(s); };

let timers = [];
let emu = null, plan = null, cfg = null;
let queue = Promise.resolve();

function finish(status, reason, extra) {
  if (R.finished) return;
  R.finished = true; R.status = status; R.reason = reason; R.t_end = now();
  R.partial = R.text.length > lineStart ? { t_first: lineT, text: R.text.slice(lineStart) } : null;
  if (extra) Object.assign(R, extra);
  for (const t of timers) clearTimeout(t);
  window.__done = true;
}

function fail(message) { R.error = message; finish('error', message); }

function pageError(message) {
  if (R.finished) return;
  if (R.page_errors.some(e => e.message === message)) return;
  R.page_errors.push({ t: now(), message });
  R.crash = { kind: 'page_error', t: now(), message };
  finish('crash', plan && plan.expect_crash
    ? 'page error (the emulator stopped, so the stop condition cannot arrive even with expect_crash): ' + message
    : 'page error: ' + message);
}
addEventListener('error', e => pageError(e.message || String(e.error)));
addEventListener('unhandledrejection', e => pageError('unhandled rejection: ' + ((e.reason && e.reason.message) || e.reason)));
window.__pageError = pageError;

function capture(name, sync) {
  const c = document.querySelector('#screen_container canvas');
  if (!c) throw new Error('screenshot "' + name + '": no screen canvas in the page');
  if (c.width !== 320 || c.height !== 200 || c.style.display === 'none')
    throw new Error('screenshot "' + name + '": the screen canvas is ' + c.width + 'x' + c.height + ' (display ' +
      (c.style.display || 'default') + '), not a shown 320x200 canvas, so the program is not in mode 13h');
  const d = c.getContext('2d').getImageData(0, 0, 320, 200).data;
  const rgb = new Uint8Array(320 * 200 * 3);
  for (let i = 0, j = 0; i < d.length; i += 4) { rgb[j++] = d[i]; rgb[j++] = d[i + 1]; rgb[j++] = d[i + 2]; }
  let n = name, k = 2;
  while (R.shots.some(s => s.name === n)) n = name + '-' + k++;
  const rec = { name: n, t: now(), sync, width: 320, height: 200, rgb_b64: toB64(rgb) };
  R.shots.push(rec);
  return rec;
}

// Runs plan steps in order. 'arrived' is the time the triggering text had arrived (screenshots wait until 100 ms after it).
async function runSteps(steps, arrived, sync, log) {
  for (const st of steps) {
    if (R.finished) return;
    if ('keys' in st) {
      const codes = st.keys.map(h => parseInt(h, 16));
      emu.keyboard_send_scancodes(codes);
      log.push({ step: 'keys', t: now(), keys: st.keys });
    } else if ('wait_ms' in st) {
      await sleep(st.wait_ms);
      log.push({ step: 'wait_ms', t: now(), wait_ms: st.wait_ms });
    } else if ('screenshot' in st) {
      const wait = arrived + 100 - now();
      if (wait > 0) await sleep(wait);
      if (R.finished) return;
      const s = capture(st.screenshot, sync);
      log.push({ step: 'screenshot', t: s.t, name: s.name });
    }
  }
}

function enqueue(fn) {
  busy++;   // while the runner does steps the program waits for it: the idle clock is paused
  queue = queue.then(() => R.finished ? null : fn()).catch(e => fail(String((e && e.message) || e)))
    .finally(() => { busy--; lastActivity = now(); });
}

function onSync(n, tArrived) {
  const steps = (plan.syncs && plan.syncs[String(n)]) || [];
  const rec = { number: n, t: tArrived, steps: [], answered_t: null };
  R.syncs.push(rec);
  enqueue(async () => {
    await runSteps(steps, tArrived, n, rec.steps);
    if (R.finished) return;
    emu.serial0_send('G');
    rec.answered_t = now();
  });
}

// pattern matchers over the whole stream: counts non-overlapping occurrences; returns true when the wanted one has just completed
function makeMatcher(text, occurrence) { return { text, occurrence, count: 0, from: 0, fired: false }; }
function scan(m) {
  if (m.fired) return false;
  for (;;) {
    const i = R.text.indexOf(m.text, m.from);
    if (i < 0) break;
    m.count++; m.from = i + m.text.length;
    if (m.count === m.occurrence) { m.fired = true; return true; }
  }
  m.from = Math.max(m.from, R.text.length - m.text.length + 1);
  return false;
}

const CRASH_RE = /X((?: [0-9A-F]{8}){4})$/;
// MAIN's test has no TESTRUN, so the first S line follows BOOT's breadcrumbs on the same line (BDFVPS 00000000)
const SYNC_RE = /^(?:BDFVP)?S ([0-9A-F]{8})$/;

function onChar(c) {
  if (R.finished) return;
  const t = now();
  const b = (typeof c === 'string' ? c.charCodeAt(0) : c) & 255;
  if (lineT === null) lineT = t;
  lastActivity = t;
  R.bytes.push(b); R.times.push(t);
  R.text += String.fromCharCode(b);
  if (b === 10) {
    const text = R.text.slice(lineStart, R.text.length - 1).replace(/\r$/, '');
    R.lines.push({ t, t_first: lineT, text });
    lineStart = R.text.length; lineT = null;
    const cm = CRASH_RE.exec(text);
    if (cm) {
      const dwords = cm[1].trim().split(' ');
      const c = { kind: 'handler', t, line: text, dwords, values: dwords.map(h => parseInt(h, 16)) };
      R.crashes.push(c);
      if (!R.crash) R.crash = c;
      if (!plan.expect_crash) { finish('crash', 'crash report from BOOT\'s handler: ' + dwords.join(' ')); return; }
    }
    const sm = SYNC_RE.exec(text);
    if (sm) onSync(parseInt(sm[1], 16), t);
  }
  onTextM.forEach(({ m, rec }) => {
    if (scan(m)) {
      rec.t = t;
      enqueue(() => runSteps(rec.do, t, null, rec.steps));
    }
  });
  if (stopM && scan(stopM)) {
    R.stop.t_seen = t;
    timers.push(setTimeout(() => finish('ok', 'stop text ' + JSON.stringify(plan.stop.text) + ' (occurrence ' + plan.stop.occurrence + ') seen at ' +
      t.toFixed(1) + ' ms, then ' + plan.stop.extra_ms + ' ms more'), plan.stop.extra_ms));
  }
}

try {
  const netFetch = window.fetch.bind(window);
  // data: fetches may be blocked by the browser; serve v86's embedded files ourselves
  window.fetch = (u, o) => typeof u === 'string' && u.startsWith('data:')
    ? Promise.resolve(new Response(fromB64(u.slice(u.indexOf(',') + 1)))) : netFetch(u, o);
  cfg = await (await netFetch('/config.json')).json();
  plan = cfg.plan;
  const bins = await import('/vendor/v86@0.4.0/build/binaries.js');
  const { V86Starter } = await import('/vendor/v86@0.4.0/build/index.js');
  const [wasm, bios, vga] = await Promise.all([bins.v86WASM, bins.seabios, bins.vgabios]);
  const disk = new Uint8Array(await (await netFetch('/disk.img')).arrayBuffer());
  if (disk.length !== 1474560) throw new Error('disk image is ' + disk.length + ' bytes, not 1,474,560');

  R.stop = { text: plan.stop.text, occurrence: plan.stop.occurrence, extra_ms: plan.stop.extra_ms, t_seen: null };
  stopM = makeMatcher(plan.stop.text, plan.stop.occurrence);
  onTextM = plan.on_text.map(o => ({ m: makeMatcher(o.text, o.occurrence), rec: { text: o.text, occurrence: o.occurrence, do: o.do, t: null, steps: [] } }));
  R.on_text = onTextM.map(o => o.rec);

  t0 = performance.now();
  emu = new V86Starter({
    wasm_fn: async env => (await WebAssembly.instantiate(wasm, env)).instance.exports,
    memory_size: 32 << 20, vga_memory_size: 2 << 20,
    screen_container: document.getElementById('screen_container'),
    bios: { buffer: bios }, vga_bios: { buffer: vga }, fda: { buffer: disk.buffer },
    autostart: true, disable_mouse: true, disable_speaker: !cfg.speaker_adapter,
  });
  emu.add_listener('serial0-output-char', onChar);
  for (const ev of ['update', 'enable', 'disable'])
    emu.add_listener('pcspeaker-' + ev, args => { if (!R.finished) R.speaker.push({ t: now(), event: ev, args: args === undefined ? null : args }); });
  for (const ev of ['emulator-ready', 'emulator-started', 'emulator-stopped'])
    emu.add_listener(ev, () => { R.lifecycle.push({ t: now(), event: ev }); });
  timers.push(setTimeout(() => {
    const last = R.lines.length ? R.lines[R.lines.length - 1] : null;
    finish('hang', 'the stop condition did not happen within ' + cfg.timeout_ms + ' ms', {
      hang: { kind: 'total', limit_ms: cfg.timeout_ms, last_line: last ? last.text : null, last_line_t: last ? last.t : null,
              partial_line: R.text.slice(lineStart) } });
  }, cfg.timeout_ms));
  timers.push(setInterval(() => {
    if (R.finished || busy > 0 || now() - lastActivity <= cfg.idle_ms) return;
    const last = R.lines.length ? R.lines[R.lines.length - 1] : null;
    finish('hang', 'no serial output for ' + cfg.idle_ms + ' ms (the program is stuck or waiting)', {
      hang: { kind: 'idle', limit_ms: cfg.idle_ms, last_line: last ? last.text : null, last_line_t: last ? last.t : null,
              partial_line: R.text.slice(lineStart) } });
  }, 50));
  R.ready = true;
} catch (e) {
  fail('page set-up failed: ' + ((e && e.stack) || e));
}
