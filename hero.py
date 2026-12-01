"""
Scroll-controlled opening animation: the video's frames (static/hero/f001.webp ... f190.webp) are drawn on a canvas,
and the frame shown follows the reader's scrolling, with short lines of text appearing as the columns of coins rise.

Streamlit shows custom HTML inside an iframe, so the script measures the iframe's position in the app page
(window.frameElement) to know how far the reader has scrolled. If that is not possible, the animation simply plays
once on its own.
"""
import json
import streamlit.components.v1 as components

N_FRAMES, FPS = 190, 24
TRACK_HEIGHT = 2300                    # px of scrolling over which the animation plays


def render(beats, note):
    # beats: list of (start_second, end_second, html); the last beat stays on screen until the end.
    payload = json.dumps({'beats': beats, 'n': N_FRAMES, 'fps': FPS, 'track': TRACK_HEIGHT})
    html = f"""
<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">
<style>
  html, body {{ margin: 0; padding: 0; background: #fbf8f3; overflow: hidden; }}
  #track {{ position: relative; height: {TRACK_HEIGHT}px; }}
  #stage {{ position: absolute; top: 0; left: 0; right: 0; height: 620px; overflow: hidden; border-radius: 4px;
           background: #e9d6b9; will-change: transform; }}
  canvas {{ position: absolute; top: 0; left: 0; width: 100%; height: var(--img-h, 100%); }}
  .beat {{ position: absolute; left: 4%; top: 7%; max-width: min(30rem, 46%); padding: 0.9rem 1.1rem;
           background: rgba(251, 248, 243, 0.78); backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(3px);
           border-left: 3px solid #b08a3c; color: #26231f; font-family: 'Source Sans 3', sans-serif;
           font-size: 1.12rem; line-height: 1.5; opacity: 0; transform: translateY(8px);
           transition: opacity 0.35s ease, transform 0.35s ease; pointer-events: none; }}
  .beat.on {{ opacity: 1; transform: none; }}
  .beat .big {{ font-family: 'Source Serif 4', Georgia, serif; font-size: 2.6rem; line-height: 1.1;
                font-variant-numeric: tabular-nums; display: block; margin-bottom: 0.3rem; }}
  .beat .small {{ display: block; font-size: 0.85rem; color: #6b665e; margin-top: 0.5rem; }}
  #hint {{ position: absolute; left: 50%; bottom: 4%; transform: translateX(-50%); font-family: 'Source Sans 3', sans-serif;
           font-size: 0.85rem; letter-spacing: 0.08em; text-transform: uppercase; color: #26231f;
           background: rgba(251, 248, 243, 0.7); padding: 0.3rem 0.8rem; border-radius: 99px; transition: opacity 0.4s; }}
  #note {{ position: absolute; right: 1.2%; bottom: 2.5%; font-family: 'Source Sans 3', sans-serif; font-size: 0.72rem;
           color: rgba(38, 35, 31, 0.65); }}
  /* Phones: the picture on top, the text underneath it */
  .narrow #stage {{ background: #fbf8f3; }}
  .narrow .beat {{ top: calc(var(--img-h) + 10px); left: 0; right: 0; max-width: none; font-size: 1rem;
                   background: none; backdrop-filter: none; -webkit-backdrop-filter: none; }}
  .narrow .beat .big {{ font-size: 1.9rem; }}
  .narrow #note {{ top: calc(var(--img-h) - 1.3rem); bottom: auto; }}
  .narrow #hint {{ top: calc(var(--img-h) - 2.6rem); bottom: auto; }}
</style></head><body>
<div id="track"><div id="stage">
  <canvas id="cv"></canvas>
  <div id="beats"></div>
  <div id="hint">Scroll</div>
  <div id="note">{note}</div>
</div></div>
<script>
const P = {payload};
const stage = document.getElementById('stage'), cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const hint = document.getElementById('hint'), box = document.getElementById('beats');
const beats = P.beats.map(([a, b, html], i) => {{
  const d = document.createElement('div'); d.className = 'beat'; d.innerHTML = html; box.appendChild(d);
  return {{a, b: i === P.beats.length - 1 ? 1e9 : b, el: d}};
}});

// Where the frames are served from (Streamlit static serving, relative to the app page)
let base, host = null;
try {{ host = window.parent; base = new URL('app/static/hero/', host.location.href).href; }}
catch (e) {{ host = null; base = '../app/static/hero/'; }}

const imgs = new Array(P.n), ready = new Array(P.n).fill(false);
function load(i) {{
  if (imgs[i]) return;
  const im = new Image(); im.decoding = 'async';
  im.onload = () => {{ ready[i] = true; if (i === want) draw(i); }};
  im.src = base + 'f' + String(i + 1).padStart(3, '0') + '.webp'; imgs[i] = im;
}}
// Load a coarse set first (every 8th frame), then fill in the rest
for (let i = 0; i < P.n; i += 8) load(i);
setTimeout(() => {{ for (let i = 0; i < P.n; i++) load(i); }}, 300);

let want = 0, shown = -1, stageH = 620;
function nearestReady(i) {{
  for (let d = 0; d < P.n; d++) {{ if (ready[i - d]) return i - d; if (ready[i + d]) return i + d; }}
  return -1;
}}
function draw(i) {{
  const j = nearestReady(i); if (j < 0 || j === shown) return;
  const im = imgs[j], W = cv.width, H = cv.height;
  const s = Math.max(W / im.naturalWidth, H / im.naturalHeight);          // cover the stage
  const w = im.naturalWidth * s, h = im.naturalHeight * s;
  ctx.drawImage(im, (W - w) / 2, (H - h) / 2, w, h); shown = j;
}}
function resize() {{
  const vh = host ? host.innerHeight : window.innerHeight;
  const headerEl = host && host.document.querySelector('header[data-testid="stHeader"]');
  const header = headerEl ? Math.max(0, headerEl.getBoundingClientRect().bottom) : 0;
  const narrow = window.innerWidth < 640;
  document.body.classList.toggle('narrow', narrow);
  let imgH;
  if (narrow) {{ imgH = Math.round(window.innerWidth * 9 / 16); stageH = imgH + 190; }}   // room for the text below
  else {{ stageH = imgH = Math.round(Math.min(window.innerWidth * 9 / 16, vh - header - 24, 760)); }}
  stage.style.height = stageH + 'px'; stage.style.setProperty('--img-h', imgH + 'px');
  const dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(window.innerWidth * dpr); cv.height = Math.round(imgH * dpr); shown = -1; draw(want);
  return header;
}}
function show(t) {{
  for (const b of beats) b.el.classList.toggle('on', t >= b.a && t < b.b);
  hint.style.opacity = t < 0.15 ? 1 : 0;
}}

let header = resize();
window.addEventListener('resize', () => {{ header = resize(); }});
if (host) {{ try {{ host.addEventListener('resize', () => {{ header = resize(); }}); }} catch (e) {{}} }}

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
if (host && window.frameElement && !reduced) {{
  // Scroll-controlled: pin the stage while the iframe scrolls past, and pick the frame from the progress
  const travel = P.track - stageH;
  (function tick() {{
    const top = window.frameElement.getBoundingClientRect().top;
    const y = Math.min(Math.max(header + 12 - top, 0), P.track - stageH);
    stage.style.transform = 'translateY(' + y + 'px)';
    const p = y / (P.track - stageH);
    want = Math.min(P.n - 1, Math.round(Math.min(p / 0.85, 1) * (P.n - 1)));   // last 15% of the scroll holds the final frame
    draw(want); show(want / P.fps);
    requestAnimationFrame(tick);
  }})();
}} else {{
  // Fallback: play once on its own
  const t0 = performance.now();
  (function play() {{
    const t = (performance.now() - t0) / 1000;
    want = Math.min(P.n - 1, Math.floor(t * P.fps)); draw(want); show(reduced ? 99 : t);
    if (want < P.n - 1 && !reduced) requestAnimationFrame(play); else {{ want = P.n - 1; draw(want); show(99); }}
  }})();
}}
</script></body></html>"""
    components.html(html, height=TRACK_HEIGHT, scrolling=False)
