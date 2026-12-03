$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Test-Path '.venv')) {
    py -m venv .venv
}

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt

if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    Write-Host 'Created .env from .env.example. Add your Supabase project URL and publishable key.' -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'Setup completed. Configure .env and run: .\.venv\Scripts\python.exe -m streamlit run app.py' -ForegroundColor Green
