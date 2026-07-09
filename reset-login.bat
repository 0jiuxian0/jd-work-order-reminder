@echo off
cd /d "%~dp0"

if exist storage\browser_state.json (
    del /q storage\browser_state.json
    echo Deleted: storage\browser_state.json
) else (
    echo No login state found: storage\browser_state.json
)

echo.
echo Run run.bat and login again in the browser window.
exit /b 0
