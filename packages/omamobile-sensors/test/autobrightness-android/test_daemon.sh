#!/bin/bash
# SPDX-License-Identifier: MIT
# test_daemon.sh PROGRAM: test_daemon.py twice at once, with logind and with brightnessctl only
here=$(cd "$(dirname "$0")" && pwd); prog=$(realpath "$1"); top=$(mktemp -d); trap 'rm -rf "$top"' EXIT
for how in logind brightnessctl; do (
  w=$top/$how; mkdir -p "$w/run" "$w/bin" "$w/home"
  printf '#!/bin/sh\nfor v; do :; done; echo "$v" > "%s/sys/class/backlight/panel/brightness"\n' "$w" > "$w/bin/brightnessctl"; chmod +x "$w/bin/brightnessctl"
  export XDG_RUNTIME_DIR=$w/run HOME=$w/home PATH=$w/bin:$PATH
  dbus-run-session -- sh -c 'DBUS_SYSTEM_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS exec python3 -B "$@"' sh "$here/test_daemon.py" "$prog" "$w" $how > "$top/$how.out" 2>&1; echo $? > "$top/$how.rc"
) & done; wait
cat "$top"/*.out; [[ $(cat "$top"/*.rc | tr -d '\n') == 00 ]]
