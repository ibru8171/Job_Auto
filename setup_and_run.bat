@echo off
echo ============================================
echo  Job Auto v2.0 - Windows Setup
echo ============================================
echo.

REM Step 1: Fix pip if broken
echo [1/4] Fixing pip...
python -m ensurepip --upgrade 2>nul
python -m pip install --upgrade pip --quiet
if %errorlevel% neq 0 (
    echo Trying alternative pip fix...
    curl -o get-pip.py https://bootstrap.pypa.io/get-pip.py 2>nul
    python get-pip.py --quiet
    del get-pip.py 2>nul
)
echo      pip OK

REM Step 2: Install requirements
echo [2/4] Installing dependencies...
python -m pip install fastapi uvicorn[standard] jinja2 python-multipart apscheduler openpyxl pdfplumber --quiet
if %errorlevel% neq 0 (
    echo ERROR: Installation failed. Check your internet connection.
    pause
    exit /b 1
)
echo      Dependencies installed

REM Step 3: Create required folders
echo [3/4] Creating folders...
if not exist "logs" mkdir logs
if not exist "data" mkdir data
if not exist "static\css" mkdir static\css
if not exist "static\js" mkdir static\js
echo      Folders created

REM Step 4: Resume check
echo [4/4] Checking resume...
if not exist "resume.pdf" (
    echo.
    echo  WARNING: resume.pdf not found!
    echo  Please copy your resume PDF to:
    echo  %cd%\resume.pdf
    echo.
    echo  You can also set the path in Settings after starting.
) else (
    echo      resume.pdf found
)

echo.
echo ============================================
echo  Setup complete! Starting server...
echo  Open: http://localhost:8010
echo ============================================
echo.

python -m uvicorn main:app --reload --host 127.0.0.1 --port 8010 --reload-dir . --reload-exclude "data/*" --reload-exclude "logs/*" --reload-exclude "__pycache__/*"
