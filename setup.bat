@echo off
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 goto no_python

python -m venv .venv
if errorlevel 1 exit /b 1

call .venv\Scripts\activate.bat
pip install -r requirements.txt
if errorlevel 1 exit /b 1

playwright install chromium
if errorlevel 1 exit /b 1

echo.
echo Done. First run: run.bat
exit /b 0

:no_python
echo Python not found. Install Python 3.11+ and check "Add python.exe to PATH".
echo Download: https://www.python.org/downloads/
exit /b 1
