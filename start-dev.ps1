# VeriOps AI — Quick Dev Launcher (PowerShell)
Write-Host "1. Ensuring PostgreSQL (pgvector) Docker container is running..." -ForegroundColor Cyan
docker compose up -d postgres

Write-Host "2. Starting FastAPI Backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\backend'; uv run uvicorn app.main:app --reload --port 8000"

Write-Host "3. Starting Next.js Mission Control on http://localhost:3000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\frontend'; npm run dev"

Write-Host "`nAll services launched!" -ForegroundColor Green
Write-Host " - Mission Control UI : http://localhost:3000"
Write-Host " - FastAPI Swagger    : http://localhost:8000/docs"
Write-Host " - n8n Automation     : http://localhost:5678"
