// 프레임 순수 함수 캔버스 엔진 (최소판)
// 원칙: 화면은 프레임 번호 f 하나로만 결정된다. Date.now()·Math.random()·누적 상태 금지.
//       그래서 워커 여러 개가 아무 프레임이나 따로 그려도 결과가 같다.
// 파이프라인: 장면(서브프레임 누적 = 모션블러) → 블룸 → 비네트 → 필름 그레인(시드 고정)
const W = 1920, H = 1080, FPS = 30;

/* ── 박자 격자 ──
   박 k가 울리는 프레임 = (offset + k·60/BPM + drift(k))·FPS
   offset·BPM은 beat-sync-motion 스킬의 beat_grid.py로 측정한다. drift는 곡 후반 박이 밀릴 때만 넣는다. */
function makeGrid({ bpm, offset, fps = FPS, drift = () => 0 }) {
  const bt = 60 / bpm;
  const N = k => (offset + k * bt + drift(k)) * fps;                  // 박 k → 프레임(소수)
  const K = f => { let k = (f / fps - offset) / bt; for (let i = 0; i < 3; i++) k = (f / fps - offset - drift(k)) / bt; return k; };  // 프레임 → 박(소수)
  const snap = (f, div = 2) => N(Math.round(K(f) * div) / div);       // 가장 가까운 반 박(div=2) 격자로
  return { bt, N, K, snap, beatLen: bt * fps };
}

/* ── 수학 ── */
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, p) => a + (b - a) * p;
const seg = (f, a, b) => clamp((f - a) / (b - a));                    // 프레임 a~b 사이 진행률 0~1
const rgba = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
const rnd = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };   // 시드 고정 난수
const TAU = Math.PI * 2;
const E = {
  o2: p => 1 - (1 - p) * (1 - p), o3: p => 1 - Math.pow(1 - p, 3), o5: p => 1 - Math.pow(1 - p, 5),
  i2: p => p * p, i3: p => p * p * p,
  io: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
  s: p => p * p * (3 - 2 * p),
  expo: p => p >= 1 ? 1 : 1 - Math.pow(2, -10 * p),
  spring: (p, d = 5.5, w = 9) => p <= 0 ? 0 : p >= 1 ? 1 : 1 - Math.exp(-d * p) * Math.cos(w * p) * (1 - p * p * p),
};

/* ── 캔버스 ── */
const cv = document.getElementById('cv'), X = cv.getContext('2d');
const mkc = (w = W, h = H) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
const SB = mkc(), S = SB.getContext('2d');        // 장면 한 장
const AB = mkc(), A = AB.getContext('2d');        // 서브프레임 누적
const B1 = mkc(W / 4, H / 4), b1 = B1.getContext('2d');
const B2 = mkc(W / 8, H / 8), b2 = B2.getContext('2d');

/* ── 필름 그레인: 시드 고정이라 워커가 달라도 같은 결과 ── */
const GRAIN = [];
(function () {
  let s = 1234567; const r = () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  for (let k = 0; k < 6; k++) {
    const c = mkc(384, 384), g = c.getContext('2d'), im = g.createImageData(384, 384);
    for (let i = 0; i < im.data.length; i += 4) { const v = 128 + ((r() + r() + r() - 1.5) / 1.5) * 110; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
    g.putImageData(im, 0, 0); GRAIN.push(c);
  }
})();

/* ── 샷 목록: {a, b, draw(ctx, f), o:{samples, shutter, bloom, vig, grain}} — 프레임 a 이상 b 미만 ── */
const SHOTS = [];
const IMG = {}, NEED = [];
function loadImages(dir = 'assets/') {
  return Promise.all([...new Set(NEED)].map(id => new Promise(r => {
    const im = new Image(); im.onload = () => { IMG[id] = im; r(); }; im.onerror = () => { console.error('img fail', id); r(); }; im.src = dir + id + '.jpg';
  })));
}

function render(f) {
  const sh = SHOTS.find(x => f >= x.a && f < x.b) || SHOTS[SHOTS.length - 1], o = sh.o || {};
  const n = o.samples || 1, shutter = o.shutter ?? .5;
  A.clearRect(0, 0, W, H);
  for (let k = 0; k < n; k++) {                    // 모션블러: 셔터 구간 안 서브프레임 평균
    S.setTransform(1, 0, 0, 1, 0, 0); S.globalAlpha = 1; S.globalCompositeOperation = 'source-over'; S.filter = 'none';
    S.clearRect(0, 0, W, H); sh.draw(S, f + (k / n) * shutter);
    A.globalAlpha = 1 / (k + 1); A.drawImage(SB, 0, 0);
  }
  A.globalAlpha = 1;
  X.setTransform(1, 0, 0, 1, 0, 0); X.globalAlpha = 1; X.globalCompositeOperation = 'source-over'; X.filter = 'none';
  X.drawImage(AB, 0, 0);
  const bl = o.bloom ?? .5;                        // 블룸: 좁은 번짐 + 넓은 번짐
  if (bl > 0) {
    b1.filter = 'blur(5px) contrast(1.55) brightness(.92)'; b1.drawImage(AB, 0, 0, W / 4, H / 4);
    b2.filter = 'blur(9px) contrast(1.7) brightness(.9)'; b2.drawImage(AB, 0, 0, W / 8, H / 8);
    X.globalCompositeOperation = 'screen';
    X.globalAlpha = bl * .55; X.drawImage(B1, 0, 0, W, H);
    X.globalAlpha = bl * .6; X.drawImage(B2, 0, 0, W, H);
    X.globalCompositeOperation = 'source-over'; X.globalAlpha = 1;
  }
  const vg = o.vig ?? .5;                          // 비네트
  if (vg > 0) { const g = X.createRadialGradient(W / 2, H / 2, H * .35, W / 2, H / 2, H * 1.05); g.addColorStop(0, rgba(o.vigCol || [8, 3, 6], 0)); g.addColorStop(1, rgba(o.vigCol || [8, 3, 6], vg)); X.fillStyle = g; X.fillRect(0, 0, W, H); }
  const gr = o.grain ?? .1, fi = Math.round(f);   // 그레인: 프레임마다 다른 판·위치(결정적)
  if (gr > 0) {
    X.globalCompositeOperation = 'overlay'; X.globalAlpha = gr;
    const p = X.createPattern(GRAIN[fi % GRAIN.length], 'repeat');
    const ox = Math.floor(rnd(fi * 3.1) * 384), oy = Math.floor(rnd(fi * 7.7 + 5) * 384);
    X.translate(-ox, -oy); X.fillStyle = p; X.fillRect(0, 0, W + 384, H + 384); X.setTransform(1, 0, 0, 1, 0, 0);
    X.globalCompositeOperation = 'source-over'; X.globalAlpha = 1;
  }
}

let TOTAL = 0;
function seek(t) { render(Math.round(t * FPS)); return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1)))); }

// 미리보기: 브라우저에서 열면 실시간 재생(렌더러는 seek만 쓴다). ?t=12 로 특정 초에서 시작
function preview() {
  const t0 = performance.now() - (+new URLSearchParams(location.search).get('t') || 0) * 1000;
  const loop = () => { const t = ((performance.now() - t0) / 1000) % TOTAL; render(Math.round(t * FPS)); requestAnimationFrame(loop); };
  loop();
}
