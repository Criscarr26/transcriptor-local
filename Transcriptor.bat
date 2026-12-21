@echo off
chcp 65001 >nul
title Local transcriber - do not close this window
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    py "_servidor_transcriptor.py"
    goto :fin
)

where python >nul 2>&1
if %errorlevel%==0 (
    python "_servidor_transcriptor.py"
    goto :fin
)

echo.
echo  Python was not found on this computer.
echo  Install it from https://www.python.org/downloads/
echo  and tick the "Add Python to PATH" box during setup.
echo.
pause

:fin
