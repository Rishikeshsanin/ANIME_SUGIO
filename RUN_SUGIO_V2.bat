@echo off
setlocal
cd /d "%~dp0"
title ANIME SUGIO v2 - Local Studio
echo ANIME SUGIO v2 - isolated local environment
if not exist ".venv-v2\Scripts\python.exe" (
  py -3.12 -m venv .venv-v2
  if errorlevel 1 (
    echo Python 3.12 is required. Install it from python.org.
    pause
    exit /b 1
  )
)
".venv-v2\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-runtime.lock.txt
if errorlevel 1 goto fail
if not exist "data\catalog-current.csv" goto prepare
if not exist "data\catalog-current.manifest.json" goto prepare
goto start
:prepare
".venv-v2\Scripts\python.exe" tools\import_open_catalog.py
if errorlevel 1 goto fail
:start
set "SUGIO_CATALOG=data/catalog-current.csv"
set "SUGIO_ENV=development"
set "SUGIO_LOCAL_ACCOUNTS=1"
echo Open http://127.0.0.1:8000 in your browser.
echo Keep this window open. Local account data stays under data/private.
echo Press Ctrl+C to stop.
".venv-v2\Scripts\python.exe" -m uvicorn sugio.api:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto fail
exit /b 0
:fail
echo SUGIO could not start. Check the error above.
pause
exit /b 1
