# MP3 Cover Tool

Adds an album cover image to MP3 files so Spotify (and any other player)
shows the artwork when you play them as local files - and can also
download a song straight from YouTube as an MP3 with its thumbnail
embedded automatically.

A smaller **Lite** build without the YouTube song downloader lives in the
sibling `MP3 Cover Tool Lite` folder, if you don't need that feature and
want a smaller, lower-antivirus-risk .exe.

## One-time setup on the Windows PC

1. Install Python from https://www.python.org/downloads/
   - during install, check the box **"Add python.exe to PATH"**.
2. Put this whole folder on the PC (download it from GitHub, if applicable).
3. Double-click **build_exe.bat**. First build takes a few minutes (it
   downloads FFmpeg if it isn't already nearby) and creates
   **MP3CoverTool.exe**, which will be **~100+ MB** because it bundles
   FFmpeg and yt-dlp for the downloader.

After that, `MP3CoverTool.exe` is a standalone app - you can copy that one
file anywhere (USB stick, another PC) and it works without Python installed.

## Using the app

1. Double-click `MP3CoverTool.exe`.
   The first time, Windows may show a blue **"Windows protected your PC"**
   warning because the app isn't from a registered publisher. Click
   **More info → Run anyway**. This is normal for homemade apps.
2. Choose your cover image (JPG or PNG, any aspect ratio - a live thumbnail
   preview shows what you picked). Oversized images are automatically
   downscaled; tick **"Crop the cover to a square"** if your image isn't
   already square and you want it to fill Spotify's tile edge-to-edge
   instead of being letterboxed.
3. Choose one or more MP3 files (add more later - repeated picks or drops
   accumulate into one batch instead of replacing it; use **Clear** to
   start over). You can also drag image and MP3 files straight onto the
   window.
4. Click **Add cover**. If files from a previous run already exist in
   `with-covers`, you'll be asked before they're overwritten.

New copies with the artwork embedded appear in a **with-covers** folder
next to your MP3s. Your original files are never changed.

### Using a YouTube thumbnail as the cover

Paste a YouTube video link into the "…or paste a YouTube link" box and
click **Get thumbnail** - it downloads that video's thumbnail and uses it
as your cover image (tick the square-crop option too, since thumbnails are
wide and will otherwise letterbox).

### Downloading a song from YouTube

Paste a video or playlist link into the **"Download a song from YouTube"**
section, optionally pick where to save it, and click **Download**. The
audio is saved as an MP3 (192kbps) with that video's thumbnail embedded as
the cover, plus title/artist/album tags - so Spotify shows more than a bare
filename - all automatically, no manual cover step needed. Playlists
download every available track; entries that are private, deleted, or
otherwise unavailable are skipped rather than stopping the whole batch.

The artist tag is a best-effort guess, not a verified credit: YouTube only
exposes proper song/artist/album metadata for a minority of videos, so this
usually falls back to the uploading channel's name. For an artist's own
official channel that's correct; for a fan channel, compilation, or
unrelated uploader it won't be. Worth a glance in Spotify after downloading,
especially for anything that isn't obviously the artist's own channel.

This runs in the background so the window stays responsive, and only
requires an internet connection - FFmpeg and yt-dlp are already bundled
into the .exe.

**Only download content you have the rights to** - your own uploads,
Creative Commons, public domain, and similar. Downloading copyrighted music
without permission may violate YouTube's Terms of Service and copyright law
where you live. This tool doesn't check that for you; it's on you to use it
responsibly. Also worth knowing: YouTube changes how it serves video/audio
periodically, and yt-dlp needs updating to keep up - if downloads suddenly
stop working, that's usually why (rebuilding with a newer yt-dlp version
via `build_exe.bat` typically fixes it).

## Getting them into Spotify

1. Spotify → **Settings → Library → Local Files** (turn on "Show Local Files").
2. Add the **with-covers** folder (or your YouTube download folder) as a
   source, or move the files into your existing local-files folder.
3. If a cover doesn't show right away, toggle Local Files off/on or restart
   Spotify - it caches artwork stubbornly.

## Other things worth knowing

- **Dark/light mode** (top-right toggle) is remembered between launches, in
  a small settings file in your Windows user profile - shared with the
  Lite build if you use both.
- The file picker and popup dialogs are drawn by Windows itself and always
  keep your system theme, regardless of this app's dark/light setting -
  only the main window recolors.
- **Last-used folder** is remembered for the file pickers, and the
  YouTube-download destination folder is remembered separately.
