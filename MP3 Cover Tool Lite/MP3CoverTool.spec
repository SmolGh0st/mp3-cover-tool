# -*- mode: python ; coding: utf-8 -*-

# tkinterdnd2 ships native tkdnd libraries that must be collected into the
# bundle, or drag-and-drop silently won't work in the built .exe.
from PyInstaller.utils.hooks import collect_all

dnd_datas, dnd_binaries, dnd_hiddenimports = collect_all('tkinterdnd2')

datas = dnd_datas + [('app_icon.ico', '.')]

a = Analysis(
    ['mp3_cover_tool.py'],
    pathex=[],
    binaries=dnd_binaries,
    datas=datas,
    hiddenimports=dnd_hiddenimports,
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
    a.binaries,
    a.datas,
    [],
    name='MP3CoverToolLite',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX packing commonly trips SmartScreen/antivirus heuristics.
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app_icon.ico',
)
