"""
Scroll-controlled opening animation.

The frames of the coin video (static/hero/f001.webp ... f139.webp, coins tinted to the brand yellow and background replaced with the page colour) are
drawn on a canvas; the frame shown follows the reader's scrolling, eased so it glides rather than jumps. Short lines
summarising the fund fade in and out on the left as the stacks rise.

Streamlit shows custom HTML inside an iframe. To pin the animation smoothly, the script makes the iframe itself
"sticky" inside a taller box in the app page, so the browser pins it natively; the scroll position is read from that
box. If the page cannot be reached, the animation simply plays once.
"""
import json
import streamlit.components.v1 as components

N_FRAMES, FPS = 139, 24                # frames 1-139 of the video (it ends once the line is drawn)
TRACK = 2000                           # px of scrolling over which the animation plays
STACK_X = [43.2, 58.2, 73.2, 88.2]     # centre of each coin stack, % of the video's width
AXIS_Y = 92                            # top of the year labels, % of the video's height (just under the stacks)


def render(beats, years):
    # beats: list of (start_second, end_second, headline_html, caption); the last one stays to the end.
    # years: list of (second_it_appears, label) under each stack, left to right.
    payload = json.dumps({'beats': beats, 'years': years, 'x': STACK_X, 'n': N_FRAMES, 'fps': FPS, 'track': TRACK})
    html = f"""
<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500&display=swap" rel="stylesheet">
<style>
  html, body {{ margin: 0; padding: 0; background: #000000; overflow: hidden; height: 100%; }}
  #stage {{ position: relative; width: 100%; height: 100%; }}
  canvas {{ position: absolute; top: 0; left: 0; width: 100%; }}
  #frame {{ position: absolute; top: 0; }}                  /* the area of the picture, for placing text */
  .beat {{ position: absolute; left: 1%; top: 46%; width: 33%; opacity: 0; will-change: opacity, transform; }}
  .beat h2 {{ margin: 0; font-family: 'Inter Tight', sans-serif; font-weight: 700; color: #FFFFFF;
              font-size: 2.35em; line-height: 1.06; letter-spacing: -0.025em; }}
  .beat h2 em {{ font-style: normal; color: #FFC93C; }}
  .beat p {{ margin: 0.8em 0 0 0; font-family: 'Inter', sans-serif; font-weight: 400; color: #9A9CA1;
             font-size: 0.95em; line-height: 1.5; letter-spacing: 0.005em; }}
  .year {{ position: absolute; top: {AXIS_Y}%; transform: translateX(-50%); font-family: 'Inter', sans-serif;
           font-weight: 500; font-size: 0.8em; letter-spacing: 0.06em; color: #9A9CA1; opacity: 0; }}
  /* Phones: the picture on top, the text underneath it */
  .narrow .beat {{ left: 0; width: 100%; top: calc(100% + 18px); }}
  .narrow .beat h2 {{ font-size: 1.75em; }}
</style></head><body>
<div id="stage"><canvas id="cv"></canvas><div id="frame"></div></div>
<script>
const P = {payload};
const cv = document.getElementById('cv'), ctx = cv.getContext('2d'), frame = document.getElementById('frame');
const beats = P.beats.map(([a, b, head, cap], i) => {{
  const d = document.createElement('div'); d.className = 'beat';
  d.innerHTML = '<h2>' + head + '</h2>' + (cap ? '<p>' + cap + '</p>' : ''); frame.appendChild(d);
  return {{a, b: i === P.beats.length - 1 ? 1e9 : b, el: d}};
}});
const years = P.years.map(([a, label], i) => {{
  const d = document.createElement('div'); d.className = 'year'; d.style.left = P.x[i] + '%'; d.textContent = label;
  frame.appendChild(d); return {{a, el: d}};
}});

// --- frames -------------------------------------------------------------------------------------------
let host = null, base;
try {{ host = window.parent; base = new URL('app/static/hero/', host.location.href).href; void host.document.body; }}
catch (e) {{ host = null; base = '../app/static/hero/'; }}
const imgs = new Array(P.n), ready = new Array(P.n).fill(false);
function load(i) {{
  const im = new Image(); imgs[i] = im;
  im.src = base + 'f' + String(i + 1).padStart(3, '0') + '.webp';
  im.decode().then(() => {{ ready[i] = true; if (i === 0) paint(true); }}).catch(() => {{}});
}}
for (let i = 0; i < P.n; i++) load(i);
function nearestReady(i) {{
  for (let d = 0; d < P.n; d++) {{ if (ready[i - d]) return i - d; if (ready[i + d]) return i + d; }}
  return -1;
}}

// --- layout -------------------------------------------------------------------------------------------
let rect = {{x: 0, w: 0, h: 0}}, stageH = 600, header = 0, narrow = false, target = 0, cur = 0, shown = -1;
function layout() {{
  const W = window.innerWidth;
  const vh = host ? host.innerHeight : 800;
  const hd = host && host.document.querySelector('header[data-testid="stHeader"]');
  header = hd ? Math.max(0, hd.getBoundingClientRect().bottom) : 0;
  narrow = W < 640; document.body.classList.toggle('narrow', narrow);
  const h = Math.round(Math.min(W * 9 / 16, vh - header - 40, 760)), w = Math.round(h * 16 / 9);
  rect = {{x: Math.round((W - w) / 2), w, h}};
  stageH = narrow ? h + 190 : h;
  Object.assign(frame.style, {{left: rect.x + 'px', width: w + 'px', height: h + 'px',
                              fontSize: (narrow ? 16 : Math.max(11, Math.min(18, w / 60))) + 'px'}});
  const dpr = window.devicePixelRatio || 1;
  cv.style.height = h + 'px'; cv.width = Math.round(W * dpr); cv.height = Math.round(h * dpr);
  if (host && window.frameElement) {{
    // Make the iframe sticky inside a taller box: the browser then pins it with no lag
    const fe = window.frameElement, box = fe.parentElement;
    box.style.setProperty('height', (P.track + stageH) + 'px', 'important');      // Streamlit sets its own height
    box.style.setProperty('min-height', (P.track + stageH) + 'px', 'important');
    Object.assign(fe.style, {{position: 'sticky', top: (header + 20) + 'px', height: stageH + 'px', display: 'block'}});
  }}
  shown = -1; paint(true);
}}

// --- drawing and text ---------------------------------------------------------------------------------
function paint(force) {{
  const j = nearestReady(Math.round(cur)); if (j < 0 || (j === shown && !force)) return;
  const dpr = window.devicePixelRatio || 1;
  ctx.fillStyle = '#000000'; ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.drawImage(imgs[j], rect.x * dpr, 0, rect.w * dpr, rect.h * dpr); shown = j;
}}
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function text(t) {{
  const f = 0.45;                                             // seconds of video over which a line fades
  for (const b of beats) {{
    const inn = clamp((t - b.a) / f, 0, 1), out = clamp((b.b - t) / f, 0, 1), o = Math.min(inn, out);
    const dy = inn < 1 ? (1 - inn) * 18 : -(1 - out) * 18;    // rise in from below, drift out upwards
    b.el.style.opacity = o.toFixed(3);
    b.el.style.transform = 'translateY(calc(' + (narrow ? '0px' : '-50%') + ' + ' + dy.toFixed(1) + 'px))';
    b.el.style.filter = o < 1 ? 'blur(' + ((1 - o) * 4).toFixed(2) + 'px)' : 'none';
  }}
  for (const y of years) y.el.style.opacity = clamp((t - y.a) / 0.4, 0, 1).toFixed(3);
}}

// When Streamlit removes or moves this animation, undo the changes made to the page, so no empty space is left
function cleanup() {{
  try {{
    const fe = window.frameElement; if (!fe) return;
    fe.parentElement.style.removeProperty('height'); fe.parentElement.style.removeProperty('min-height');
  }} catch (e) {{}}
}}
window.addEventListener('pagehide', cleanup); window.addEventListener('unload', cleanup);

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// --- count-up of the headline figures further down the page (€4.40 etc.), once, the first time they are seen ---
if (host && !reduced) {{
  try {{
    const doc = host.document, seen = new WeakSet();
    const fmt = v => '€' + v.toFixed(2);
    const io = new host.IntersectionObserver(entries => {{
      for (const e of entries) {{
        if (!e.isIntersecting) continue;
        io.unobserve(e.target);
        const el = e.target, end = parseFloat(el.dataset.end), t0 = performance.now(), dur = 1200;
        (function step() {{
          const k = Math.min(1, (performance.now() - t0) / dur), ease = 1 - Math.pow(1 - k, 3);
          el.textContent = fmt(1 + (end - 1) * ease);
          if (k < 1) requestAnimationFrame(step); else host.__pprCounted = true;
        }})();
      }}
    }}, {{threshold: 0.8}});
    const watch = setInterval(() => {{
      if (host.__pprCounted) {{ clearInterval(watch); return; }}
      for (const el of doc.querySelectorAll('.ledger-fig .big')) {{
        if (seen.has(el)) continue;
        const v = parseFloat(el.textContent.replace(/[^0-9.]/g, ''));
        if (!(v > 1)) continue;
        seen.add(el); el.dataset.end = v; el.textContent = fmt(1);    // start from €1.00 until it scrolls into view
        io.observe(el);
      }}
    }}, 200);
  }} catch (e) {{}}
}}

layout();
window.addEventListener('resize', layout);
if (host) {{ try {{ host.addEventListener('resize', layout); }} catch (e) {{}} }}

if (host && window.frameElement && !reduced) {{
  const box = window.frameElement.parentElement;
  (function tick() {{
    const top = box.getBoundingClientRect().top;
    const p = clamp(((header + 20) - top) / P.track, 0, 1);    // 0 when pinning starts, 1 when it ends
    target = Math.min(1, p / 0.88) * (P.n - 1);               // the end holds for the last 12% of the scroll
    cur += (target - cur) * 0.16;                             // ease: glide towards the target frame
    if (Math.abs(target - cur) < 0.02) cur = target;
    paint(false); text(cur / P.fps);
    requestAnimationFrame(tick);
  }})();
}} else {{
  const t0 = performance.now();
  (function play() {{
    const t = reduced ? 99 : (performance.now() - t0) / 1000;
    cur = Math.min(P.n - 1, t * P.fps); paint(false); text(t);
    if (cur < P.n - 1) requestAnimationFrame(play);
  }})();
}}
</script></body></html>"""
    components.html(html, height=600, scrolling=False)
