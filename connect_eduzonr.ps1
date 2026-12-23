# One-click PowerShell setup for EduZonr OAuth tokens + GitHub push helper
$ErrorActionPreference = "Stop"

$EduRoot = "C:\Users\dell\.gemini\antigravity\scratch\eduzonr-automation"
$VenvPy  = "C:\Users\dell\.gemini\antigravity\scratch\yaadein-youtube-automation\.venv\Scripts\python.exe"
$PyBin   = if (Test-Path $VenvPy) { $VenvPy } else { "python" }

Write-Host "=== EduZonr One-Click Setup ===" -ForegroundColor Cyan

# 1. Run connect_eduzonr.py (auto-copies client_secret*.json from Downloads & authorizes both tokens)
Set-Location $EduRoot
& $PyBin "$EduRoot\connect_eduzonr.py"
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nDownload client_secret_*.json from Google Cloud Console (prinze2035@gmail.com) first, then re-run this script." -ForegroundColor Yellow
    exit 1
}

# 2. Verify pipeline health
& $PyBin "$EduRoot\verify_pipeline.py"

# 3. Open GitHub Secrets page so user can paste the 5 secrets easily
Write-Host "`nOpening GitHub Secrets page for prinze2035/eduzonr-automation..." -ForegroundColor Green
Start-Process "https://github.com/prinze2035/eduzonr-automation/settings/secrets/actions"
Write-Host "`nFiles ready in: $EduRoot" -ForegroundColor Cyan
Write-Host "  - client_secrets.json  -> EDUZONR_CLIENT_SECRETS"
Write-Host "  - token.json           -> EDUZONR_TOKEN"
Write-Host "  - comment_token.json   -> EDUZONR_COMMENT_TOKEN"
Write-Host "  - .env                 -> EDUZONR_ENV"
Write-Host "  - (your Gemini key)    -> GEMINI_API_KEY"
