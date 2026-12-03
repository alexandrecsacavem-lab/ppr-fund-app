"""
Opening intro: a full-screen welcome in white, light blue and orange, shown each time the app opens, unless the visitor
ticks "Don't show this again". Two steps (two scrolls at most), always skippable; the "Intro" button in the app bar
(or ?intro=1 in the address) plays it again. All drawing is in intro.html.
"""
import json
import pathlib

import streamlit.components.v1 as components

HERE = pathlib.Path(__file__).parent


def render(end, start, stop, frozen='28 Nov 2026', refund=400, replay=0):
    # replay: a counter that goes up each time the app bar's Intro button is pressed; a new value plays the intro again
    data = json.dumps({'end': f'{end:.2f}', 'start': f'{start:%Y}', 'stop': f'{stop:%Y}', 'frozen': frozen, 'refund': refund,
                       'replay': replay})
    components.html((HERE / 'intro.html').read_text().replace('__DATA__', data), height=0)
