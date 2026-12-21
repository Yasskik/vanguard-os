#!/usr/bin/env bash
# VANGUARD OS Level 00 spike: venv + launcher + .desktop install test.
# Usage: install_spike.sh --prefix DIR [--wheelhouse DIR] [--python PY]
# Installs into DIR (a temporary prefix for testing), never into system folders.
# Default source of PySide6: the spike's own venv site-packages (offline copy), so no download.
set -euo pipefail

PREFIX=""
WHEELHOUSE=""
PY="${PYTHON:-python3}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --wheelhouse) WHEELHOUSE="$2"; shift 2 ;;
    --python) PY="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$PREFIX" ] || { echo "--prefix is required" >&2; exit 2; }

APP="$PREFIX/share/vanguard-os-spike"
mkdir -p "$APP" "$PREFIX/bin" "$PREFIX/share/applications"

echo "== create venv"
"$PY" -m venv "$APP/venv"

echo "== install PySide6 (offline)"
if [ -n "$WHEELHOUSE" ]; then
  "$APP/venv/bin/python" -m pip install --no-index --find-links "$WHEELHOUSE" --require-hashes -r "$HERE/requirements-runtime.lock"
else
  SRC_SITE="$("$HERE/.venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
  DST_SITE="$("$APP/venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
  for item in PySide6 shiboken6; do
    cp -a "$SRC_SITE/$item" "$DST_SITE/"
  done
  for di in "$SRC_SITE"/pyside6*.dist-info "$SRC_SITE"/shiboken6*.dist-info; do
    [ -e "$di" ] && cp -a "$di" "$DST_SITE/"
  done
fi

echo "== copy spike application and bundled fonts"
mkdir -p "$APP/app"
cp "$HERE/main.py" "$HERE/spike_storage.py" "$HERE/spike_data.py" \
   "$HERE/synthetic_corporate_facts.csv" "$HERE/synthetic_corporate_source.md" "$APP/app/"
cp -a "$HERE/assets" "$APP/app/"

echo "== launcher"
cat > "$PREFIX/bin/vanguard-os-spike" <<LAUNCH
#!/usr/bin/env bash
exec "$APP/venv/bin/python" "$APP/app/main.py" "\$@"
LAUNCH
chmod +x "$PREFIX/bin/vanguard-os-spike"

echo "== desktop entry"
cat > "$PREFIX/share/applications/vanguard-os-spike.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=VANGUARD OS (Level 00 spike)
Comment=Disposable offline spike - synthetic data only
Exec=$PREFIX/bin/vanguard-os-spike
Terminal=false
Categories=Office;Finance;
DESK

echo "== verify"
"$APP/venv/bin/python" -c 'import PySide6, sys; print("installed PySide6", PySide6.__version__, "python", sys.version.split()[0])'
if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$PREFIX/share/applications/vanguard-os-spike.desktop" && echo "desktop-file-validate: OK"
else
  echo "desktop-file-validate: not installed (skipped)"
fi
echo "install complete: $PREFIX"
