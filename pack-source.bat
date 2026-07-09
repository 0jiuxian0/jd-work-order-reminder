@echo off
cd /d "%~dp0"

set PYTHON_EXE=
if exist .venv\Scripts\python.exe set PYTHON_EXE=.venv\Scripts\python.exe
if not defined PYTHON_EXE if exist D:\IT\Env\anaconda3\python.exe set PYTHON_EXE=D:\IT\Env\anaconda3\python.exe
if not defined PYTHON_EXE set PYTHON_EXE=python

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
