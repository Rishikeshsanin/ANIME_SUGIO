$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "========================================" -ForegroundColor Magenta
Write-Host "       SUGOI ANIME DISCOVERY" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Magenta
Write-Host ""

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[1/3] Creating virtual environment..." -ForegroundColor Yellow
    try { py -m venv .venv } catch { python -m venv .venv }
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Python 3.10 or newer was not found. Install Python and run this launcher again."
}

Write-Host "[2/3] Checking dependencies..." -ForegroundColor Yellow
& ".venv\Scripts\python.exe" -c "import streamlit,pandas,numpy,sklearn,requests,plotly" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing required packages..." -ForegroundColor Yellow
    & ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
}

Write-Host "[3/3] Launching SUGOI..." -ForegroundColor Green
& ".venv\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats=false
