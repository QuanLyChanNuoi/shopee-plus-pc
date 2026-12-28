# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: một file .exe duy nhất, không hiện cửa sổ console.

Build trên Windows:
    pyinstaller --noconfirm ShopeePlusFree.spec
Kết quả: dist/ShopeePlusFree.exe
"""
import os

block_cipher = None
BASE = os.path.abspath(os.path.dirname(SPEC)) if "SPEC" in globals() else os.getcwd()

a = Analysis(
    [os.path.join(BASE, "shopee_plus_free.py")],
    pathex=[BASE],
    binaries=[],
    datas=[(os.path.join(BASE, "app.ico"), ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["numpy", "pandas", "matplotlib", "PIL"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ShopeePlusFree",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # app cửa sổ, không hiện console đen
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(BASE, "app.ico"),
)
