@echo off
title GR Notebook House - Installer
color 0A

echo ============================================================
echo   GR Notebook House - Billing and Inventory System
echo   Installer v1.0
echo ============================================================
echo.

:: ── Check Python ────────────────────────────────────────────────────────────
echo [1/4] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python is not installed or not in PATH.
    echo.
    echo  Please install Python 3.10 or higher from:
    echo    https://www.python.org/downloads/
    echo.
    echo  IMPORTANT: During installation, check the box:
    echo    "Add Python to PATH"
    echo.
    pause
    exit /b 1
)
python --version
echo  Python found.
echo.

:: ── Create venv ──────────────────────────────────────────────────────────────
echo [2/4] Creating virtual environment...
if exist venv (
    echo  Virtual environment already exists. Skipping.
) else (
    python -m venv venv
    if errorlevel 1 (
        echo  ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo  Virtual environment created.
)
echo.

:: ── Install packages ─────────────────────────────────────────────────────────
echo [3/4] Installing required packages (Flask, ReportLab)...
call venv\Scripts\pip install --upgrade pip --quiet
call venv\Scripts\pip install -r app\requirements.txt
if errorlevel 1 (
    echo.
    echo  ERROR: Package installation failed.
    echo  Check your internet connection and try again.
    pause
    exit /b 1
)
echo  All packages installed successfully.
echo.

:: ── Create launcher shortcut ─────────────────────────────────────────────────
echo [4/4] Creating launcher...
(
echo @echo off
echo title GR Notebook House
echo cd /d "%%~dp0app"
echo ..\venv\Scripts\python app.py
echo pause
) > start_app.bat

echo  Launcher created: start_app.bat
echo.

echo ============================================================
echo   Installation Complete!
echo ============================================================
echo.
echo   To start the application:
echo     Double-click  start_app.bat
echo     Then open your browser and go to:
echo       http://localhost:5000
echo.
echo   Or run start_app.bat from this folder at any time.
echo ============================================================
echo.
set /p LAUNCH=Launch the app now? (Y/N): 
if /i "%LAUNCH%"=="Y" (
    start start_app.bat
    timeout /t 3 >nul
    start http://localhost:5000
)
echo.
pause
