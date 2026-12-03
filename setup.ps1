# One-time setup on Windows. Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File setup.ps1
# Add -Diarization to also install WhisperX for speaker labels.

param([switch]$Diarization)
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { python -m venv .venv }
}
. .\.venv\Scripts\Activate.ps1

Write-Host "Installing dependencies..." -ForegroundColor Cyan
python -m pip install --upgrade pip
pip install -r requirements.txt

if ($Diarization) {
    Write-Host "Installing WhisperX for speaker labels..." -ForegroundColor Cyan
    pip install -r requirements-diarization.txt
    if (-not (Test-Path ".env")) { Copy-Item .env.example .env }
    Write-Host "Add your Hugging Face token to .env (HF_TOKEN=...)" -ForegroundColor Yellow
}

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "FFmpeg not found. Install it with: winget install --id=Gyan.FFmpeg -e" -ForegroundColor Yellow
} else {
    Write-Host "FFmpeg found." -ForegroundColor Green
}

Write-Host ""
Write-Host "Done. Try:" -ForegroundColor Green
Write-Host '  .\.venv\Scripts\activate'
Write-Host '  python -m transcriber --input "data\input\your-file.mp4"'
