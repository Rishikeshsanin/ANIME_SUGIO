#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
python3.12 -m venv .venv-v2
. .venv-v2/bin/activate
python -m pip install -r requirements-runtime.lock.txt
if [ ! -f data/catalog-current.csv ] || [ ! -f data/catalog-current.manifest.json ]; then
  python tools/import_open_catalog.py
fi
export SUGIO_CATALOG=data/catalog-current.csv
export SUGIO_ENV=development
export SUGIO_LOCAL_ACCOUNTS=1
echo "Open http://127.0.0.1:8000. Press Ctrl+C to stop."
exec python -m uvicorn sugio.api:app --host 127.0.0.1 --port 8000
