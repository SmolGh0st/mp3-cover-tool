# -*- mode: python ; coding: utf-8 -*-

# tkinterdnd2 ships native tkdnd libraries that must be collected into the
# bundle, or drag-and-drop silently won't work in the built .exe. yt-dlp
# similarly needs its data files collected for the YouTube downloader.
from PyInstaller.utils.hooks import collect_all
import os

dnd_datas, dnd_binaries, dnd_hiddenimports = collect_all('tkinterdnd2')
yt_datas, yt_binaries, yt_hiddenimports = collect_all('yt_dlp')

datas = dnd_datas + yt_datas + [('app_icon.ico', '.')]
binaries = dnd_binaries + yt_binaries

# Bundle FFmpeg/FFprobe if build_exe.bat placed them next to this .spec.
# yt-dlp's audio extraction (FFmpegExtractAudio) needs FFmpeg; without it
# bundled, the app falls back to a system FFmpeg on PATH if one exists.
for exe_name in ("ffmpeg.exe", "ffprobe.exe"):
    if os.path.exists(exe_name):
        binaries.append((exe_name, "."))

a = Analysis(
    ['mp3_cover_tool.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=dnd_hiddenimports + yt_hiddenimports,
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
    name='MP3CoverTool',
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
