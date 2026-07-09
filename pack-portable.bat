@echo off
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe goto no_venv

.venv\Scripts\python.exe scripts\build_portable.py
if errorlevel 1 exit /b 1

echo.
echo Done: dist\jd-work-order-reminder-portable.zip
exit /b 0

:no_venv
echo Virtual env not found. Run setup.bat first.
exit /b 1
