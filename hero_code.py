"""
Scroll-controlled opening animation, drawn in code.

Thirteen stacks of brand-yellow coins rise, one for each June from 2014 to 2025 plus October 2026. Each stack is as
tall as the value of €1 invested in the base case at that date (one coin = €0.05), so the picture is the fund's real
track record, including the 2020 dip. Once the stacks are up, a line traces the month-by-month value across their tops.

Everything is drawn on a canvas from the data, so it is sharp at any size and always matches the notebook. The scroll
handling (pinning the iframe with position: sticky, easing towards the scroll position, cleaning up on exit) and the
count-up of the headline figures are the same as in hero.py, the video version, which stays available: set
HERO = 'video' in app.py to go back to it.
"""
import json
import numpy as np
import pandas as pd
import streamlit.components.v1 as components

TRACK = 2000          # px of scrolling over which the animation plays
COIN = 0.05           # € per coin
T_STACKS = 3.7        # seconds (of the virtual timeline) by which the last stack is complete
T_LINE = (3.75, 5.0)  # the line is drawn over this interval
T_END = 5.3           # length of the virtual timeline


def stack_points(growth):
    """The value of €1 at each June from the start, plus the latest month. Returns (labels, values, dates)."""
    g = growth.copy()
    start = g.index[0] - pd.offsets.MonthEnd(1)                 # the month before the first return: €1.00
    g = pd.concat([pd.Series([1.0], index=[start]), g])
    june = g[g.index.month == 6]
    if june.index[-1] != g.index[-1]:
        june = june[june.index < g.index[-1] - pd.DateOffset(months=6)]   # keep the last June only if >6m before the end
        june = pd.concat([june, g.iloc[[-1]]])
    return [f'{d:%Y}' for d in june.index], [float(v) for v in june.values], list(june.index), g


def render(beats, growth):
    # beats: list of (start_second, end_second, headline_html, caption) on the 0-T_END timeline; the last one stays.
    # growth: monthly value of €1 in the base case (a pandas Series indexed by month-end).
    labels, values, dates, g = stack_points(growth)
    # Position of every month along the row of stacks (0 = first stack, 1 = second, ...), interpolated by date
    anchors = [d.value for d in dates]
    pos = np.interp([d.value for d in g.index], anchors, np.arange(len(dates)))
    path = [[round(p, 4), round(float(v), 4)] for p, v in zip(pos, g.values)]
    payload = json.dumps({'beats': beats, 'labels': labels, 'values': values, 'path': path, 'coin': COIN,
                          'track': TRACK, 'tStacks': T_STACKS, 'tLine': T_LINE, 'tEnd': T_END})
    html = """
<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500&display=swap" rel="stylesheet">
<style>
  html, body { margin: 0; padding: 0; background: #2B2D31; overflow: hidden; height: 100%; }
  #stage { position: relative; width: 100%; height: 100%; }
  canvas { position: absolute; top: 0; left: 0; width: 100%; }
  #frame { position: absolute; top: 0; }
  .beat { position: absolute; left: 1%; top: 46%; width: 33%; opacity: 0; will-change: opacity, transform; }
  .beat h2 { margin: 0; font-family: 'Inter Tight', sans-serif; font-weight: 700; color: #FFFFFF;
             font-size: 2.35em; line-height: 1.06; letter-spacing: -0.025em; }
  .beat h2 em { font-style: normal; color: #FFC93C; }
  .beat p { margin: 0.8em 0 0 0; font-family: 'Inter', sans-serif; font-weight: 400; color: #9A9CA1;
            font-size: 0.95em; line-height: 1.5; letter-spacing: 0.005em; }
  .narrow .beat { left: 0; width: 100%; top: calc(100% + 14px); }
  .narrow .beat h2 { font-size: 1.75em; }
</style></head><body>
<div id="stage"><canvas id="cv"></canvas><div id="frame"></div></div>
<script>
const P = __PAYLOAD__;
const cv = document.getElementById('cv'), ctx = cv.getContext('2d'), frame = document.getElementById('frame');
const beats = P.beats.map(([a, b, head, cap], i) => {
  const d = document.createElement('div'); d.className = 'beat';
  d.innerHTML = '<h2>' + head + '</h2>' + (cap ? '<p>' + cap + '</p>' : ''); frame.appendChild(d);
  return {a, b: i === P.beats.length - 1 ? 1e9 : b, el: d};
});
const N = P.values.length, coins = P.values.map(v => Math.max(1, Math.round(v / P.coin)));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const easeOut = k => 1 - Math.pow(1 - k, 3), easeInOut = k => k < 0.5 ? 4*k*k*k : 1 - Math.pow(-2*k + 2, 3) / 2;
// Small fixed offsets so the stacks look hand-placed rather than machine-perfect
const jitter = []; let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
for (let i = 0; i < N; i++) { jitter.push([]); for (let k = 0; k < coins[i]; k++) jitter[i].push([(rnd() - 0.5) * 1.3, Math.floor(rnd() * 3)]); }

let host = null;
try { host = window.parent; void host.document.body; } catch (e) { host = null; }

// --- geometry -----------------------------------------------------------------------------------------
let W = 0, H = 0, dpr = 1, narrow = false, header = 0, stageH = 600, G = {};
let sprites = [];
function layout() {
  W = window.innerWidth; dpr = window.devicePixelRatio || 1;
  const vh = host ? host.innerHeight : 800;
  const hd = host && host.document.querySelector('header[data-testid="stHeader"]');
  header = hd ? Math.max(0, hd.getBoundingClientRect().bottom) : 0;
  narrow = W < 640; document.body.classList.toggle('narrow', narrow);
  let fx, fw;
  if (narrow) { H = Math.round(Math.min(W * 0.95, vh - header - 230)); fw = W; fx = 0; stageH = H + 200; }
  else { H = Math.round(Math.min(W * 9 / 16, vh - header - 40, 760)); fw = Math.round(H * 16 / 9); fx = Math.round((W - fw) / 2); stageH = H; }
  Object.assign(frame.style, {left: fx + 'px', width: fw + 'px', height: H + 'px',
                              fontSize: (narrow ? 16 : Math.max(11, Math.min(18, fw / 60))) + 'px'});
  // The chart sits on the right of the frame (left of it is the text); on phones it takes the full width
  const x0 = narrow ? fx + fw * 0.06 : fx + fw * 0.40, x1 = narrow ? fx + fw * 0.94 : fx + fw * 0.955;
  const step = (x1 - x0) / N, cw = step * 0.74;              // coin width
  const base = H * (narrow ? 0.88 : 0.85), top = H * 0.10;
  const ry = cw * 0.2;                                        // half-height of the coin face (the perspective)
  const peak = Math.max(...P.path.map(p => p[1]), ...P.values);
  const unit = (base - top - ry * 2 - 14) / peak;            // px per €1
  const t = unit * P.coin;                                    // coin thickness
  G = {x0, x1, step, cw, base, top, ry, unit, t, cx: i => x0 + step * (i + 0.5)};
  cv.style.height = H + 'px'; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  sprites = [0, 1, 2].map(makeCoin);
  if (host && window.frameElement) {
    const fe = window.frameElement, box = fe.parentElement;
    box.style.setProperty('height', (P.track + stageH) + 'px', 'important');
    box.style.setProperty('min-height', (P.track + stageH) + 'px', 'important');
    Object.assign(fe.style, {position: 'sticky', top: (header + 20) + 'px', height: stageH + 'px', display: 'block'});
  }
  drawn = -1;
}

// --- one coin, drawn once into an off-screen canvas in three slightly different shades ------------------
function makeCoin(v) {
  const {cw, ry, t} = G, pad = 2;
  const c = document.createElement('canvas');
  c.width = Math.ceil((cw + pad * 2) * dpr); c.height = Math.ceil((ry * 2 + t + pad * 2) * dpr);
  const x = c.getContext('2d'); x.scale(dpr, dpr);
  const cx = pad + cw / 2, cy = pad + ry, rx = cw / 2, sh = [0, 0.05, -0.05][v];
  // edge (the side of the coin): a horizontal metallic gradient
  const side = x.createLinearGradient(cx - rx, 0, cx + rx, 0);
  side.addColorStop(0, '#6E500D'); side.addColorStop(0.12, '#A87A16'); side.addColorStop(0.32 + sh, '#F2BE3A');
  side.addColorStop(0.44 + sh, '#FFE48A'); side.addColorStop(0.56 + sh, '#FFC93C'); side.addColorStop(0.82, '#B98519');
  side.addColorStop(1, '#5E440B');
  x.fillStyle = side; x.beginPath();
  x.ellipse(cx, cy + t, rx, ry, 0, 0, Math.PI); x.lineTo(cx - rx, cy); x.ellipse(cx, cy, rx, ry, 0, Math.PI, 0, true);
  x.closePath(); x.fill();
  // milled ridges on the edge
  x.save(); x.clip(); x.globalAlpha = 0.16; x.strokeStyle = '#3A2A05'; x.lineWidth = 0.6;
  for (let a = 0.08; a < Math.PI; a += 0.13) { const px = cx - rx * Math.cos(a); x.beginPath(); x.moveTo(px, cy); x.lineTo(px, cy + t + ry * Math.sin(a)); x.stroke(); }
  x.restore();
  // thin dark line where this coin meets the one below
  x.strokeStyle = 'rgba(40,28,4,0.55)'; x.lineWidth = 0.8; x.beginPath(); x.ellipse(cx, cy + t, rx, ry, 0, 0.05, Math.PI - 0.05); x.stroke();
  // face
  const face = x.createRadialGradient(cx - rx * 0.3, cy - ry * 0.5, rx * 0.05, cx, cy, rx * 1.05);
  face.addColorStop(0, '#FFF0BE'); face.addColorStop(0.45, '#FFD45E'); face.addColorStop(1, '#E0A526');
  x.fillStyle = face; x.beginPath(); x.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); x.fill();
  // raised rim and inner field
  x.strokeStyle = 'rgba(150,104,14,0.85)'; x.lineWidth = Math.max(0.7, cw * 0.025);
  x.beginPath(); x.ellipse(cx, cy, rx * 0.8, ry * 0.8, 0, 0, Math.PI * 2); x.stroke();
  x.strokeStyle = 'rgba(255,244,205,0.7)'; x.lineWidth = 0.7;
  x.beginPath(); x.ellipse(cx, cy + 0.6, rx * 0.8, ry * 0.8, 0, 0.15 * Math.PI, 0.85 * Math.PI); x.stroke();
  x.strokeStyle = 'rgba(255,240,190,0.5)'; x.lineWidth = 0.8;
  x.beginPath(); x.ellipse(cx, cy, rx - 0.5, ry - 0.5, 0, Math.PI * 1.05, Math.PI * 1.95); x.stroke();
  return {c, ox: cx, oy: cy};
}

// --- timeline -----------------------------------------------------------------------------------------
const dur = 0.95, gap = (P.tStacks - dur) / Math.max(1, N - 1);
const stackK = (i, t) => easeOut(clamp((t - i * gap) / dur, 0, 1));      // 0 → 1 as stack i grows
const lineK = t => easeInOut(clamp((t - P.tLine[0]) / (P.tLine[1] - P.tLine[0]), 0, 1));

function lineXY(p) {
  const {cx, base, unit, ry} = G;
  return [cx(0) + p[0] * G.step, base - p[1] * unit - ry * 2 - 7];
}

let drawn = -1;
function draw(t) {
  if (Math.abs(t - drawn) < 1e-4) return; drawn = t;
  const {base, cw, ry, t: th, cx} = G, s = dpr;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height); ctx.setTransform(s, 0, 0, s, 0, 0);
  const all = stackK(N - 1, t);
  // warm light behind the chart, growing with the stacks
  const gx = (G.x0 + G.x1) / 2, glow = ctx.createRadialGradient(gx, base - (base - G.top) * 0.45, 10, gx, base - (base - G.top) * 0.45, (G.x1 - G.x0) * 0.62);
  glow.addColorStop(0, 'rgba(255,201,60,' + (0.035 + 0.035 * all).toFixed(3) + ')'); glow.addColorStop(1, 'rgba(255,201,60,0)');
  ctx.fillStyle = glow; ctx.fillRect(G.x0 - 200, 0, G.x1 - G.x0 + 400, H);
  // floor line
  const fl = ctx.createLinearGradient(G.x0, 0, G.x1, 0);
  fl.addColorStop(0, 'rgba(217,218,220,0)'); fl.addColorStop(0.1, 'rgba(217,218,220,0.14)'); fl.addColorStop(0.9, 'rgba(217,218,220,0.14)'); fl.addColorStop(1, 'rgba(217,218,220,0)');
  ctx.fillStyle = fl; ctx.fillRect(G.x0 - G.step * 0.2, base + ry + 0.5, G.x1 - G.x0 + G.step * 0.4, 1);

  ctx.font = '500 ' + (narrow ? 10.5 : Math.max(10, Math.min(12.5, G.step * 0.27))) + 'px Inter, sans-serif';
  ctx.textAlign = 'center'; ctx.textBaseline = 'top';
  for (let i = 0; i < N; i++) {
    const k = stackK(i, t), x = cx(i);
    const appear = clamp((t - i * gap) / 0.25, 0, 1);
    if (appear <= 0) continue;
    // soft shadow on the floor
    ctx.save(); ctx.globalAlpha = appear * 0.55;
    const sg = ctx.createRadialGradient(x, base + ry * 0.4, 1, x, base + ry * 0.4, cw * 0.75);
    sg.addColorStop(0, 'rgba(0,0,0,0.55)'); sg.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = sg; ctx.beginPath(); ctx.ellipse(x, base + ry * 0.4, cw * 0.75, ry * 1.5, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    // coins: the settled ones, then the one on its way down
    const n = coins[i], f = k * n, full = Math.floor(f + 1e-6);
    for (let c = 0; c < Math.min(full, n); c++) {
      const [jx, v] = jitter[i][c], sp = sprites[v];
      ctx.drawImage(sp.c, x - sp.ox + jx, base - (c + 1) * th - sp.oy, sp.c.width / s, sp.c.height / s);
    }
    if (full < n && f - full > 0.001) {
      const q = f - full, [jx, v] = jitter[i][full], sp = sprites[v];
      ctx.save(); ctx.globalAlpha = clamp(q * 2.2, 0, 1);
      ctx.drawImage(sp.c, x - sp.ox + jx, base - (full + 1) * th - sp.oy - (1 - q) * th * 5, sp.c.width / s, sp.c.height / s);
      ctx.restore();
    }
    // year under the stack
    const show = narrow ? (i === 0 || i === N - 1 || i === Math.round((N - 1) / 2)) : true;
    if (show) {
      ctx.globalAlpha = appear; ctx.fillStyle = i === N - 1 ? '#D9DADC' : '#9A9CA1';
      ctx.fillText(P.labels[i], x, base + ry + 10); ctx.globalAlpha = 1;
    }
  }

  // the month-by-month line across the tops of the stacks
  const lk = lineK(t);
  if (lk > 0) {
    const pts = P.path, m = (pts.length - 1) * lk, last = Math.floor(m);
    const trace = () => {
      // through the midpoints between months, with each month as a control point: smooth corners, same data
      const xy = pts.slice(0, last + 1).map(lineXY);
      if (last < pts.length - 1) {
        const a = lineXY(pts[last]), b = lineXY(pts[last + 1]), q = m - last;
        xy.push([a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q]);
      }
      ctx.beginPath(); ctx.moveTo(xy[0][0], xy[0][1]);
      for (let j = 1; j < xy.length - 1; j++) {
        const mx = (xy[j][0] + xy[j + 1][0]) / 2, my = (xy[j][1] + xy[j + 1][1]) / 2;
        ctx.quadraticCurveTo(xy[j][0], xy[j][1], mx, my);
      }
      const e = xy[xy.length - 1]; ctx.lineTo(e[0], e[1]);
      return e;
    };
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.save(); ctx.shadowColor = 'rgba(255,201,60,0.85)'; ctx.shadowBlur = 10;
    ctx.strokeStyle = 'rgba(255,214,102,0.9)'; ctx.lineWidth = 2.2; trace(); ctx.stroke(); ctx.restore();
    ctx.strokeStyle = '#FFF3CC'; ctx.lineWidth = 1.2; const [ex, ey] = trace(); ctx.stroke();
    // the moving end point
    const halo = ctx.createRadialGradient(ex, ey, 0, ex, ey, 16);
    halo.addColorStop(0, 'rgba(255,214,102,0.55)'); halo.addColorStop(1, 'rgba(255,214,102,0)');
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(ex, ey, 16, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#FFF8E1'; ctx.beginPath(); ctx.arc(ex, ey, 3.4, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#FFC93C'; ctx.lineWidth = 1.4; ctx.stroke();
  }
}

function text(t) {
  const f = 0.3;
  for (const b of beats) {
    const inn = clamp((t - b.a) / f, 0, 1), out = clamp((b.b - t) / f, 0, 1), o = Math.min(inn, out);
    const dy = inn < 1 ? (1 - inn) * 18 : -(1 - out) * 18;
    b.el.style.opacity = o.toFixed(3);
    b.el.style.transform = 'translateY(calc(' + (narrow ? '0px' : '-50%') + ' + ' + dy.toFixed(1) + 'px))';
    b.el.style.filter = o < 1 ? 'blur(' + ((1 - o) * 4).toFixed(2) + 'px)' : 'none';
  }
}

function cleanup() {
  try {
    const fe = window.frameElement; if (!fe) return;
    fe.parentElement.style.removeProperty('height'); fe.parentElement.style.removeProperty('min-height');
  } catch (e) {}
}
window.addEventListener('pagehide', cleanup); window.addEventListener('unload', cleanup);

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// --- count-up of the headline figures further down the page, once, the first time they are seen ----------
if (host && !reduced) {
  try {
    const doc = host.document, seen = new WeakSet();
    const fmt = v => '€' + v.toFixed(2);
    const io = new host.IntersectionObserver(entries => {
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        io.unobserve(e.target);
        const el = e.target, end = parseFloat(el.dataset.end), t0 = performance.now(), d = 1200;
        (function step() {
          const k = Math.min(1, (performance.now() - t0) / d), ease = 1 - Math.pow(1 - k, 3);
          el.textContent = fmt(1 + (end - 1) * ease);
          if (k < 1) requestAnimationFrame(step); else host.__pprCounted = true;
        })();
      }
    }, {threshold: 0.8});
    const watch = setInterval(() => {
      if (host.__pprCounted) { clearInterval(watch); return; }
      for (const el of doc.querySelectorAll('.ledger-fig .big')) {
        if (seen.has(el)) continue;
        const v = parseFloat(el.textContent.replace(/[^0-9.]/g, ''));
        if (!(v > 1)) continue;
        seen.add(el); el.dataset.end = v; el.textContent = fmt(1);
        io.observe(el);
      }
    }, 200);
  } catch (e) {}
}

let cur = 0, target = 0;
layout();
const relayout = () => { layout(); draw(cur + 1e-3); };
window.addEventListener('resize', relayout);
if (host) { try { host.addEventListener('resize', relayout); } catch (e) {} }
if (document.fonts) document.fonts.ready.then(() => { drawn = -1; draw(cur); });

if (host && window.frameElement && !reduced) {
  const box = window.frameElement.parentElement;
  (function tick() {
    const top = box.getBoundingClientRect().top;
    const p = clamp(((header + 20) - top) / P.track, 0, 1);
    target = Math.min(1, p / 0.88) * P.tEnd;
    cur += (target - cur) * 0.14;
    if (Math.abs(target - cur) < 0.0015) cur = target;
    draw(cur); text(cur);
    requestAnimationFrame(tick);
  })();
} else {
  const t0 = performance.now();
  (function play() {
    cur = reduced ? P.tEnd : Math.min(P.tEnd, (performance.now() - t0) / 1000);
    draw(cur); text(cur);
    if (cur < P.tEnd) requestAnimationFrame(play);
  })();
}
</script></body></html>""".replace('__PAYLOAD__', payload)
    components.html(html, height=600, scrolling=False)
