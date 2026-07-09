@echo off
cd /d "%~dp0"

echo Building source package...
call pack-source.bat
if errorlevel 1 goto failed

echo.
echo Building portable package...
call pack-portable.bat
if errorlevel 1 goto failed

echo.
echo All packages created in dist\
echo   jd-work-order-reminder-source.zip
echo   jd-work-order-reminder-portable.zip
goto done

:failed
exit /b 1

:done
exit /b 0
