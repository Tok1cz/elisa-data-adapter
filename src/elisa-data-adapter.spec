# -*- mode: python ; coding: utf-8 -*-

import os

from PyInstaller.utils.hooks import collect_data_files

ICON_PATH = os.path.join(SPECPATH, '..', 'doc.ico')

# Bundle our own resources plus CustomTkinter's themes/assets (loaded from disk
# at runtime, so PyInstaller must ship them alongside the exe).
datas = [
    (os.path.join(SPECPATH, 'third_party_licenses'), 'third_party_licenses'),
    (ICON_PATH, '.'),
]
datas += collect_data_files('customtkinter')

a = Analysis(
    ['launcher.py'],
    pathex=[SPECPATH],
    binaries=[],
    datas=datas,
    hiddenimports=['pyodbc', 'customtkinter', 'darkdetect'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='elisa-data-adapter',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON_PATH,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='elisa-data-adapter',
)
