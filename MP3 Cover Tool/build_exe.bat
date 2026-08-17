@echo off
rem One-click build for the FULL version: cover embedding, drag-and-drop,
rem YouTube-thumbnail-as-cover, AND the YouTube song downloader (video +
rem playlists). Bundles yt-dlp and FFmpeg, so this .exe is much bigger
rem (~100+ MB) than the Lite build in the sibling folder.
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
rem mutagen = tags; pillow = resizing/preview/crop; tkinterdnd2 = drag-and-drop;
rem yt-dlp = YouTube downloading.
python -m pip install mutagen pillow tkinterdnd2 yt-dlp pyinstaller

rem --- make sure FFmpeg is available for bundling ---
if exist ffmpeg.exe goto have_ffmpeg
if exist "..\Downloader Test\ffmpeg.exe" (
    echo Copying FFmpeg from the "Downloader Test" folder...
    copy /y "..\Downloader Test\ffmpeg.exe" ffmpeg.exe >nul
    if exist "..\Downloader Test\ffprobe.exe" copy /y "..\Downloader Test\ffprobe.exe" ffprobe.exe >nul
    goto have_ffmpeg
)

echo.
echo FFmpeg not found nearby. Downloading a copy (one time, ~80 MB)...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference='Stop';" ^
  "$u='https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip';" ^
  "Invoke-WebRequest -Uri $u -OutFile ffmpeg.zip;" ^
  "Expand-Archive -Path ffmpeg.zip -DestinationPath ffmpeg_tmp -Force;" ^
  "$exe=Get-ChildItem -Path ffmpeg_tmp -Recurse -Filter ffmpeg.exe | Select-Object -First 1;" ^
  "$probe=Get-ChildItem -Path ffmpeg_tmp -Recurse -Filter ffprobe.exe | Select-Object -First 1;" ^
  "Copy-Item $exe.FullName -Destination ffmpeg.exe -Force;" ^
  "if ($probe) { Copy-Item $probe.FullName -Destination ffprobe.exe -Force }"
if errorlevel 1 (
    echo.
    echo Couldn't download FFmpeg automatically. Grab a Windows build from
    echo https://www.gyan.dev/ffmpeg/builds/ , drop ffmpeg.exe ^(and ffprobe.exe^)
    echo in this folder, and run this again.
    pause
    exit /b 1
)
rmdir /s /q ffmpeg_tmp >nul 2>&1
del ffmpeg.zip >nul 2>&1

:have_ffmpeg
echo.
echo Building MP3CoverTool.exe (bundles FFmpeg + yt-dlp; first build is
echo slower and the .exe will be ~100+ MB) ...
pyinstaller --noconfirm MP3CoverTool.spec
if errorlevel 1 (
    echo Build failed - see the messages above.
    pause
    exit /b 1
)

copy /y dist\MP3CoverTool.exe MP3CoverTool.exe >nul
echo.
echo Done! MP3CoverTool.exe is in this folder.
echo You can copy that single file anywhere - it needs nothing else installed.
pause
