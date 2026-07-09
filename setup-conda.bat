@echo off
cd /d "%~dp0"

set "PYTHON_EXE="
if defined CONDA_ROOT if exist "%CONDA_ROOT%\python.exe" set "PYTHON_EXE=%CONDA_ROOT%\python.exe"
if not defined PYTHON_EXE if exist "D:\IT\Env\anaconda3\python.exe" set "PYTHON_EXE=D:\IT\Env\anaconda3\python.exe"
if not defined PYTHON_EXE set "PYTHON_EXE=python"

"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 goto no_python

echo Using: 
"%PYTHON_EXE%" --version

"%PYTHON_EXE%" -m venv .venv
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
echo Anaconda Python not found.
echo Expected: D:\IT\Env\anaconda3\python.exe
echo Or set CONDA_ROOT to your Anaconda install path.
exit /b 1
