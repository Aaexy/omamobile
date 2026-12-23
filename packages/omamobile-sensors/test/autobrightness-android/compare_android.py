#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Compare omamobile-autobrightness with Android's own code on random lights. compare_android.py PROGRAM CLASSES

CLASSES: a Ref program built around the methods of AOSP's AutomaticBrightnessController, HysteresisLevels,
BrightnessMappingStrategy, Spline and RampAnimator, with Google's published numbers for the Pixel 8 Pro."""
import importlib.machinery
import importlib.util
import os
import random
import subprocess
import sys

sys.dont_write_bytecode = True
os.getuid = getattr(os, 'getuid', lambda: 1000)
loader = importlib.machinery.SourceFileLoader('ab', sys.argv[1])
m = importlib.util.module_from_spec(importlib.util.spec_from_loader('ab', loader))
loader.exec_module(m)
S = m.settings(['SETTLE=0'])      # ours alone: Android's sensor hub knows how bright the panel is
rnd = random.Random(8)
SECONDS, TICK = 180, 25


def scene(i):
    """A light for each second, of several kinds."""
    kind, lux, out = i % 6, 10 ** rnd.uniform(-1, 4.3), []
    for t in range(SECONDS):
        if kind == 0 and rnd.random() < .08:             # rooms: sudden, then steady
            lux = 10 ** rnd.uniform(-1, 4.3)
        elif kind == 1:                                   # walking about
            lux = min(60000, max(0.0, lux * 10 ** rnd.gauss(0, .15)))
        elif kind == 2:                                   # flicker around a value
            out.append(lux * rnd.uniform(.4, 2.2)); continue
        elif kind == 3:                                   # dark, with noise
            out.append(rnd.choice((0, 0, .5, 2, 6, 9, 14, 25))); continue
        elif kind == 4:                                   # dawn and dusk
            lux = 10 ** (2.2 + 2 * m.math.sin(t / 25)); out.append(lux * rnd.uniform(.95, 1.05)); continue
        elif kind == 5 and rnd.random() < .3:             # shadows passing
            out.append(lux * .1); continue
        out.append(lux)
    return [round(x, 2) for x in out]


cmds, mine, what = [], [], []
curve = m.Curve(S, 3307)
for i in range(120):
    b, start = m.Brain(S, 3307), curve.setting(rnd.randint(196, 3307))
    level_setting, due, last = start, None, None
    lights = scene(i)
    cmds.append(f'new {start!r}'); mine.append(None); what.append(None)
    b.curve.level = lambda v: v                 # compare settings, before they are rounded to a level
    b.curve.setting = lambda v: v
    for t in range(0, SECONDS * 1000, TICK):
        lux = lights[t // 1000] if t % 1000 == 0 else None
        new = lux is not None and lux != last
        if new:
            last, due = lux, b.reading(t, lux, level_setting)
        elif due is not None and t >= due:
            due = b.update(t, level_setting)
        if b.ramp.on:
            level_setting = b.step(t)
        cmds.append(f'tick {t} {lux if new else -1}')
        mine.append((b.light.lux, b.shown, level_setting)); what.append((i, t))
probe = [0] + [10 ** rnd.uniform(-1.5, 5) for _ in range(400)]
for lux in probe:
    cmds.append(f'th {lux!r}'); mine.append(b.light.thresholds(lux)); what.append(('thresholds', lux))
for _ in range(150):
    hand = (rnd.choice(S['LUX'] + [10 ** rnd.uniform(-1, 4.5)]), rnd.uniform(0.0005, .63))
    k = m.Curve(S, 3307)
    k.by_hand(*hand)
    cmds += ['new 0.1', f'hand {hand[0]!r} {hand[1]!r}']; mine += [None, None]; what += [None, None]
    for lux in rnd.sample(probe, 25) + [hand[0]]:
        cmds.append(f'map {lux!r}'); mine.append((k.to_setting(k.curve(lux)),)); what.append(('by hand', hand, lux))
out = subprocess.run(['java', '-cp', sys.argv[2], 'com.android.server.display.Ref'], input='\n'.join(cmds), text=True,
                     capture_output=True, check=True).stdout.split('\n')
worst, diffs, moves, n = [0.0] * 3, [], [0, 0], 0
eye = m.to_eye
prev = None
for w, a, b in zip(what, mine, out):
    if a is None:
        prev = None
        continue
    ref = [float(x) for x in b.split()]
    n += 1
    if len(a) == 3:
        d = (abs(a[0] - ref[0]) / max(1, ref[0]), abs(eye(a[1]) - eye(ref[1])), abs(eye(a[2]) - eye(ref[2])))
        if prev:
            moves[0] += a[1] != prev[0]; moves[1] += ref[1] != prev[1]
        prev = a[1], ref[1]
        worst = [max(x, y) for x, y in zip(worst, d)]
        if max(d) > 2e-3:
            diffs.append((w, a, ref))
    elif any(abs(x - y) > 1e-3 * max(1, abs(y)) for x, y in zip(a, ref)):
        diffs.append((w, a, ref))
print(f'{n} comparisons, {len(diffs)} differ by more than 0.2 %')
print(f'screen changes decided: here {moves[0]}, Android {moves[1]}')
print('largest differences: light %.1e, level asked %.1e, level shown %.1e (eye scale)' % tuple(worst))
for d in diffs[:6]:
    print(d)
sys.exit(bool(diffs))
