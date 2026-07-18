$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Virtual environment not found. Run: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

Write-Host "[SYSTEM] Starting Face Recognition Attendance System..."
Write-Host "[SYSTEM] Local URL: http://localhost:8001/authenticate"
& $Python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001
