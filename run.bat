@echo off
title FastCut
cd /d "%~dp0"
python launch.py %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo FastCut encountered an issue. Please make sure Python and dependencies are installed:
    echo pip install -r requirements.txt
    pause
)
