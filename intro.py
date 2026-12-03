"""
Opening intro: a full-screen welcome in white, light blue and orange, shown once per browser before the app.
Two steps (two scrolls at most), always skippable; ?intro=1 in the address replays it. All drawing is in intro.html.
"""
import json
import pathlib

import streamlit.components.v1 as components

HERE = pathlib.Path(__file__).parent


def render(end, start, stop, frozen='28 Nov 2026', refund=400):
    data = json.dumps({'end': f'{end:.2f}', 'start': f'{start:%Y}', 'stop': f'{stop:%Y}', 'frozen': frozen, 'refund': refund})
    components.html((HERE / 'intro.html').read_text().replace('__DATA__', data), height=0)
