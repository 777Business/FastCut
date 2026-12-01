# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None
BASE_DIR = Path(SPECPATH) if 'SPECPATH' in locals() else Path(__file__).resolve().parent

added_files = [
    (str(BASE_DIR / "static"), "static"),
]

hidden_imports = [
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "fastapi",
    "starlette",
    "webview",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "pydantic",
    "fastmcp",
    "mcp",
    "clr",
    "pythonnet",
    "tkinter",
    "tkinter.filedialog",
    "premiere_xml_builder",
    "fcpxml_builder",
    "license_guard",
    "editor_integrator",
    "psutil",
    "winreg"
]

excludes = [
    "torch",
    "torchaudio",
    "torchvision",
    "diffusers",
    "transformers",
    "scipy",
    "pandas",
    "matplotlib",
    "numpy.testing",
    "IPython",
    "pytest",
    "unittest",
    "onnxruntime",
    "cv2"
]

a = Analysis(
    ['desktop_app.py'],
    pathex=[str(BASE_DIR)],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FastCut',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(BASE_DIR / 'static' / 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='FastCut',
)
