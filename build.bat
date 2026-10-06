@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo          Building FastCut Windows Package
echo ========================================================

set APP_DIR=C:\ShadowGarden\Apps\FastCut
set ISCC="C:\Users\carva\AppData\Local\Programs\Inno Setup 6\ISCC.exe"

cd /d "%APP_DIR%"

echo [1/3] Compiling FastCut Standalone Application with PyInstaller...
python -m PyInstaller FastCut.spec --noconfirm
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] PyInstaller compilation failed!
    pause
    exit /b %ERRORLEVEL%
)

echo [2/3] Compiling Windows Setup Installer with Inno Setup...
if exist %ISCC% (
    %ISCC% installer.iss
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Inno Setup compilation failed!
        pause
        exit /b %ERRORLEVEL%
    )
) else (
    echo [WARNING] Inno Setup compiler ISCC.exe not found at %ISCC%
)

echo.
echo [3/3] Build Completed Successfully!
echo   * Standalone EXE: %APP_DIR%\dist\FastCut\FastCut.exe
echo   * Setup Installer: %APP_DIR%\dist\installer\FastCut_Setup_v1.0.0.exe
echo ========================================================
pause
