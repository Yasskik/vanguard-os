#!/usr/bin/env bash
# Measures the installed spike: cold start, peak RSS, install size. BOX, NOT TARGET DEVICE.
# Usage: measure_spike.sh PREFIX [RUNS]
set -uo pipefail
PREFIX="${1:?prefix}"; RUNS="${2:-5}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP="$(mktemp -d)"
echo "label: box, not target device (box has ~15 GiB RAM; target laptop has 4 GB)"
echo "date: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "prefix: $PREFIX"
echo "runs: $RUNS (run 1 = first launch after install in this session; later runs may use warm page cache)"
echo "method: external wall clock from just before launching the installed launcher under Xvfb (xcb) until the process exits; the app exits right after the main window is shown (--smoke). Internal 'startup_to_shown_seconds' is the app timer from interpreter start to window shown."
printf '%-5s %-14s %-18s %-14s %-8s\n' run external_wall_s internal_to_shown_s peak_rss_kb plugin
for i in $(seq 1 "$RUNS"); do
  s=$(date +%s.%N)
  xvfb-run -a env QT_QPA_PLATFORM=xcb "$PREFIX/bin/vanguard-os-spike" --smoke --report "$TMP/r$i.json" >/dev/null 2>&1
  rc=$?
  e=$(date +%s.%N)
  wall=$(python3 -c "print(round($e-$s,3))")
  internal=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['startup_to_shown_seconds'])")
  rss=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['peak_rss_kb'])")
  plugin=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['qt_platform_plugin'])")
  printf '%-5s %-14s %-18s %-14s %-8s exit=%s\n' "$i" "$wall" "$internal" "$rss" "$plugin" "$rc"
done
echo
echo "== /usr/bin/time peak RSS (if GNU time installed)"
if [ -x /usr/bin/time ]; then
  xvfb-run -a /usr/bin/time -v env QT_QPA_PLATFORM=xcb "$PREFIX/bin/vanguard-os-spike" --smoke --report "$TMP/rt.json" 2>&1 | grep -E 'Maximum resident|Elapsed|Exit status'
else
  echo "/usr/bin/time not installed; peak RSS taken from resource.getrusage ru_maxrss in the app report"
fi
echo
echo "== install size"
du -sh "$PREFIX"
du -sh "$PREFIX"/* 2>/dev/null
du -sh "$PREFIX/share/vanguard-os-spike"/* 2>/dev/null
echo "apparent size (bytes): $(du -sb "$PREFIX" | cut -f1)"
rm -rf "$TMP"
