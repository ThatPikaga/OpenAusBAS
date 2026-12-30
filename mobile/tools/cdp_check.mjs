// Minimal Chrome DevTools Protocol driver: loads a page, collects console
// messages and page errors, waits, screenshots, and prints a JSON summary.
// Usage: node cdp_check.mjs <url> <out.png> [waitMs] [width] [height]
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const url = process.argv[2];
const out = process.argv[3] ?? '/tmp/cdp_shot.png';
const waitMs = Number(process.argv[4] ?? 12000);
const width = Number(process.argv[5] ?? 430);
const height = Number(process.argv[6] ?? 900);
const port = 9333 + Math.floor(Math.random() * 200);
const profile = process.env.PROFILE ?? mkdtempSync(join(tmpdir(), 'cdp-'));

const chrome = spawn('chromium', [
  '--headless=new',
  '--no-sandbox',
  '--disable-dev-shm-usage',
  '--use-gl=angle',
  '--use-angle=swiftshader',
  '--enable-unsafe-swiftshader',
  '--disable-features=Translate',
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  `--window-size=${width},${height}`,
  'about:blank',
], { stdio: ['ignore', 'ignore', 'pipe'] });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function target() {
  for (let i = 0; i < 100; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`);
      const list = await res.json();
      const page = list.find((t) => t.type === 'page');
      if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(150);
  }
  throw new Error('chrome did not expose a page target');
}

const wsUrl = await target();
const ws = new WebSocket(wsUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let nextId = 1;
const pending = new Map();
const logs = [];
const errors = [];
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
    return;
  }
  if (msg.method === 'Runtime.consoleAPICalled') {
    const text = (msg.params.args ?? [])
      .map((a) => a.value ?? a.description ?? a.type)
      .join(' ');
    logs.push(`[${msg.params.type}] ${text}`);
  }
  if (msg.method === 'Runtime.exceptionThrown') {
    const d = msg.params.exceptionDetails;
    errors.push(d.exception?.description ?? d.text);
  }
  if (msg.method === 'Log.entryAdded') {
    const e = msg.params.entry;
    if (e.level === 'error') errors.push(`[${e.source}] ${e.text}`);
  }
};

function send(method, params = {}) {
  const id = nextId++;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

await send('Runtime.enable');
await send('Log.enable');
await send('Page.enable');
if (process.env.OFFLINE === '1') {
  await send('Network.enable');
  await send('Network.emulateNetworkConditions', {
    offline: true,
    latency: 0,
    downloadThroughput: 0,
    uploadThroughput: 0,
  });
}
await send('Emulation.setDeviceMetricsOverride', {
  width, height, deviceScaleFactor: 2, mobile: true,
});
await send('Page.navigate', { url });
await sleep(waitMs);

// Optional scripted taps: CLICKS="x,y;x,y" in CSS pixels.
const clicks = (process.env.CLICKS ?? '').split(';').filter(Boolean);
for (const click of clicks) {
  const [x, y] = click.split(',').map(Number);
  await send('Input.dispatchMouseEvent', {
    type: 'mousePressed', x, y, button: 'left', clickCount: 1,
  });
  await send('Input.dispatchMouseEvent', {
    type: 'mouseReleased', x, y, button: 'left', clickCount: 1,
  });
  await sleep(Number(process.env.CLICK_WAIT ?? 3000));
}

if (process.env.EXPRESSION) {
  const evaluated = await send('Runtime.evaluate', {
    expression: process.env.EXPRESSION,
    awaitPromise: true,
    returnByValue: true,
  });
  console.log(JSON.stringify({
    expression: process.env.EXPRESSION.slice(0, 80),
    value: evaluated.result?.value,
    exception: evaluated.exceptionDetails?.exception?.description,
  }, null, 2));
}

const text = await send('Runtime.evaluate', {
  expression: 'document.body ? document.body.innerText.slice(0, 2000) : ""',
  returnByValue: true,
});
const shot = await send('Page.captureScreenshot', { format: 'png' });
writeFileSync(out, Buffer.from(shot.data, 'base64'));

console.log(JSON.stringify({
  url,
  bodyText: text.result.value,
  errors: errors.slice(0, 20),
  logs: logs.slice(-25),
  screenshot: out,
}, null, 2));

ws.close();
chrome.kill('SIGKILL');
process.exit(0);
