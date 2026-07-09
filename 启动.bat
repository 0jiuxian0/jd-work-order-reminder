@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

set "ROOT=%~dp0"

if not exist storage mkdir storage

if exist "%ROOT%runtime\python\python.exe" goto ensure_with_project_python

echo First run: setting up project-local runtime...

set "BOOTSTRAP="
call :try_python "%ROOT%.venv\Scripts\python.exe"
if not defined BOOTSTRAP for %%V in (313 312 311 310) do (
    if not defined BOOTSTRAP call :try_python "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
if not defined BOOTSTRAP for %%V in (313 312 311 310) do (
    if not defined BOOTSTRAP call :try_python "%ProgramFiles%\Python%%V\python.exe"
)
if not defined BOOTSTRAP call :try_launcher py -3
if not defined BOOTSTRAP call :try_launcher python

if defined BOOTSTRAP (
    echo Using bootstrap Python: !BOOTSTRAP!
    !BOOTSTRAP! "%ROOT%scripts\ensure_runtime.py"
    if errorlevel 1 goto setup_failed
    goto run
)

echo No working Python on PATH. Bootstrapping with PowerShell...
set "PS_EXE=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "!PS_EXE!" set "PS_EXE=powershell"
"!PS_EXE!" -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\bootstrap.ps1"
if errorlevel 1 goto setup_failed
"%ROOT%runtime\python\python.exe" "%ROOT%scripts\ensure_runtime.py"
if errorlevel 1 goto setup_failed
goto run

:ensure_with_project_python
"%ROOT%runtime\python\python.exe" "%ROOT%scripts\ensure_runtime.py"
if errorlevel 1 goto setup_failed

:run
if not exist "%ROOT%runtime\python\python.exe" goto setup_failed
set "PLAYWRIGHT_BROWSERS_PATH=%ROOT%browsers"
set "PYTHONPATH=%ROOT%"
set "PYTHONUTF8=1"
"%ROOT%runtime\python\python.exe" "%ROOT%main.py" %*
goto done

:try_python
if not exist "%~1" exit /b 0
call :validate_python "%~1"
exit /b 0

:try_launcher
call :validate_python %*
exit /b 0

:validate_python
set "CAND=%*"
set "PY_PATH="
for /f "delims=" %%E in ('!CAND! -c "import sys; print(sys.executable)" 2^>nul') do set "PY_PATH=%%E"
if "!PY_PATH!"=="" exit /b 0
echo !PY_PATH! | findstr /i "WindowsApps" >nul && exit /b 0
echo !PY_PATH! | findstr /i "Microsoft\\WindowsApps" >nul && exit /b 0
set "BOOTSTRAP=!CAND!"
exit /b 0

:setup_failed
echo.
echo Setup failed.
if not exist "%ROOT%runtime\python\python.exe" (
    echo Project Python was not installed. Common causes:
    echo   - Windows Store python stub on PATH ^(does nothing^)
    echo   - Network blocked while downloading runtime/python
    echo   - PowerShell blocked by company policy
    echo.
    echo Try: install Python 3.11+ from python.org, or use the portable zip.
) else (
    echo See messages above for details.
)
pause
exit /b 1

:done
if errorlevel 1 pause
endlocal
