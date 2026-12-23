#!/bin/bash
# SPDX-License-Identifier: MIT
# omamobile-aod, and the power key around it, on stand-ins for the compositor,
# the backlight, the lock and the light sensor (whose reading takes 3 s).
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/bin" "$t/run" "$t/state" "$t/sys/class/backlight/panel" "$t/sys/class/drm/card0-DSI-1"
echo 0 >"$t/sys/class/backlight/panel/bl_power"
echo On >"$t/sys/class/drm/card0-DSI-1/dpms"; echo connected >"$t/sys/class/drm/card0-DSI-1/status"
printf 'LOW_POWER_HZ=30\nLOW_POWER_BACKLIGHT=766\n' >"$t/aod.conf"
stub() { { echo '#!/bin/bash'; echo "t=$t"; cat; } >"$t/bin/$1"; chmod +x "$t/bin/$1"; }
stub hyprctl <<'STUB'
case $1 in
  monitors) printf '[{"name":"DSI-1","x":0,"y":0,"scale":2,"transform":%s,"refreshRate":%s,"dpmsStatus":%s,"availableModes":["1344x2992@120.00Hz","1344x2992@60.00Hz","1344x2992@30.00Hz"]}]\n' "$(<$t/transform)" "$(<$t/rate)" "$(<$t/dpms)" ;;
  eval) [[ $2 =~ @([0-9.]+)\".*transform\ =\ ([0-9]) ]] && echo "${BASH_REMATCH[1]}" >$t/rate && echo "${BASH_REMATCH[2]}" >$t/transform && echo ok ;;
  dispatch) [[ $2 == *disable* ]] && echo false >$t/dpms || echo true >$t/dpms ;;
esac
STUB
stub brightnessctl <<'STUB'
while (($#)); do case $1 in get) cat $t/level ;; set) v=$2; [[ $v == 40% ]] && v=1323; echo "$v" >$t/level; echo "$v" >>$t/levels; shift ;; -c | -d) shift ;; esac; shift; done
STUB
stub omarchy-shell <<'STUB'
case "$*" in
  "lock isLocked") cat $t/locked ;;
  "lock status") printf '{"secure":%s}\n' "$(<$t/locked)" ;;
  "lock aod") [[ $(<$t/locked) == true ]] && echo ok ;;
esac
STUB
stub omarchy-system-lock <<<'echo true >$t/locked'
stub omarchy-hw-display <<<'echo panel'
stub omarchy-toggle-enabled <<<'[[ $1 == omamobile-aod ]]'
stub omarchy-cmd-present <<<'command -v "$1" >/dev/null'
stub pgrep <<<'exit 1'
stub omamobile-lux <<<'touch $t/reading; sleep 3; rm -f $t/reading; echo 5.0'
# as patches/omarchy/0049 has it
stub omarchy-brightness-display <<'STUB'
case $1 in off) omamobile-aod enter || hyprctl dispatch disable ;; on) omamobile-aod leave; hyprctl dispatch enable ;; esac
STUB
ln -s "${AOD:-$here/bin/omamobile-aod}" "$t/bin/omamobile-aod"
export PATH="$t/bin:$PATH" XDG_RUNTIME_DIR="$t/run" XDG_STATE_HOME="$t/state" OMAMOBILE_AOD_CONF="$t/aod.conf" OMAMOBILE_KEYS_SYSFS="$t/sys"
bad=0
check() { if (($2)); then echo "ok - $1"; else echo "not ok - $1 ($3)"; bad=1; fi; }
ms() { echo $(($(date +%s%N) / 1000000)); }
fresh() { wait; rm -rf "$t"/run/* "$t"/state/* "$t/reading"; echo "$1" >"$t/locked"; echo 1800 >"$t/level"; : >"$t/levels"; echo 120.00 >"$t/rate"; echo 0 >"$t/transform"; echo true >"$t/dpms"; }
now() { echo "rate $(<"$t/rate"), level $(<"$t/level"), transform $(<"$t/transform")"; }

fresh true; a=$(ms); omarchy-brightness-display off; b=$(($(ms) - a))
check "turning off shows the low-power mode" "$([[ $(<"$t/rate") == 30.00 && -e $t/run/omamobile-aod ]] && echo 1 || echo 0)" "$(now)"
check "and doesn't wait for the light" $((b < 2500)) "$b ms"
[[ $(omamobile-aod check) == 55 ]] && r=1 || r=0
check "a check fits the level to a dim room" "$((r && $(<"$t/level") == 766))" "$(now)"
omamobile-aod check >/dev/null & for _ in {1..60}; do [[ -e $t/reading ]] && break; sleep 0.05; done
a=$(ms); omarchy-brightness-display on; b=$(($(ms) - a))
check "waking doesn't wait for a reading" $((b < 1500)) "$b ms"
wait
check "and the reading changes nothing afterwards" "$([[ $(<"$t/level") == 1800 && $(<"$t/rate") == 120.00 ]] && echo 1 || echo 0)" "$(now)"

fresh true; omarchy-brightness-display off & for _ in {1..60}; do [[ $(<"$t/rate") == 30.00 ]] && break; sleep 0.05; done
a=$(ms); omarchy-brightness-display on; b=$(($(ms) - a)); wait
check "a wake right after turning off is quick, and stays" "$([[ $b -lt 1500 && $(<"$t/rate") == 120.00 && $(<"$t/level") == 1800 && $(<"$t/dpms") == true && ! -e $t/run/omamobile-aod ]] && echo 1 || echo 0)" "$b ms, $(now)"

for android in "" 1; do
  name="the power key"; [[ -z $android ]] || name="the power key as Android's"
  fresh false; OMAMOBILE_POWER_KEY_ANDROID=$android bash "$here/bin/omamobile-keys" power-down; OMAMOBILE_POWER_KEY_ANDROID=$android bash "$here/bin/omamobile-keys" power-up
  omamobile-aod check >/dev/null
  check "$name: the display stays readable" "$(($(<"$t/level") == 766))" "$(now)"
  omarchy-brightness-display on
  check "$name: waking brings the user's brightness back" "$(($(<"$t/level") == 1800))" "$(now)"
done

fresh true; echo 1 >"$t/transform"; omarchy-brightness-display off; echo 0 >"$t/transform"; omarchy-brightness-display on
check "a display turned meanwhile stays turned" "$([[ $(<"$t/transform") == 0 && $(<"$t/rate") == 120.00 ]] && echo 1 || echo 0)" "$(now)"
exit $bad
