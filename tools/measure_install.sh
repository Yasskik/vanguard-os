#!/usr/bin/env bash
# Measurements labelled: box, not target device
set -uo pipefail
PREFIX="${1:?prefix}"
RUNS="${2:-3}"
TMP="$(mktemp -d)"
DATA="$TMP/data"
echo "label: box, not target device"
echo "date: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "prefix: $PREFIX"
printf '%-5s %-14s %-18s %-14s %-8s\n' run external_wall_s internal_to_shown_s peak_rss_kb plugin
for i in $(seq 1 "$RUNS"); do
  s=$(date +%s.%N)
  xvfb-run -a env QT_QPA_PLATFORM=xcb VANGUARD_DATA_DIR="$DATA" \
    "$PREFIX/bin/vanguard-os" --smoke --workspace real --report "$TMP/r$i.json" >/dev/null 2>&1
  rc=$?
  e=$(date +%s.%N)
  wall=$(python3 -c "print(round($e-$s,3))")
  internal=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['startup_to_shown_seconds'])")
  rss=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['peak_rss_kb'])")
  plugin=$(python3 -c "import json;print(json.load(open('$TMP/r$i.json'))['qt_platform_plugin'])")
  printf '%-5s %-14s %-18s %-14s %-8s exit=%s\n' "$i" "$wall" "$internal" "$rss" "$plugin" "$rc"
done
echo "install size: $(du -sh "$PREFIX" | cut -f1)"
rm -rf "$TMP"
