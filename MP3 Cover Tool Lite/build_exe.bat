@echo off
rem One-click build for the LITE version: cover embedding only, no YouTube
rem song downloader. Produces a small (~12 MB) standalone MP3CoverToolLite.exe.
rem Requires Python 3 from python.org (check "Add python.exe to PATH" on install).

cd /d "%~dp0"

echo Setting up build environment...
python -m venv buildenv
if errorlevel 1 (
    echo.
    echo Python was not found. Install it from https://www.python.org/downloads/
    echo and make sure "Add python.exe to PATH" is checked, then run this again.
    pause
    exit /b 1
)

call buildenv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
rem mutagen = tags; pillow = resizing/preview; tkinterdnd2 = drag-and-drop.
rem (No yt-dlp / FFmpeg — that's what keeps this build small.)
python -m pip install mutagen pillow tkinterdnd2 pyinstaller

echo Building MP3CoverToolLite.exe ...
rem Build from the .spec so drag-and-drop data and the icon are bundled and
rem UPX stays off (UPX packing commonly trips antivirus false positives).
pyinstaller --noconfirm MP3CoverTool.spec
if errorlevel 1 (
    echo Build failed - see the messages above.
    pause
    exit /b 1
)

copy /y dist\MP3CoverToolLite.exe MP3CoverToolLite.exe >nul
echo.
echo Done! MP3CoverToolLite.exe is in this folder.
echo You can copy that single file anywhere - it needs nothing else installed.
pause
