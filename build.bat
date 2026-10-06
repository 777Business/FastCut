@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo          Building FastCut Hardened Windows Package
echo ========================================================

set APP_DIR=C:\ShadowGarden\Apps\FastCut
set ISCC="C:\Users\carva\AppData\Local\Programs\Inno Setup 6\ISCC.exe"
set PYARMOR_PATH="C:\Users\carva\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\Scripts\pyarmor.exe"

cd /d "%APP_DIR%"

echo [1/4] Cleaning previous build artifacts...
if exist "dist\FastCut" rmdir /s /q "dist\FastCut"
if exist ".pyarmor\pack\build" rmdir /s /q ".pyarmor\pack\build"

echo [2/4] Hardening and Compiling FastCut with PyArmor + PyInstaller...
if exist %PYARMOR_PATH% (
    %PYARMOR_PATH% gen --pack FastCut.spec desktop_app.py server.py license_guard.py
) else (
    pyarmor gen --pack FastCut.spec desktop_app.py server.py license_guard.py
)

if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] PyArmor / PyInstaller compilation failed!
    pause
    exit /b %ERRORLEVEL%
)

echo [3/4] Compiling Windows Setup Installer with Inno Setup...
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
echo [4/4] Commercial Build Completed Successfully!
echo   * Standalone Hardened EXE: %APP_DIR%\dist\FastCut\FastCut.exe
echo   * Production Installer:     %APP_DIR%\dist\installer\FastCut_Setup_v1.0.0.exe
echo ========================================================
pause
