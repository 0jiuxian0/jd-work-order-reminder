@echo off
cd /d "%~dp0"

set "PYTHON_EXE="
if exist .venv\Scripts\python.exe set "PYTHON_EXE=.venv\Scripts\python.exe"
if not defined PYTHON_EXE (
    where py >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=py -3"
)
if not defined PYTHON_EXE (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=python"
)

if not defined PYTHON_EXE goto no_python

"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 goto no_python

"%PYTHON_EXE%" scripts\build_source.py
if errorlevel 1 exit /b 1

echo.
echo Done: dist\jd-work-order-reminder-source.zip
exit /b 0

:no_python
echo Python not found. Install Python 3.11+ or run setup.bat first.
exit /b 1
