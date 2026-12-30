$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

Write-Host "=== ScopeLens Local Launcher (Team Tiger T37) ===" -ForegroundColor Cyan

if (-not (Test-Path (Join-Path $Backend ".venv"))) {
    Write-Host "[1/4] Creating Python virtual environment..."
    python -m venv (Join-Path $Backend ".venv")
}
if (-not (Test-Path (Join-Path $Backend ".env"))) {
    Copy-Item (Join-Path $Backend ".env.example") (Join-Path $Backend ".env")
    Write-Host "Created backend/.env from template. Paste your GEMINI_API_KEY inside backend/.env for live Gemini mode (leave blank to test Demo Heuristic Mode)." -ForegroundColor Yellow
}
Write-Host "[2/4] Installing backend Python dependencies..."
& (Join-Path $Backend ".venv\Scripts\python.exe") -m pip install -r (Join-Path $Backend "requirements.txt")

if (-not (Test-Path (Join-Path $Frontend ".env.local"))) {
    Copy-Item (Join-Path $Frontend ".env.example") (Join-Path $Frontend ".env.local")
}
if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    Write-Host "[3/4] Installing frontend npm dependencies..."
    Push-Location $Frontend
    npm install
    Pop-Location
}

Write-Host "[4/4] Starting Backend (port 8000) and Frontend (port 3000) in two windows..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Backend'; & '.\.venv\Scripts\uvicorn.exe' app.main:app --reload --port 8000 --env-file .env"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Frontend'; npm run dev"

Write-Host "Done! Open http://localhost:3000 in your browser (API health check: http://localhost:8000/api/health)." -ForegroundColor Cyan
