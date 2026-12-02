# Design tokens

The app's look, in one place. The brief this follows asked for iOS dark mode meeting a wealth app: calm, precise,
high contrast, every number aligned, motion only when something changes.

## Colour

| Token | Value | Used for |
|---|---|---|
| bg | `#000000` | page |
| sidebar | `#0F0F11` | sidebar, with a 1px `rgba(255,255,255,0.06)` right border |
| surface-1 | `#1C1C1E` | cards, grouped settings, expanders |
| surface-2 | `#2C2C2E` | inside cards: tab selection, chips, tooltip, hover rows |
| surface-3 | `#3A3A3C` | slider tracks, inactive bars |
| hairline | `rgba(255,255,255,0.08)` | card borders, table dividers |
| text-primary | `#F5F5F7` | headlines, big numbers |
| text-body | `#D1D1D6` | body copy |
| text-secondary | `#8E8E93` | labels, captions, axes (5.2:1 on surface-1, 6.4:1 on black; only 4.3:1 on surface-2, so text on surface-2 uses text-body) |
| text-tertiary | `#636366` | disabled, ranks |
| accent | `#FFC93C` | the fund only: its line, bars, active states, focus ring |
| accent-soft | `rgba(255,201,60,0.14)` | selected pills, status pill |
| positive / soft | `#30D158` / 14% | better-than deltas, "fits" verdict |
| negative / soft | `#FF453A` / 14% | worse-than deltas, "not for you" verdict |
| bench-1 | `#8E8E93` | opportunity set |
| bench-2 | `rgba(235,235,245,0.62)` | market |

Yellow means our fund and nothing else. Green and red only appear in deltas and the suitability verdict, always
with ▲/▼ and a sign.

## Type

SF Pro on Apple devices, Inter elsewhere. Every number uses tabular figures.

| Role | Desktop / mobile | Weight | Tracking |
|---|---|---|---|
| Display headline | 56 / 36 | 700 | -0.035em |
| Hero number | 88 / 56 | 700 | -0.045em |
| Section title | 28 / 24 | 650 | -0.02em |
| Card title | 20 / 18 | 600 | -0.015em |
| KPI number | 40 / 32 | 700 | -0.03em |
| Lead | 19 / 17 | 400 | -0.005em |
| Body | 16 | 400 | 0 |
| Label | 14 | 500 | 0 |
| Caption, axis | 12 | 500 | 0.01em |

Sentence case throughout; no all-caps eyebrows. Prose at most 640px wide.

## Space and shape

4px grid: 4, 8, 12, 16, 20, 24, 32, 48, 64, 96. Column 1080px. Sections 96px apart (64 on mobile). Card padding
28px (20 on mobile), 16px between cards.

Radii by role: page cards 20, grouped lists and expanders 14, controls and tooltips 10, segmented controls 9 outer /
7 inner, pills 999. Depth comes from surface colour and a hairline, never from shadows. Frosted glass only on the
sticky summary bar.

## Motion

One easing, `cubic-bezier(0.2, 0.8, 0.2, 1)`. 150ms hover and press, 250ms state changes, 500ms number transitions,
700ms chart reveals. The hero is the only orchestrated moment. With reduced motion: no scroll animation, no
count-ups, instant changes.

## Principle

The numbers are the design. Everything else steps back: one accent, quiet surfaces, labels in grey, so the eye goes
to the fund's line and the figures that moved.

## Light mode

A "Light mode" switch at the top of the page swaps in a daylight set: page `#F5F5F7`, cards `#FFFFFF`, inner
surfaces `#F2F2F7`, text `#1D1D1F` / `#3A3A3C` / `#6E6E73`, accent `#D99A00` for lines and fills and `#A87300`
for accent text (for contrast on white), green `#1B7F3B`, red `#C9302C`, market line `#636366`.
