@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title ShiSongXiaoJian - Recitation Assistant

rem Keep this file ASCII-only: cmd reads .bat with the OEM code page,
rem so Chinese text here would turn into garbled characters.
rem All Chinese messages are printed by app.py instead.

if not exist ".venv\Scripts\python.exe" goto novenv

".venv\Scripts\python.exe" app.py %*
if errorlevel 1 goto failed
goto end

:novenv
echo.
echo [ERROR] Python virtual environment not found: .venv
echo Run these two commands in this folder first:
echo     python -m venv .venv
echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
pause
goto end

:failed
echo.
echo [ERROR] Server exited unexpectedly. See the message above.
pause

:end
endlocal