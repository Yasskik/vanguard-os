#!/usr/bin/env bash
# VANGUARD OS Level 00 - owner check for the Omarchy laptop (Arch Linux, Hyprland/Wayland, 4 GB RAM).
# Disposable spike check. Uses synthetic data only. Needs no network and installs nothing system-wide.
#
# How to run (in a terminal on the Omarchy laptop, from the folder that contains this script):
#     bash owner_check_omarchy.sh
# Optional: keep the window open for 10 s after it appears so you can look at it:
#     bash owner_check_omarchy.sh --show
#
# It records: OS / Omarchy info, CPU, RAM, Python and Qt/PySide6 versions, the Qt platform plugin
# that loaded (wayland expected on Omarchy), memory (peak RSS of the app), startup time, and an
# offline launch (inside a network namespace when 'unshare -rn' is permitted).
# Results go to ./owner_check_results/<date-time>/ and a summary is printed at the end.

set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAMP="$(date '+%Y%m%d-%H%M%S')"
OUT="$HERE/owner_check_results/$STAMP"
mkdir -p "$OUT"
LOG="$OUT/owner_check_log.txt"
SHOW_MS=0
[ "${1:-}" = "--show" ] && SHOW_MS=10000

say() { echo "$*" | tee -a "$LOG"; }

say "VANGUARD OS Level 00 owner check - $(date '+%Y-%m-%d %H:%M:%S %Z')"
say "results folder: $OUT"
say ""

say "== 1. System"
say "kernel: $(uname -srmo)"
[ -r /etc/os-release ] && say "os: $(. /etc/os-release; echo "$PRETTY_NAME")"
command -v omarchy-version >/dev/null 2>&1 && say "omarchy-version: $(omarchy-version 2>/dev/null)"
[ -r "$HOME/.local/share/omarchy/version" ] && say "omarchy version file: $(cat "$HOME/.local/share/omarchy/version")"
say "cpu: $(lscpu 2>/dev/null | sed -n 's/^Model name:[[:space:]]*//p') | cores: $(nproc)"
say "session type: ${XDG_SESSION_TYPE:-unset} | WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-unset} | DISPLAY=${DISPLAY:-unset} | XDG_CURRENT_DESKTOP=${XDG_CURRENT_DESKTOP:-unset}"
say "memory:"; free -m 2>/dev/null | tee -a "$LOG"
command -v pacman >/dev/null 2>&1 && pacman -Q python pyside6 qt6-base qt6-wayland qt6-charts 2>&1 | sed 's/^/pacman: /' | tee -a "$LOG"
command -v hyprctl >/dev/null 2>&1 && say "hyprland: $(hyprctl version 2>/dev/null | head -1)"
say ""

say "== 2. Python"
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  say "Python 3 not found. Install it with: sudo pacman -S python   (then run this script again)"
  exit 1
fi
say "python: $($PY --version 2>&1) at $(command -v $PY)"
if ! "$PY" -m venv --help >/dev/null 2>&1; then
  say "The venv module is missing. On Arch it is part of the 'python' package."
  exit 1
fi
say ""

say "== 3. Private environment for the spike (inside this folder, nothing system-wide)"
VENV="$HERE/.owner_check_venv"
if [ ! -x "$VENV/bin/python" ]; then
  "$PY" -m venv "$VENV" 2>&1 | tee -a "$LOG"
  WHEELS="$HERE/owner_check_wheels"
  if [ -f "$HERE/owner_check_wheels.sha256" ]; then
    (cd "$WHEELS" && sha256sum -c --quiet "../owner_check_wheels.sha256") && say "bundled wheels: sha256 OK" || { say "bundled wheels: sha256 MISMATCH - stopping"; exit 1; }
  fi
  if [ -d "$WHEELS" ] && ls "$WHEELS"/*.whl >/dev/null 2>&1; then
    say "installing PySide6 from bundled wheels (offline)"
    "$VENV/bin/python" -m pip install --no-index --find-links "$WHEELS" --require-hashes -r "$HERE/requirements-owner-check.lock" 2>&1 | tail -3 | tee -a "$LOG"
  else
    say "No bundled PySide6 found. Downloading PySide6 from PyPI (needs internet once)."
    "$VENV/bin/python" -m pip install "PySide6==6.12.1" 2>&1 | tail -3 | tee -a "$LOG"
  fi
fi
"$VENV/bin/python" - <<'PYEOF' 2>&1 | tee -a "$LOG"
import sys, sqlite3
import PySide6
from PySide6.QtCore import qVersion
print("PySide6", PySide6.__version__, "| Qt", qVersion(), "| Python", sys.version.split()[0], "| SQLite", sqlite3.sqlite_version)
PYEOF
if ! "$VENV/bin/python" -c 'import PySide6' 2>/dev/null; then
  say "PySide6 is not available in the private environment; stopping."
  exit 1
fi
say ""

say "== 4. Launch on the current desktop session (Wayland expected)"
S1=$(date +%s.%N)
if [ "$SHOW_MS" -gt 0 ]; then
  "$VENV/bin/python" "$HERE/main.py" --smoke --hold-ms "$SHOW_MS" --report "$OUT/launch_session.json" --screenshot "$OUT/session_window.png" > "$OUT/launch_session_stderr.txt" 2>&1
else
  "$VENV/bin/python" "$HERE/main.py" --smoke --report "$OUT/launch_session.json" --screenshot "$OUT/session_window.png" > "$OUT/launch_session_stderr.txt" 2>&1
fi
RC=$?
E1=$(date +%s.%N)
say "exit code: $RC | external wall time incl. process exit: $("$PY" -c "print(round($E1-$S1,3))" 2>/dev/null || echo n/a) s"
if [ -f "$OUT/launch_session.json" ]; then
  "$VENV/bin/python" - "$OUT/launch_session.json" <<'PYEOF' 2>&1 | tee -a "$LOG"
import json, sys
r = json.load(open(sys.argv[1]))
print("Qt platform plugin loaded:", r.get("qt_platform_plugin"))
print("startup to window shown (app timer):", r.get("startup_to_shown_seconds"), "s")
print("peak RSS:", r.get("peak_rss_kb"), "KiB (~", round(r.get("peak_rss_kb", 0) / 1024, 1), "MiB)")
print("fonts loaded:", ", ".join(sorted(set(r.get("fonts_loaded", {}).values()))))
PYEOF
else
  say "no report written; see $OUT/launch_session_stderr.txt"
  tail -20 "$OUT/launch_session_stderr.txt" | tee -a "$LOG"
fi
say ""

say "== 5. Offline launch"
OFF_OK="Not run"
if unshare -rn true 2>/dev/null; then
  unshare -rn "$VENV/bin/python" "$HERE/main.py" --smoke --report "$OUT/launch_offline.json" > "$OUT/launch_offline_stderr.txt" 2>&1
  RC=$?
  if [ $RC -eq 0 ]; then OFF_OK="Passed (unshare -rn, exit 0)"; else OFF_OK="Failed (exit $RC)"; fi
  say "offline launch in network namespace: $OFF_OK"
else
  say "unshare -rn is not permitted on this machine."
  say "To test offline by hand: turn off Wi-Fi (or run 'nmcli networking off'), then run:"
  say "    $VENV/bin/python $HERE/main.py"
  say "and check the window opens. Then turn Wi-Fi back on."
fi
say ""

say "== 6. Storage check (SQLite, Decimal text, snapshot/restore)"

if "$VENV/bin/python" -m pytest --version >/dev/null 2>&1; then
  (cd "$HERE" && "$VENV/bin/python" -m pytest -q -p no:cacheprovider tests) 2>&1 | tail -3 | tee -a "$LOG"
else
  say "pytest not available; storage tests skipped."
fi
say ""

say "== Summary (please send this back)"
say "log: $LOG"
say "screenshot: $OUT/session_window.png"
say "offline launch: $OFF_OK"
say "Done."
