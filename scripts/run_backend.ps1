$ErrorActionPreference = "Stop"
$BackendDir = Join-Path $PSScriptRoot "..\backend"
Set-Location $BackendDir

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
}

Write-Host "Running Alembic migrations..."
.\.venv\Scripts\python.exe -m alembic upgrade head

Write-Host "Starting Schedulix Backend on http://localhost:8000 ..."
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
