# MP3 Cover Tool - Lite

The small version. Adds album cover images to MP3 files for Spotify local
files. **This build has no YouTube song downloader**, so it doesn't include
yt-dlp or FFmpeg and the .exe stays around **12 MB** (versus ~100 MB for the
full version). It's also less likely to be flagged by antivirus and won't
break when YouTube changes.

## What it still does

Everything about *covering* your MP3s is here:

- Pick a cover image (JPG/PNG) with a live thumbnail preview, or **drag**
  images and MP3s onto the window.
- Automatic downscaling of oversized covers, and an optional **crop to a
  square** so art fills Spotify's tile without stretching.
- Add the same cover to **many MP3s at once**, gathered across several drops
  or picks (with a Clear button).
- **Paste a YouTube link to use that video's thumbnail as the cover** - this
  is kept because it only downloads a small image (no yt-dlp/FFmpeg needed).
- Dark/light mode (remembered), last-folder memory, open-output-folder, and
  an overwrite warning.

The only thing removed vs. the full version is **"Download a song from
YouTube → MP3."** If you want that, use the full build in the other folder.

## Build it

1. Install Python from https://www.python.org/downloads/ (check **"Add
   python.exe to PATH"**).
2. Double-click **build_exe.bat**. It installs mutagen, pillow, tkinterdnd2
   and PyInstaller, then produces **MP3CoverToolLite.exe**.

## Using it

Double-click `MP3CoverToolLite.exe`. New copies with the artwork embedded
appear in a **with-covers** folder next to your MP3s; originals are never
changed. Get them into Spotify via **Settings → Library → Local Files**.

Note: the Lite and full builds share the same saved settings (dark mode,
last folder, crop) since they use the same per-user config folder.
