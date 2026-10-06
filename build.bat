@echo off
title Building FastCut Standalone Executable
cd /d "%~dp0"

echo [1/2] Compiling FastCut with PyInstaller...
pyinstaller --clean -y FastCut.spec

if %ERRORLEVEL% NEQ 0 (
    echo [!] Build failed!
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [2/2] Build successful!
echo Standalone executable created in: dist\FastCut\FastCut.exe
echo.
pause
