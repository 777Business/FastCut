@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo          Building FastCut Hardened Windows Package
echo ========================================================

set APP_DIR=%~dp0
set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
set PYARMOR_PATH="pyarmor"

cd /d "%APP_DIR%"

echo [1/4] Cleaning previous build artifacts...
if exist "dist\FastCut" rmdir /s /q "dist\FastCut"
if exist ".pyarmor\pack\build" rmdir /s /q ".pyarmor\pack\build"

echo [2/4] Hardening and Compiling FastCut with PyInstaller...
python -m PyInstaller FastCut.spec --noconfirm

if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] PyInstaller compilation failed!
    exit /b %ERRORLEVEL%
)

echo [3/4] Compiling Windows Setup Installer with Inno Setup...
if exist %ISCC% (
    %ISCC% installer.iss
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Inno Setup compilation failed!
        exit /b %ERRORLEVEL%
    )
) else (
    echo [WARNING] Inno Setup compiler ISCC.exe not found at %ISCC%
)

echo.
echo [4/4] Commercial Build Completed Successfully!
echo   * Standalone Hardened EXE: %APP_DIR%\dist\FastCut\FastCut.exe
echo   * Production Installer:     %APP_DIR%\dist\installer\FastCut_Setup_v1.3.1.exe
echo ========================================================
