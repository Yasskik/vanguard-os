#!/usr/bin/env bash
# VANGUARD OS Level 01: venv + launcher + .desktop install into a prefix (test or ~/.local).
set -euo pipefail
PREFIX=""
PY="${PYTHON:-python3}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --python) PY="$2"; shift 2 ;;
    *) echo "unknown: $1" >&2; exit 2 ;;
  esac
done
[ -n "$PREFIX" ] || { echo "--prefix required" >&2; exit 2; }

APP="$PREFIX/share/vanguard-os"
mkdir -p "$APP" "$PREFIX/bin" "$PREFIX/share/applications"

echo "== create venv"
"$PY" -m venv --without-pip "$APP/venv"

echo "== install packages (offline copy from project .venv when present)"
if [ -x "$HERE/.venv/bin/python" ]; then
  SRC_SITE="$("$HERE/.venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
  DST_SITE="$("$APP/venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
  for item in PySide6 shiboken6 openpyxl et_xmlfile; do
    cp -a "$SRC_SITE/$item" "$DST_SITE/"
  done
  for di in "$SRC_SITE"/pyside6*.dist-info "$SRC_SITE"/shiboken6*.dist-info "$SRC_SITE"/openpyxl*.dist-info "$SRC_SITE"/et_xmlfile*.dist-info; do
    [ -e "$di" ] && cp -a "$di" "$DST_SITE/"
  done
else
  echo "project .venv missing; cannot offline-copy PySide6" >&2
  exit 1
fi

echo "== copy application"
mkdir -p "$APP/app"
cp -a "$HERE/src/vanguard" "$APP/app/"
cp -a "$HERE/fixtures" "$APP/app/"
# Make vanguard importable
cat > "$APP/venv/lib/python3.13/site-packages/vanguard.pth" <<EOF
$APP/app
EOF
# Fallback for other python versions
for sp in "$APP/venv"/lib/python*/site-packages; do
  echo "$APP/app" > "$sp/vanguard.pth"
done

echo "== launcher"
cat > "$PREFIX/bin/vanguard-os" <<LAUNCH
#!/usr/bin/env bash
exec "$APP/venv/bin/python" -m vanguard "\$@"
LAUNCH
chmod +x "$PREFIX/bin/vanguard-os"

echo "== desktop entry"
cat > "$PREFIX/share/applications/vanguard-os.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=VANGUARD OS
Comment=Offline financial research workstation
Exec=$PREFIX/bin/vanguard-os
Terminal=false
Categories=Office;Finance;
DESK

"$APP/venv/bin/python" -c 'import PySide6, openpyxl, vanguard; print("installed", vanguard.__version__, "PySide6", PySide6.__version__, "openpyxl", openpyxl.__version__)'
if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$PREFIX/share/applications/vanguard-os.desktop" && echo "desktop-file-validate: OK"
fi
echo "install complete: $PREFIX"
