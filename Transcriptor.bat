@echo off
chcp 65001 >nul
title Transcriptor local - no cierres esta ventana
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
echo  No se encontro Python en este equipo.
echo  Instalalo desde https://www.python.org/downloads/
echo  y marca la casilla "Add Python to PATH" durante la instalacion.
echo.
pause

:fin
