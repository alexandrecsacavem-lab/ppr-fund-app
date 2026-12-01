"""
Scroll-controlled opening animation.

The frames of the coin video (static/hero/f001.webp ... f141.webp) are drawn on a canvas, and the frame shown follows
the reader's scrolling. Lines of text appear in the empty space above the coins, and a year with the fund's value
appears under each stack as it rises. The video's background was replaced, frame by frame, with the page colour (#2B2D31), so it does not sit in a box.

Streamlit shows custom HTML inside an iframe, so the script measures the iframe's position in the app page
(window.frameElement) to know how far the reader has scrolled. If that is not possible, the animation plays once.
"""
import json
import streamlit.components.v1 as components

N_FRAMES, FPS = 161, 24                # frames 1-161 of the video (it ends once the line is drawn)
TRACK_HEIGHT = 2300                    # px of scrolling over which the animation plays
STACK_X = [39.8, 54.1, 68.5, 82.6]    # centre of each coin stack, % of the video's width
LABEL_Y = 91                           # top of the year labels, % of the video's height (just under the stacks)


def render(beats, labels, note):
    # beats:  list of (start_second, end_second, html) shown above the coins; the last one stays to the end.
    # labels: list of (second_it_appears, year, value) under each stack, left to right.
    payload = json.dumps({'beats': beats, 'labels': labels, 'x': STACK_X, 'n': N_FRAMES, 'fps': FPS,
                          'track': TRACK_HEIGHT})
    html = f"""
<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
  html, body {{ margin: 0; padding: 0; background: #2B2D31; overflow: hidden; }}
  #track {{ position: relative; height: {TRACK_HEIGHT}px; }}
  #stage {{ position: absolute; top: 0; left: 0; right: 0; height: 620px; will-change: transform; }}
  canvas {{ position: absolute; top: 0; left: 0; width: 100%; height: 100%;
            /* fade every edge of the picture into the page */
            -webkit-mask-image: linear-gradient(to right, transparent 0, #000 3%, #000 97%, transparent 100%),
                                linear-gradient(to bottom, transparent 0, #000 3%, #000 97%, transparent 100%);
            -webkit-mask-composite: source-in; mask-composite: intersect;
            mask-image: linear-gradient(to right, transparent 0, #000 3%, #000 97%, transparent 100%),
                        linear-gradient(to bottom, transparent 0, #000 3%, #000 97%, transparent 100%); }}
  #frame {{ position: absolute; }}                          /* the area of the picture itself, for placing text */
  #frame {{ font-size: 16px; }}                               /* set from the picture's width in resize() */
  .beat {{ position: absolute; left: 5%; top: 5.5%; max-width: 60%; color: #FFFFFF;
           font-family: 'Inter', sans-serif; font-size: 1.1em; line-height: 1.45;
           opacity: 0; transform: translateY(8px); transition: opacity 0.4s ease, transform 0.4s ease; }}
  .beat.on {{ opacity: 1; transform: none; }}
  .beat .big {{ font-family: 'Inter Tight', sans-serif; font-weight: 700; letter-spacing: -0.02em; color: #FFC93C; font-size: 2.4em; line-height: 1.1;
                font-variant-numeric: tabular-nums; display: block; margin-bottom: 0.25rem; }}
  .beat .small {{ display: block; font-size: 0.8em; color: #9A9CA1; margin-top: 0.45em; }}
  .label {{ position: absolute; top: {LABEL_Y}%; transform: translate(-50%, 6px); text-align: center;
            font-family: 'Inter', sans-serif; color: #FFFFFF; opacity: 0; white-space: nowrap;
            transition: opacity 0.4s ease, transform 0.4s ease; font-variant-numeric: tabular-nums; }}
  .label.on {{ opacity: 1; transform: translate(-50%, 0); }}
  .label .yr {{ display: block; font-size: 0.72em; letter-spacing: 0.08em; color: #9A9CA1; }}
  .label .short {{ display: none; }}
  .label .val {{ display: block; font-size: 0.95em; font-weight: 600; }}
  #hint {{ position: absolute; left: 5%; top: 6%; margin-top: 5.2rem; font-family: 'Inter', sans-serif;
           font-size: 0.78rem; letter-spacing: 0.12em; text-transform: uppercase; color: #9A9CA1; transition: opacity 0.4s; }}
  #note {{ position: absolute; right: 3%; top: 4%; font-family: 'Inter', sans-serif; font-size: 0.72rem;
           color: rgba(217, 218, 220, 0.55); }}
  /* Phones: the picture on top, the text underneath it */
  .narrow .beat {{ top: calc(100% + 26px); left: 0; right: 0; max-width: none; font-size: 1rem; }}
  .narrow .beat .big {{ font-size: 1.9rem; }}
  .narrow .label .long {{ display: none; }} .narrow .label .short {{ display: block; }}
  .narrow .label .yr {{ font-size: 0.6rem; }} .narrow .label .val {{ font-size: 0.74rem; }}
  .narrow #hint {{ top: calc(100% + 26px); margin-top: 4.2rem; }}
  .narrow #note {{ font-size: 0.6rem; }}
</style></head><body>
<div id="track"><div id="stage">
  <canvas id="cv"></canvas>
  <div id="frame"><div id="hint">Scroll</div><div id="note">{note}</div></div>
</div></div>
<script>
const P = {payload};
const stage = document.getElementById('stage'), cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const frame = document.getElementById('frame'), hint = document.getElementById('hint');
const beats = P.beats.map(([a, b, html], i) => {{
  const d = document.createElement('div'); d.className = 'beat'; d.innerHTML = html; frame.appendChild(d);
  return {{a, b: i === P.beats.length - 1 ? 1e9 : b, el: d}};
}});
const labels = P.labels.map(([a, yr, val], i) => {{
  const d = document.createElement('div'); d.className = 'label'; d.style.left = P.x[i] + '%';
  d.innerHTML = '<span class="yr long">' + yr + '</span><span class="yr short">' + yr.slice(-4) + '</span>'
              + '<span class="val">' + val + '</span>'; frame.appendChild(d);
  return {{a, el: d}};
}});

// Where the frames are served from (Streamlit static serving, relative to the app page)
let base, host = null;
try {{ host = window.parent; base = new URL('app/static/hero/', host.location.href).href; }}
catch (e) {{ host = null; base = '../app/static/hero/'; }}

const imgs = new Array(P.n), ready = new Array(P.n).fill(false);
let want = 0, shown = -1, stageH = 620, rect = {{x: 0, y: 0, w: 0, h: 0}};
function load(i) {{
  if (imgs[i]) return;
  const im = new Image(); im.decoding = 'async';
  im.onload = () => {{ ready[i] = true; if (Math.abs(i - want) < 4) {{ shown = -1; draw(want); }} }};
  im.src = base + 'f' + String(i + 1).padStart(3, '0') + '.webp'; imgs[i] = im;
}}
for (let i = 0; i < P.n; i += 8) load(i);                       // a coarse set first, then the rest
load(P.n - 1);
setTimeout(() => {{ for (let i = 0; i < P.n; i++) load(i); }}, 300);

function nearestReady(i) {{
  for (let d = 0; d < P.n; d++) {{ if (ready[i - d]) return i - d; if (ready[i + d]) return i + d; }}
  return -1;
}}
function draw(i) {{
  const j = nearestReady(i); if (j < 0 || j === shown) return;
  const dpr = window.devicePixelRatio || 1;
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.drawImage(imgs[j], rect.x * dpr, rect.y * dpr, rect.w * dpr, rect.h * dpr); shown = j;
}}
function resize() {{
  const vh = host ? host.innerHeight : window.innerHeight;
  const headerEl = host && host.document.querySelector('header[data-testid="stHeader"]');
  const header = headerEl ? Math.max(0, headerEl.getBoundingClientRect().bottom) : 0;
  const W = window.innerWidth, narrow = W < 640;
  document.body.classList.toggle('narrow', narrow);
  // The whole picture is always shown (16:9), as large as the width and the screen height allow
  let h = Math.min(W * 9 / 16, vh - header - 24, 760), w = h * 16 / 9;
  rect = {{x: (W - w) / 2, y: 0, w, h}};
  stageH = Math.round(narrow ? h + 200 : h);                     // phones: room for the text under the picture
  stage.style.height = stageH + 'px';
  Object.assign(frame.style, {{left: rect.x + 'px', top: '0px', width: w + 'px', height: h + 'px',
                               fontSize: (narrow ? 16 : Math.max(11, Math.min(17, w / 64))) + 'px'}});
  const dpr = window.devicePixelRatio || 1;
  cv.style.height = h + 'px'; cv.width = Math.round(W * dpr); cv.height = Math.round(h * dpr);
  shown = -1; draw(want);
  return header;
}}
function show(t) {{
  for (const b of beats) b.el.classList.toggle('on', t >= b.a && t < b.b);
  for (const l of labels) l.el.classList.toggle('on', t >= l.a);
  hint.style.opacity = t < 0.25 ? 1 : 0;
}}

let header = resize();
window.addEventListener('resize', () => {{ header = resize(); }});
if (host) {{ try {{ host.addEventListener('resize', () => {{ header = resize(); }}); }} catch (e) {{}} }}

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
if (host && window.frameElement && !reduced) {{
  // Scroll-controlled: pin the stage while the iframe scrolls past, and pick the frame from the progress
  (function tick() {{
    const top = window.frameElement.getBoundingClientRect().top;
    const y = Math.min(Math.max(header + 12 - top, 0), P.track - stageH);
    stage.style.transform = 'translateY(' + y + 'px)';
    const p = y / (P.track - stageH);
    want = Math.min(P.n - 1, Math.round(Math.min(p / 0.85, 1) * (P.n - 1)));   // last 15% of the scroll holds the end
    draw(want); show(want / P.fps);
    requestAnimationFrame(tick);
  }})();
}} else {{
  // Fallback: play once on its own (or show the end straight away with reduced motion)
  const t0 = performance.now();
  (function play() {{
    const t = reduced ? 99 : (performance.now() - t0) / 1000;
    want = Math.min(P.n - 1, Math.floor(t * P.fps)); draw(want); show(t);
    if (want < P.n - 1) requestAnimationFrame(play);
  }})();
}}
</script></body></html>"""
    components.html(html, height=TRACK_HEIGHT, scrolling=False)
