// Drives an invisible Chrome: opens a page, runs JavaScript in it, takes pictures
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const EXE = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome'].find(p => fs.existsSync(p));
export const hasChrome = !!EXE;
export async function open(file, { w = 1280, h = 720, name = 'p', phone = 0 } = {}) {
  const dir = path.resolve('dist/chrome-' + name + '-' + process.pid); fs.mkdirSync(dir, { recursive: true });
  const ch = spawn(EXE, ['--headless=new', '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--mute-audio', '--autoplay-policy=no-user-gesture-required', '--hide-scrollbars', `--window-size=${w},${h}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = await new Promise((ok, no) => { let s = ''; ch.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/127\.0\.0\.1:(\d+)\//); if (m) ok(m[1]); }); setTimeout(() => no(new Error('Chrome did not start')), 20000).unref(); });
  const tab = (await (await fetch(`http://127.0.0.1:${ws}/json`)).json()).find(t => t.type === 'page'), sock = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise(r => { sock.onopen = r; });
  let n = 0; const wait = new Map(), errors = [];
  sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(m.params.type)) errors.push(m.params.args.map(a => a.value ?? a.description).join(' ').slice(0, 900)); };
  const send = (method, params = {}) => new Promise(r => { const id = ++n; wait.set(id, r); sock.send(JSON.stringify({ id, method, params })); });
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: phone || 1, mobile: !!phone }); if (phone) { await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 }); await send('Emulation.setEmulatedMedia', { features: [{ name: 'pointer', value: 'coarse' }, { name: 'hover', value: 'none' }] }); }
  const nav = async (f) => { const done = new Promise(r => { const old = sock.onmessage; sock.onmessage = (e) => { old(e); if (e.data.includes('Page.loadEventFired')) { sock.onmessage = old; r(); } }; }); await send('Page.navigate', { url: pathToFileURL(path.resolve(f)).href }); await done; };
  await nav(file);
  const run = async (js) => { const r = await send('Runtime.evaluate', { expression: `(async()=>{${js}\n})()`, awaitPromise: true, returnByValue: true }); if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || 'error in page'); return r.result?.result?.value; };
  const shot = async (out) => { const r = await send('Page.captureScreenshot', { format: 'png' }); fs.mkdirSync(path.dirname(out), { recursive: true }); fs.writeFileSync(out, Buffer.from(r.result.data, 'base64')); };
  const close = async () => { await Promise.race([send('Browser.close'), new Promise(r => setTimeout(r, 1500))]); sock.close(); ch.kill(); await new Promise(r => setTimeout(r, 300)); try { fs.rmSync(dir, { recursive: true, force: true }); } catch { /* Chrome still busy: the folder is ignored by git */ } };
  return { run, shot, close, errors, nav, send };
}
