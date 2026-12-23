#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""The whole program against a pretend phone: its own D-Bus, sensor proxy, logind and /sys. Run by test_daemon.sh."""
import os
import subprocess
import sys
import time

from gi.repository import Gio, GLib

prog, work, logind = sys.argv[1], sys.argv[2], sys.argv[3] == 'logind'
B = work + '/sys/class/backlight/panel'
AOD = os.environ['XDG_RUNTIME_DIR'] + '/omamobile-aod'
os.makedirs(B); os.makedirs(work + '/sys/class/drm/card0-DSI-1')


def put(name, v):
    with open(f'{B}/{name}', 'w') as f:
        f.write(f'{v}\n')


def level():
    return int(open(B + '/brightness').read())


put('max_brightness', 3307); put('brightness', 1353)
dpms = work + '/sys/class/drm/card0-DSI-1/dpms'
open(dpms, 'w').write('On\n')
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
lux, calls, writes = 0.0, [], []
XML = '''<node><interface name="net.hadess.SensorProxy"><method name="ClaimLight"/><method name="ReleaseLight"/>
<property name="HasAmbientLight" type="b" access="read"/><property name="LightLevel" type="d" access="read"/></interface>
<interface name="org.freedesktop.login1.Session"><method name="SetBrightness"><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="u" direction="in"/></method></interface></node>'''
ifs = Gio.DBusNodeInfo.new_for_xml(XML).interfaces


def method(_c, _s, _p, _i, name, args, inv):
    if name == 'SetBrightness':
        cls, dev, v = args.unpack()
        assert (cls, dev) == ('backlight', 'panel')
        put('brightness', v); writes.append((time.monotonic(), v))
    else:
        calls.append(name)
    inv.return_value(None)


def get(_c, _s, _p, _i, prop):
    return GLib.Variant('d', lux) if prop == 'LightLevel' else GLib.Variant('b', True)


bus.register_object('/net/hadess/SensorProxy', ifs[0], method, get, None)
bus.register_object('/org/freedesktop/login1/session/auto', ifs[1], method, None, None)
own = lambda n: Gio.bus_own_name_on_connection(bus, n, Gio.BusNameOwnerFlags.NONE, None, None)
if logind:
    own('org.freedesktop.login1')
sensor = own('net.hadess.SensorProxy')


def light(v):
    global lux
    lux = float(v)
    bus.emit_signal(None, '/net/hadess/SensorProxy', 'org.freedesktop.DBus.Properties', 'PropertiesChanged',
                    GLib.Variant('(sa{sv}as)', ('net.hadess.SensorProxy', {'LightLevel': GLib.Variant('d', lux)}, [])))


loop, bad = GLib.MainLoop(), 0


def run(seconds):
    GLib.timeout_add(int(seconds * 1000), loop.quit)
    loop.run()


def check(name, ok, detail=''):
    global bad
    bad += not ok
    print(('PASS ' if ok else 'FAIL ') + sys.argv[3] + ': ' + name + f'   [{detail}]', flush=True)


lux = 100.0
errors = open(work + '/log', 'w')
p = subprocess.Popen([sys.executable, prog], stderr=errors, env=dict(os.environ, OMAMOBILE_SYS=work + '/sys'))
run(4)
check('starts, reads the light, sets the screen', level() == 981 and calls == ['ClaimLight'], (level(), calls))
light(1000); t = time.monotonic(); run(.8)
check('brighter room: not yet after 0.8 s', level() == 981, level())
run(3.7)
check('... then up', 1550 <= level() <= 1620, level())
if logind:
    first, last = [w[0] - t for w in writes if w[0] > t][:: max(1, len([w for w in writes if w[0] > t]) - 1)][:2]
    check('... from 1 to 3 s after the change', .95 <= first <= 1.3 and last <= 3.4, f'{first:.2f} to {last:.2f} s')
light(5); run(1.5); light(1000); run(5); up = level()
check('a hand over the sensor: nothing', 1550 <= up <= 1620, up)
put('brightness', 700); run(3)
check('the slider: left alone', level() == 700, level())
light(1010); run(3)
check('... and still after a small change of light', level() == 700, level())
open(AOD, 'w').close(); run(.7); n = len(writes); put('brightness', 300); light(20); run(3)
check('always-on display: sensor released, its level left alone', calls[-1] == 'ReleaseLight' and level() == 300, (calls[-1], level()))
light(1000); os.remove(AOD); put('brightness', 700); run(3)
check('back: sensor on again, the level set by hand is kept', calls[-1] == 'ClaimLight' and level() == 700, (calls[-1], level()))
light(3); run(4.6 + 6)
check('dark: down after 4 s', level() < 700, level())
dim = level()
open(dpms, 'w').write('Off\n'); run(2.6)
check('screen off: sensor released', calls[-1] == 'ReleaseLight', calls[-1])
open(dpms, 'w').write('On\n'); run(2.6)
# Power pressed while the screen dims, step by step as omamobile-keys does it; with and without the mark it leaves
KEYS = os.environ['XDG_RUNTIME_DIR'] + '/omamobile-keys'
os.makedirs(KEYS, exist_ok=True)
for mark in (True, False):
    light(1000); run(4); light(3); run(4.9); moving = level()
    learned = open(work + '/log').read().count('by hand')
    if mark:
        open(KEYS + '/going-off', 'w').write('1\n'); run(.2)
    saved = level(); put('brightness', 0); seen = set()
    for i in range(12):
        run(.05); seen.add(level())
        if i == 7:
            open(dpms, 'w').write('Off\n')
    put('brightness', saved); run(.1)
    if mark:
        os.remove(KEYS + '/going-off')
    run(2.6)
    name = 'Power while the screen dims' + ('' if mark else ', without the mark')
    check(name + ': it was dimming', dim < moving, (dim, moving))
    if mark:      # without it, a step on its way at that very moment can still land after the 0
        check(name + ': the level stays at 0', seen == {0}, sorted(seen)[:4])
    check(name + ': then the saved one, not learned', level() == saved and open(work + '/log').read().count('by hand') == learned, (saved, level()))
    open(dpms, 'w').write('On\n'); run(5)
    check(name + ': as before at the next wake', abs(level() - dim) <= 2, (dim, level()))
Gio.bus_unown_name(sensor); run(.5); sensor = own('net.hadess.SensorProxy'); k = len(calls); run(2)
check('sensor service restarted: claimed again', calls[k:] == ['ClaimLight'] or calls[-1] == 'ClaimLight', calls[-3:])
check('still running', p.poll() is None, p.poll())
cpu = sum(int(x) for x in open(f'/proc/{p.pid}/stat').read().rsplit(')', 1)[1].split()[11:13]) / os.sysconf('SC_CLK_TCK')
print(f'{sys.argv[3]}: processor time {cpu:.2f} s, {len(writes)} levels written through logind')
p.terminate(); p.wait()
print(open(work + '/log').read())
sys.exit(bool(bad))
