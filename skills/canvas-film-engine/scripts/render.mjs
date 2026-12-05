// HTML 캔버스 영상 → 프레임 이미지(JPEG) 병렬 렌더러. 헤드리스 Chrome을 DevTools 프로토콜로 직접 조종한다(의존성 없음).
// 사용: node render.mjs <page.html> <outdir> <fps> <workers> [frameStep=1]
// 환경변수:
//   T0, T1     렌더할 구간(초). 기본 0 ~ 끝(TOTAL)
//   W, H       화면 크기. 기본 1920 x 1080
//   CHROME     chrome/chromium 실행 파일 경로. 없으면 OS별 기본 위치를 찾는다
//   QUALITY    JPEG 품질(기본 93)
// 페이지 약속(contract):
//   window.READY === true  → 폰트·이미지 로딩이 끝남
//   TOTAL                  → 전체 길이(초)
//   seek(t)                → t초 프레임을 그리고 Promise를 돌려준다
// Node 22+ 필요(전역 fetch, WebSocket).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { pathToFileURL } from 'node:url';

const [html, outdir, fpsS, workersS, stepS = '1', widx] = process.argv.slice(2);
if (!html || !outdir || !fpsS || !workersS) {
  console.error('usage: node render.mjs <page.html> <outdir> <fps> <workers> [frameStep=1]');
  process.exit(2);
}
const T0 = +(process.env.T0 || 0), T1 = +(process.env.T1 || 1e9);
const W = +(process.env.W || 1920), H = +(process.env.H || 1080), Q = +(process.env.QUALITY || 93);
const fps = +fpsS, workers = +workersS, step = +stepS;

function findChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const c = {
    win32: ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
      path.join(process.env.LOCALAPPDATA || '', 'Google/Chrome/Application/chrome.exe'), 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'],
    darwin: ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium'],
    linux: ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'],
  }[process.platform] || [];
  const hit = c.find(p => fs.existsSync(p));
  if (!hit) throw new Error('Chrome을 찾지 못했다. CHROME 환경변수로 경로를 지정할 것');
  return hit;
}

fs.mkdirSync(outdir, { recursive: true });

if (widx === undefined) {
  const t0 = Date.now();
  const kids = [...Array(workers)].map((_, i) => new Promise((res, rej) => {
    const k = spawn(process.execPath, [process.argv[1], html, outdir, fpsS, workersS, stepS, String(i)], { stdio: 'inherit' });
    k.on('exit', c => c ? rej(new Error('worker ' + i + ' exit ' + c)) : res());
  }));
  await Promise.all(kids);
  console.log('done', ((Date.now() - t0) / 1000).toFixed(0) + 's');
} else {
  const i = +widx, port = 9333 + i;
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'cfe-chrome-'));
  const ch = spawn(findChrome(), ['--headless=new', '--remote-debugging-port=' + port, '--user-data-dir=' + prof, `--window-size=${W},${H}`,
    '--hide-scrollbars', '--force-device-scale-factor=1', '--disable-checker-imaging', '--allow-file-access-from-files',
    '--no-first-run', '--mute-audio', 'about:blank'], { stdio: 'ignore' });
  let ws;
  try {
    let target;
    for (let n = 0; n < 60 && !target; n++) {
      await new Promise(r => setTimeout(r, 250));
      try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page'); } catch { }
    }
    if (!target) throw new Error('chrome not reachable');
    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    let id = 0; const pend = new Map();
    ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { const [r, j] = pend.get(d.id); pend.delete(d.id); d.error ? j(new Error(d.error.message)) : r(d.result); } };
    const send = (method, params = {}) => new Promise((r, j) => { pend.set(++id, [r, j]); ws.send(JSON.stringify({ id, method, params })); });
    const ev = async (expr, awaitPromise = false) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise, returnByValue: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 800)); return r.result.value; };
    await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
    await send('Page.enable');
    await send('Page.navigate', { url: pathToFileURL(path.resolve(html)).href });
    for (let n = 0; ; n++) { await new Promise(r => setTimeout(r, 300)); if (await ev('window.READY===true').catch(() => false)) break; if (n > 200) throw new Error('page not ready (window.READY가 true가 되지 않음)'); }
    const total = await ev('TOTAL');
    const nf = Math.round(Math.min(total, T1) * fps);
    let k = 0;
    for (let f = Math.round(T0 * fps); f < nf; f += step, k++) {
      if (k % workers !== i) continue;
      await ev(`seek(${f / fps})`, true);
      const shot = await send('Page.captureScreenshot', { format: 'jpeg', quality: Q });
      fs.writeFileSync(path.join(outdir, 'f' + String(f).padStart(5, '0') + '.jpg'), Buffer.from(shot.data, 'base64'));
      if (i === 0 && k % (workers * 100) === 0) console.log('frame', f, '/', nf);
    }
  } finally { try { ws && ws.close(); } catch { } ch.kill(); }
  process.exit(0);
}
