@echo off
echo ================================================
echo    AI Expense Tracker - Setup and Launch
echo ================================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.9+
    pause
    exit /b 1
)

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Launching AI Expense Tracker...
python main.py
pause
