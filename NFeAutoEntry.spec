# -*- mode: python ; coding: utf-8 -*-
import json
import os
from pathlib import Path

from PyInstaller.building.datastruct import Tree
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('playwright')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

playwright_package = Path('.venv/Lib/site-packages/playwright')
browsers_manifest = (
    playwright_package / 'driver/package/browsers.json'
)
chromium_revision = next(
    browser['revision']
    for browser in json.loads(
        browsers_manifest.read_text(encoding='utf-8')
    )['browsers']
    if browser['name'] == 'chromium'
)
chromium_directory = (
    Path(os.environ['LOCALAPPDATA'])
    / 'ms-playwright'
    / f'chromium-{chromium_revision}'
)
if not chromium_directory.is_dir():
    raise SystemExit(
        'Chromium do Playwright nao encontrado. '
        'Execute: python -m playwright install chromium'
    )
chromium_files = Tree(
    str(chromium_directory),
    prefix=f'ms-playwright/chromium-{chromium_revision}',
    typecode='BINARY',
)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    a.binaries + chromium_files,
    a.datas,
    [],
    name='NotaÁgil',
    icon='assets\\IconNotaAgil.ico',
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
)
