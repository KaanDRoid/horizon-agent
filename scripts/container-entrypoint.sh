#!/bin/sh
set -eu
if [ ! -f runtime/manifest.json ]; then
  python -m horizon seed
fi
exec python -m horizon serve --host 0.0.0.0
