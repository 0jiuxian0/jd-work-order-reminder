@echo off
cd /d "%~dp0"

set "PYTHON_EXE="
if defined CONDA_ROOT if exist "%CONDA_ROOT%\python.exe" set "PYTHON_EXE=%CONDA_ROOT%\python.exe"
if not defined PYTHON_EXE (
    where py >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=py -3"
)
if not defined PYTHON_EXE (
    where python >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=python"
)

if not defined PYTHON_EXE goto no_python

echo Using:
%PYTHON_EXE% --version

%PYTHON_EXE% -m venv .venv
if errorlevel 1 exit /b 1

call .venv\Scripts\activate.bat
pip install -r requirements.txt
if errorlevel 1 exit /b 1

playwright install chromium
if errorlevel 1 exit /b 1

echo.
echo Done. Run: run.bat
exit /b 0

:no_python
echo Python not found.
echo Install Python 3.11+ and add to PATH, or set CONDA_ROOT to your Conda install path.
exit /b 1
