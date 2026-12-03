"""
Scroll-controlled opening animation: the fund's line, drawn from the data.

As the reader scrolls, the fund's monthly value draws itself from June 2014 to October 2026 in the brand yellow, with
a soft fill under it, while a large counter follows the tip of the line from €1.00 to the final value. Three short
lines about the fund change on the left as it draws; at the end the market's line fades in so the gap is visible.

The iframe is pinned with position: sticky inside a taller box in the page, so the browser itself holds it still
(no shaking); the scroll position of that box drives the drawing, eased so it glides. On phones (under 640px) and
with reduced motion there is no pinning: the final picture is shown as it is.

Other openings stay available in app.py: HERO = 'code' (coin stacks) or 'video' (the AI-generated video).
"""
import json
import pandas as pd
import streamlit.components.v1 as components

TRACK = 1100          # px of scrolling over which the line draws


def render(beats, final_caption, growth, market, theme=None):
    # beats: three (headline_html, caption) pairs shown while the line draws; final_caption: shown at the end.
    # growth, market: monthly values of €1 (pandas Series on the same month-end index).
    # theme: page colours (bg, t1, t3, acc, acc_rgb, mkt); defaults to the dark look.
    th = dict(bg='#000000', t1='#F5F5F7', t2='#D1D1D6', t3='#8E8E93', t4='#636366', hair='rgba(255,255,255,0.12)',
              acc='#FFC93C', acc_rgb='255,201,60', mkt='rgba(235,235,245,0.62)') | (theme or {})
    start = growth.index[0] - pd.offsets.MonthEnd(1)
    g = pd.concat([pd.Series([1.0], index=[start]), growth])
    m = pd.concat([pd.Series([1.0], index=[start]), market])
    years = [(i, f'{d:%Y}') for i, d in enumerate(g.index) if d.month == 1 and d.year % 2 == 0]   # at each January
    payload = json.dumps({'beats': beats, 'final': final_caption, 'g': [round(float(v), 4) for v in g],
                          'm': [round(float(v), 4) for v in m], 'years': years, 'track': TRACK,
                          'first': f'{g.index[0]:%Y}',
                          'label': f'€1 invested in {g.index[0]:%B %Y} is now worth'})
    html = """
<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root { --display: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter Tight", "Inter", system-ui, sans-serif;
          --font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif; }
  html, body { margin: 0; padding: 0; background: __BG__; overflow: hidden; }
  #stage { position: relative; width: 100%; }
  #text { position: absolute; left: 0; top: 0; width: 40%; height: 100%; display: flex; flex-direction: column; justify-content: space-between; padding: 6px 0 2px 0; box-sizing: border-box; }
  #lbl { display: flex; align-items: center; gap: 8px; font-family: var(--font); font-size: 15px; font-weight: 500; color: __T3__; margin-bottom: 10px; }
  #lbl::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: __ACC__; box-shadow: 0 0 0 4px rgba(__ACCRGB__,0.18); }
  #count { display: flex; align-items: center; gap: 16px; font-family: var(--display); font-weight: 700; font-size: clamp(56px, 7.4vw, 88px); line-height: 1; letter-spacing: -0.045em;
           color: __T1__; font-feature-settings: "tnum" 1, "cv11" 1; font-variant-numeric: tabular-nums; white-space: nowrap; }
  #count .mult { font-family: var(--font); font-size: 17px; font-weight: 650; letter-spacing: 0; line-height: 1; color: __ACC__;
                 background: rgba(__ACCRGB__,0.14); padding: 7px 11px; border-radius: 999px; }
  #final { margin: 12px 0 0 0; font-family: var(--font); font-size: 17px; line-height: 1.4; color: __T3__;
            min-height: 1.4em; opacity: 0; transition: opacity 250ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  #beats { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 22px; }
  .beat { position: relative; padding-left: 20px; }
  .beat::before { content: ""; position: absolute; left: 0; top: 4px; bottom: 4px; width: 2px; border-radius: 1px;
                  background: __HAIR__; transition: background 250ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .beat h2 { margin: 0; font-family: var(--display); font-weight: 650; font-size: 26px; line-height: 1.15; letter-spacing: -0.02em;
             color: __T4__; transition: color 250ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .beat p { margin: 6px 0 0 0; font-family: var(--font); font-size: 16px; line-height: 1.45; color: __T4__; max-width: 400px;
            transition: color 250ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .beat.on::before { background: __ACC__; }
  .beat.on h2 { color: __T1__; }
  .beat.on p { color: __T2__; }
  .done .beat h2 { color: __T1__; }
  .done .beat p { color: __T3__; }
  .done #final { opacity: 1; }
  canvas { position: absolute; top: 0; display: block; }
  .narrow #text { position: static; width: 100%; height: auto; display: block; }
  .narrow #beats { margin-top: 28px; gap: 16px; }
  .narrow .beat h2 { font-size: 22px; }
  .narrow .beat p { font-size: 15px; }
  .narrow canvas { position: static; margin-top: 24px; }
  @media (prefers-reduced-motion: reduce) { .beat, .beat *, .beat::before, #final { transition: none !important; } }
</style></head><body>
<div id="stage"><div id="text"><div id="head"><div id="lbl"></div><div id="count"></div><p id="final"></p></div><ol id="beats"></ol></div><canvas id="cv"></canvas></div>
<script>
const P = __PAYLOAD__;
const ACC = '__ACC__', MKT = '__MKT__', SEC = '__T3__', BG = '__BG__';
const stage = document.getElementById('stage'), cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const countEl = document.getElementById('count'), beatsEl = document.getElementById('beats');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
document.getElementById('final').innerHTML = P.final;
document.getElementById('lbl').textContent = P.label;
const beats = P.beats.map(([h, c]) => {
  const d = document.createElement('li'); d.className = 'beat';
  d.innerHTML = '<h2>' + h + '</h2><p>' + c + '</p>'; beatsEl.appendChild(d); return d;
});
const N = P.g.length, lo = Math.min(...P.g, ...P.m), hi = Math.max(...P.g, ...P.m);
const fmt = v => '€' + v.toFixed(2);
function setCount(v, done) {
  countEl.innerHTML = '<span>' + fmt(v) + '</span><span class="mult">' + v.toFixed(1) + '×</span>';
}

let host = null;
try { host = window.parent; void host.document.body; } catch (e) { host = null; }
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let W = 0, H = 0, dpr = 1, narrow = false, header = 0, stageH = 0, G = {};

function layout() {
  W = window.innerWidth; dpr = window.devicePixelRatio || 1;
  const vh = host ? host.innerHeight : 800;
  const hd = host && host.document.querySelector('header[data-testid="stHeader"]');
  header = hd ? Math.max(0, hd.getBoundingClientRect().bottom) : 0;
  narrow = W < 640; document.body.classList.toggle('narrow', narrow);
  let cw, cx;
  if (narrow) { cw = W; cx = 0; H = 240; }
  else { cw = Math.round(W * 0.56); cx = W - cw; H = Math.round(clamp(vh - header - 64, 460, 560)); }
  cv.style.left = narrow ? '0px' : cx + 'px'; cv.style.width = cw + 'px'; cv.style.height = H + 'px';
  cv.width = Math.round(cw * dpr); cv.height = Math.round(H * dpr);
  G = {w: cw, h: H, l: 0, r: cw - 100, t: 16, b: H - 32};
  const pinned = host && window.frameElement && !narrow && !reduced;
  stageH = narrow ? document.getElementById('text').offsetHeight + 24 + H : H;
  stage.style.height = stageH + 'px';
  if (host && window.frameElement) {
    const fe = window.frameElement, box = fe.parentElement;
    if (pinned) {
      box.style.setProperty('height', (P.track + stageH) + 'px', 'important');
      box.style.setProperty('min-height', (P.track + stageH) + 'px', 'important');
      Object.assign(fe.style, {position: 'sticky', top: (header + 24) + 'px', height: stageH + 'px', display: 'block'});
    } else {
      box.style.removeProperty('height'); box.style.removeProperty('min-height');
      Object.assign(fe.style, {position: 'static', height: stageH + 'px', display: 'block'});
      box.style.setProperty('height', stageH + 'px', 'important');
    }
  }
  drawn = -1;
}

const X = i => G.l + (G.r - G.l) * i / (N - 1);
const Y = v => G.b - (G.b - G.t) * (v - lo * 0.96) / (hi * 1.02 - lo * 0.96);

function path(series, upto) {
  const n = Math.floor(upto), q = upto - n;
  ctx.beginPath(); ctx.moveTo(X(0), Y(series[0]));
  for (let i = 1; i <= n; i++) ctx.lineTo(X(i), Y(series[i]));
  let ex = X(n), ey = Y(series[n]);
  if (n < N - 1 && q > 0) { ex = X(n) + (X(n + 1) - X(n)) * q; ey = Y(series[n] + (series[n + 1] - series[n]) * q); ctx.lineTo(ex, ey); }
  return [ex, ey];
}

let drawn = -1;
function draw(k) {                       // k: 0 → 1 over the whole animation
  if (Math.abs(k - drawn) < 1e-4) return; drawn = k;
  const lk = clamp(k / 0.8, 0, 1), upto = lk * (N - 1), mk = clamp((k - 0.8) / 0.15, 0, 1);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, G.w, G.h);
  ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  // market line, fading in at the end
  if (mk > 0) {
    ctx.globalAlpha = mk; path(P.m, N - 1); ctx.strokeStyle = MKT; ctx.lineWidth = 1.5; ctx.stroke(); ctx.globalAlpha = 1;
  }
  // the fund: soft fill under the line, then the line
  if (upto > 0) {
    const [ex, ey] = path(P.g, upto);
    ctx.lineTo(ex, G.b); ctx.lineTo(X(0), G.b); ctx.closePath();
    const grad = ctx.createLinearGradient(0, G.t, 0, G.b);
    grad.addColorStop(0, 'rgba(__ACCRGB__,0.22)'); grad.addColorStop(1, 'rgba(__ACCRGB__,0)');
    ctx.fillStyle = grad; ctx.fill();
    path(P.g, upto); ctx.strokeStyle = ACC; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.beginPath(); ctx.arc(ex, ey, 4, 0, Math.PI * 2); ctx.fillStyle = ACC; ctx.fill();
    ctx.lineWidth = 2; ctx.strokeStyle = BG; ctx.stroke();
    const n = Math.floor(upto), q = upto - n;
    setCount(n < N - 1 ? P.g[n] + (P.g[n + 1] - P.g[n]) * q : P.g[N - 1]);
  } else setCount(1);
  // end labels once the market is in
  ctx.font = '600 12px ' + getComputedStyle(document.body).getPropertyValue('--font');
  ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
  if (mk > 0) {
    let yf = Y(P.g[N - 1]), ym = Y(P.m[N - 1]);
    if (Math.abs(yf - ym) < 16) ym = yf + 16;
    ctx.globalAlpha = mk; ctx.fillStyle = ACC; ctx.fillText(fmt(P.g[N - 1]), X(N - 1) + 10, yf);
    ctx.fillStyle = MKT; ctx.fillText('Market ' + fmt(P.m[N - 1]), X(N - 1) + 10, ym); ctx.globalAlpha = 1;
  }
  // years, appearing as the line reaches them
  ctx.font = '500 12px ' + getComputedStyle(document.body).getPropertyValue('--font');
  ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic'; ctx.fillStyle = SEC;
  ctx.globalAlpha = clamp(upto / 3, 0, 1); ctx.textAlign = 'left'; ctx.fillText(P.first, X(0), G.h - 8); ctx.textAlign = 'center';
  for (const [i, label] of P.years) {
    if (narrow && Number(label) % 4 !== 2) continue;
    ctx.globalAlpha = clamp((upto - i) / 6, 0, 1);
    ctx.fillText(label, X(i), G.h - 8);
  }
  ctx.globalAlpha = 1;
}

function text(k) {
  // each line owns a slice of the drawing and is highlighted while the line draws through it; at the end all three
  // stay as a summary under the final figure
  const ends = [0.27, 0.53, 0.8];
  const active = ends.findIndex(e => k < e);
  beats.forEach((el, i) => el.classList.toggle('on', i === active));
  document.getElementById('text').classList.toggle('done', active === -1);
}
function staticFinal() { text(1); draw(1); }

function cleanup() {
  try { const fe = window.frameElement; if (!fe) return;
        fe.parentElement.style.removeProperty('height'); fe.parentElement.style.removeProperty('min-height'); } catch (e) {}
}
window.addEventListener('pagehide', cleanup); window.addEventListener('unload', cleanup);

let cur = 0, target = 0, first = true;
function setup() {
  layout();
  if (narrow || reduced || !host || !window.frameElement) { staticFinal(); layout(); staticFinal(); }
  else { drawn = -1; draw(cur); text(cur); }
}
setup();
window.addEventListener('resize', setup);
if (host) { try { host.addEventListener('resize', setup); } catch (e) {} }
if (document.fonts) document.fonts.ready.then(() => { drawn = -1; if (narrow || reduced) staticFinal(); else draw(cur); });

if (host && window.frameElement && !reduced) {
  const box = window.frameElement.parentElement;
  (function tick() {
    if (!narrow) {
      const top = box.getBoundingClientRect().top;
      target = clamp(((header + 24) - top) / P.track, 0, 1) / 0.92;   // the end holds for the last 8% of the scroll
      target = Math.min(1, target);
      if (first) { cur = target; first = false; }              // on (re)load, start where the reader already is
      cur += (target - cur) * 0.14;
      if (Math.abs(target - cur) < 0.0008) cur = target;
      draw(cur); text(cur);
    }
    requestAnimationFrame(tick);
  })();
}
</script></body></html>""".replace('__PAYLOAD__', payload)
    for k, v in {'__BG__': th['bg'], '__T1__': th['t1'], '__T2__': th['t2'], '__T3__': th['t3'], '__T4__': th['t4'],
                 '__HAIR__': th['hair'], '__ACC__': th['acc'],
                 '__ACCRGB__': th['acc_rgb'], '__MKT__': th['mkt']}.items():
        html = html.replace(k, v)
    components.html(html, height=540, scrolling=False)
