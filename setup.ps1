# Job Auto v2.0 - PowerShell Setup Script
# Run with: powershell -ExecutionPolicy Bypass -File setup.ps1

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " Job Auto v2.0 - Windows Setup" -ForegroundColor Cyan  
Write-Host "============================================"
Write-Host ""

# Step 1: Fix pip
Write-Host "[1/4] Fixing pip..." -ForegroundColor Yellow
python -m ensurepip --upgrade 2>$null
python -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "     Trying curl method..." -ForegroundColor Gray
    Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile "get-pip.py" -UseBasicParsing
    python get-pip.py --quiet
    Remove-Item "get-pip.py" -ErrorAction SilentlyContinue
}
Write-Host "     pip OK" -ForegroundColor Green

# Step 2: Install packages
Write-Host "[2/4] Installing dependencies..." -ForegroundColor Yellow
python -m pip install fastapi "uvicorn[standard]" jinja2 python-multipart apscheduler openpyxl pdfplumber --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Installation failed." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}
Write-Host "     Dependencies installed" -ForegroundColor Green

# Step 3: Create folders
Write-Host "[3/4] Creating folders..." -ForegroundColor Yellow
@("logs","data","static\css","static\js") | ForEach-Object {
    New-Item -ItemType Directory -Force -Path $_ | Out-Null
}
Write-Host "     Folders created" -ForegroundColor Green

# Step 4: Resume check
Write-Host "[4/4] Checking resume..." -ForegroundColor Yellow
if (-not (Test-Path "resume.pdf")) {
    Write-Host ""
    Write-Host " WARNING: resume.pdf not found!" -ForegroundColor Red
    Write-Host " Copy your resume to: $((Get-Location).Path)\resume.pdf" -ForegroundColor Yellow
    Write-Host " Or set the path in the Settings page after launch." -ForegroundColor Gray
    Write-Host ""
} else {
    Write-Host "     resume.pdf found" -ForegroundColor Green
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host " Starting server at http://localhost:8010" -ForegroundColor Green
Write-Host " Press Ctrl+C to stop" -ForegroundColor Gray
Write-Host "============================================"
Write-Host ""

python -m uvicorn main:app --reload --host 127.0.0.1 --port 8010 --reload-dir . --reload-exclude "data/*" --reload-exclude "logs/*" --reload-exclude "__pycache__/*"
