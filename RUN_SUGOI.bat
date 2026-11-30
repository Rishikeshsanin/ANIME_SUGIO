@echo off
setlocal
title SUGOI Anime Discovery

cd /d "%~dp0"

echo.
echo ========================================
echo       SUGOI ANIME DISCOVERY
echo ========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment...
    py -m venv .venv 2>nul
    if errorlevel 1 python -m venv .venv
)

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo ERROR: Python 3.10 or newer was not found.
    echo Install Python from https://www.python.org/downloads/ and try again.
    pause
    exit /b 1
)

echo [2/3] Checking dependencies...
".venv\Scripts\python.exe" -c "import streamlit,pandas,numpy,sklearn,requests,plotly" 2>nul
if errorlevel 1 (
    echo Installing required packages. This first run may take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ERROR: Dependencies could not be installed.
        echo Check your internet connection, then run this file again.
        pause
        exit /b 1
    )
)

echo [3/3] Launching SUGOI...
echo.
echo Your browser should open automatically.
echo Keep this window open while using the app.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats=false

endlocal
