#!/bin/sh
# Mac/Linux: sh mesin.sh tes   (pemasangan pertama otomatis, perlu internet)
D=$(cd "$(dirname "$0")" && pwd); V="$D/.venv"; export PYTHONUTF8=1
SIAP="$V/siap_$(uname -n).txt"
if [ ! -f "$SIAP" ]; then
  echo "Memasang simulator (sekali saja, perlu internet)..."
  rm -rf "$V"
  if command -v uv >/dev/null 2>&1; then
    uv venv -q --python 3.12 "$V" || exit 1
    if [ -d "$V/Scripts" ]; then B="$V/Scripts"; else B="$V/bin"; fi
    uv pip install -q --python "$V" --only-binary :all: -r "$D/requirements_mesin.txt" || exit 1
  else
    PY=""
    for p in python3.12 python3.13 python3.14 python3 python; do
      if "$p" -c 'import sys;sys.exit(not (3,12)<=sys.version_info[:2]<=(3,14))' >/dev/null 2>&1; then PY=$p; break; fi
    done
    [ -n "$PY" ] || { echo "Python 3.12, 3.13, atau 3.14 belum ada. Pasang dari https://www.python.org/downloads/"; exit 1; }
    "$PY" -m venv "$V" || exit 1
    if [ -d "$V/Scripts" ]; then B="$V/Scripts"; else B="$V/bin"; fi
    "$B/python" -m pip install --disable-pip-version-check -q --only-binary :all: -r "$D/requirements_mesin.txt" || exit 1
  fi
  echo ok > "$SIAP"; echo "Pemasangan selesai."
fi
if [ -d "$V/Scripts" ]; then B="$V/Scripts"; else B="$V/bin"; fi
exec "$B/python" "$D/mesin.py" "$@"
