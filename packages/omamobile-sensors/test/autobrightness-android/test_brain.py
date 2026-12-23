#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Tests of omamobile-autobrightness without a phone: simulated light, simulated time. test_brain.py PROGRAM [OLD]"""
import importlib.machinery
import importlib.util
import math
import random
import sys

sys.dont_write_bytecode = True


def load(path):
    loader = importlib.machinery.SourceFileLoader('ab', path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader('ab', loader))
    loader.exec_module(mod)
    return mod


m = load(sys.argv[1])
S = m.settings()
bad = 0


def check(name, ok, detail=''):
    global bad
    bad += not ok
    print(('PASS ' if ok else 'FAIL ') + name + (f'   [{detail}]' if detail else ''))


class Sim:
    """Runs the brain as the daemon does: a reading a second, announced only when it changes."""

    def __init__(self, level=1353, every=1000):
        self.b, self.t, self.level, self.every = m.Brain(S, 3307), 0.0, level, every
        self.next, self.trace, self.due, self.last = None, [], 0.0, None

    def run(self, seconds, light):
        end = self.t + seconds * 1000
        start = self.t
        while self.t < end:
            if self.t >= self.due:
                self.due += self.every
                lux = light((self.t - start) / 1000) if callable(light) else light
                if lux != self.last:
                    self.last = lux
                    self.b.by_hand(self.level)
                    self.next = self.b.reading(self.t, lux, self.level)
            if self.next is not None and self.t >= self.next:
                self.next = self.b.update(self.t, self.level)
            if self.b.ramp.on:
                self.level = self.b.step(self.t)
                if not self.b.ramp.on and self.b.recheck:
                    self.next = self.b.recheck
            self.trace.append((self.t, self.level))
            self.t += 25
        return self

    def moves(self, since=0.0):
        """Times (s) at which the screen started to change, after more than half a second at rest."""
        out, prev, lastmove = [], None, -1e9
        for t, v in self.trace:
            if prev is not None and v != prev:
                if t - lastmove > 500 and t >= since * 1000:
                    out.append(round(t / 1000, 2))
                lastmove = t
            prev = v
        return out

    def settled(self, since):
        """Seconds from @since until the level stops moving."""
        last = [t for (t, v), (_, w) in zip(self.trace[1:], self.trace) if v != w and t >= since * 1000]
        return (last[-1] / 1000 - since) if last else 0


c = m.Curve(S, 3307)
nits = lambda lux: c.to_nits(c(lux))
# --- the curve, against the published points
pts = list(zip(S['LUX'], S['NITS']))
check('the curve goes through every published point up to 1000 nits',
      all(abs(nits(x) - min(y, 1000)) < 0.6 for x, y in pts), f'10 lux {nits(10):.1f} nits, 100 lux {nits(100):.1f}')
check("Google's default, 140 nits, is level 1353 (to one step)", abs(c.level(0.087114228) - 1353) <= 1, c.level(0.087114228))
check('the dimmest is level 196 (2 nits), the brightest 3307', (c.level(0), c.level(1)) == (196, 3307), (c.level(0), c.level(1)))
xs = [i / 10 for i in range(0, 5000)] + list(range(500, 90000, 50))
check('brighter light never means a dimmer screen', all(c(b) >= c(a) - 1e-9 for a, b in zip(xs, xs[1:])))
check('level and setting convert back', all(c.level(c.setting(n)) == n for n in range(196, 3308)))
check('eye scale converts back', all(abs(m.from_eye(m.to_eye(v / 1000)) - v / 1000) < 1e-6 for v in range(1001)))
# --- thresholds, worked by hand from the published tables
L = m.Light(S)
for lux, up, down in ((0, 10, 0), (1, 11, .475), (9.5, 26.59, 3.8), (10, 20, 5), (50, 75.85, 30.9), (100, 174.2, 63.3),
                      (500, 684.5, 310), (5000, 6100, 3585)):
    u, d = L.thresholds(lux)
    check(f'at {lux} lux: brighter from {up}, darker from {down}', abs(u - up) < .01 and abs(d - down) < .01, f'{u:.2f} {d:.2f}')
# --- behaviour
s = Sim().run(20, 100)
check('first light after the screen turns on: reached fast (< 1 s)', s.settled(0) < 1, f'{s.settled(0):.2f} s to level {s.level}')
check('... at the right level', s.level == c.level(c(100)), s.level)
random.seed(1)
s = Sim().run(120, lambda t: 100 * random.uniform(.7, 1.6))
check('light jumping between 70 and 160 lux for 2 min: one change at most', len(s.moves(2)) <= 1, s.moves(2))
s = Sim().run(20, 300).run(2, 5).run(30, 300)
check('a hand over the sensor for 2 s: nothing', s.moves(2) == [], s.moves(2))
s = Sim().run(20, 20).run(1, 800).run(30, 20)
check('a flash of 1 s: nothing', s.moves(2) == [], s.moves(2))
s = Sim().run(20, 100).run(30, 1000)
mv = s.moves(2)
check('100 to 1000 lux: starts after 1 to 3 s, done within 2 s more', len(mv) == 1 and 21 <= mv[0] <= 23
      and s.settled(mv[0]) <= 2.05, f'starts {mv}, lasts {s.settled(mv[0]) if mv else 0:.2f} s')
s = Sim().run(20, 1000).run(60, 10)
mv = s.moves(2)
check('1000 to 10 lux: starts after 4 to 7 s, takes several seconds', len(mv) == 1 and 24 <= mv[0] <= 27 and s.settled(mv[0]) > 3,
      f'starts {mv}, lasts {s.settled(mv[0]) if mv else 0:.2f} s, level {s.level}')
check('... to the right level', s.level == c.level(c(10)), s.level)
s = Sim().run(20, 200).run(60, 0)
check('lights off: ends at the level for the dark', s.level == c.level(c(0)), f'{s.level}, starts {s.moves(2)}')
s = Sim().run(20, 0).run(60, lambda t: random.choice((0, 2, 5, 9)))
check('dark room, the screen lighting the sensor (0 to 9 lux): nothing', s.moves(2) == [], s.moves(2))
s = Sim().run(20, 100).run(120, lambda t: 100 * 10 ** (t / 60) if t < 60 else 1000)
steps = [abs(b - a) for (_, a), (_, b) in zip(s.trace[800:], s.trace[801:])]
check('dawn, 100 to 1000 lux over a minute: small even steps', max(steps) <= 40, f'largest step {max(steps)} of 3307, moves {s.moves(2)}')
check('... and close to right in the end', abs(c.to_nits(c(1000)) / c.to_nits(c.setting(s.level)) - 1) < .4,
      f'{c.to_nits(c.setting(s.level)):.0f} nits for {nits(1000):.0f}')
# --- by hand
s = Sim().run(20, 100)
s.level = 2000
s.run(60, lambda t: 100 + (int(t) % 3))
check('set by hand: stays there', s.level == 2000 and s.b.curve.hand is not None, s.level)
s.run(60, 1500)
check('... brighter light later still makes it brighter, not dimmer', s.level >= 2000, s.level)
s.b.screen_off(); s.b.screen_on(60e3); s.last = None; s.run(20, 100)
check('screen off 1 min: kept', s.b.curve.hand is not None and s.level == 2000, s.level)
s.b.screen_off(); s.b.screen_on(400e3); s.last = None; s.run(20, 110)
check('screen off 7 min, same light: kept', s.b.curve.hand is not None, s.level)
s.b.screen_off(); s.b.screen_on(400e3); s.last = None; s.run(20, 20)
check('screen off 7 min, another light: forgotten', s.b.curve.hand is None and s.level == c.level(c(20)), s.level)
s = Sim().run(20, 100).run(2, 1000)
mid = s.b.ramp.on
s.level = 700
s.run(20, 1000.5)
check('the slider moved while the screen is changing: the slider wins', mid and s.level == 700, f'was changing: {mid}, {s.level}')
worst = 0
for hand_lux in (0, 1, 5, 50, 300, 2000, 20000, 60000):
    for level in (196, 300, 900, 2000, 3307):
        k = m.Curve(S, 3307)
        k.by_hand(hand_lux, k.setting(level))
        v = [k(x) for x in xs[::7]]
        worst = max(worst, max(a - b for a, b in zip(v, v[1:])))
        if abs(k.level(k(hand_lux)) - level) > 1:
            check(f'by hand {level} at {hand_lux} lux', False, k.level(k(hand_lux)))
check('any change by hand: exact at its light, and the curve still only rises', worst < 1e-6, worst)
# --- settings
# the panel's own light in the first reading, made under a very bright screen
x = Sim(3300).run(12, lambda t: 1.1 if t < 1 else 5.3)
y = Sim(3300).run(12, lambda t: 5.3)
check('a first reading disturbed by the screen is made again', x.level == y.level, f'{x.level}, {y.level}')
settled = [t / 1000 for (t, v), (_, w) in zip(x.trace[1:], x.trace) if v != w]
check('... within 6 s', settled[-1] < 6, f'{settled[-1]:.1f} s')
x = Sim(766).run(12, lambda t: 5.3 if t < 1 else 9.0)
check('no second look when the screen was not much brighter', len(x.moves()) <= 1, x.moves())
x = Sim(3300).run(1.4, 1.1); x.level = 2500; x.run(10, 5.3)
check('a change by hand calls the second look off', x.level == 2500, x.level)
for text in ('LUX=1 2', 'NITS=5 4 3', 'RAMP_SLOW=x', 'RAMP_SLOW=0', 'BRIGHTEN_AFTER=1 2', 'LIGHT_UP=nan'):
    try:
        m.settings([text]); check(f'bad settings refused: {text}', False)
    except ValueError as e:
        check(f'bad settings refused: {text}', True, e)
check('a good setting is taken', m.settings(['# note\nDARKEN_AFTER="8000"\nOTHER=1'])['DARKEN_AFTER'] == 8000)
if len(sys.argv) > 2:      # the program before, same lights
    o = load(sys.argv[2])

    def old(light, seconds, before):
        level, want, moves, since = o.target(before, 1, 3307), o.target(before, 1, 3307), 0, None
        for t in range(seconds):
            w = o.target(light(t), 1, 3307)
            if abs(w - want) >= o.HYSTERESIS * want:
                want, moves = w, moves + 1
        return moves
    random.seed(1)
    print('before, 70 to 160 lux for 2 min:', old(lambda t: 100 * random.uniform(.7, 1.6), 120, 100), 'changes')
    print('before, dark room 0 to 9 lux for 1 min:', old(lambda t: random.choice((0, 2, 5, 9)), 60, 0), 'changes')
    print('before, hand over the sensor for 2 s:', old(lambda t: 5 if t in (5, 6) else 300, 20, 300), 'changes')
    lv, n = o.target(1000, 1, 3307), 0
    while lv != o.target(10, 1, 3307):
        lv, n = o.step(lv, o.target(10, 1, 3307)), n + 1
    print(f'before, 1000 to 10 lux: {n * o.STEP_MS / 1000:.2f} s, at once')
print('FAILED' if bad else 'all passed', bad)
sys.exit(bool(bad))
