# MP3 Cover Tool

A small Windows app that embeds album cover art into MP3 files, so Spotify
(and any other player) shows artwork when you play them as local files.

This repo has two builds — pick whichever fits:

| | **MP3 Cover Tool** (full) | **MP3 Cover Tool Lite** |
|---|---|---|
| Add a cover image to MP3s | ✅ | ✅ |
| Paste a YouTube link → use its thumbnail as the cover | ✅ | ✅ |
| **Download a song from YouTube as MP3** (with thumbnail embedded) | ✅ | ❌ |
| Bundles yt-dlp + FFmpeg | ✅ | ❌ |
| Built .exe size | ~100+ MB | ~12 MB |
| Antivirus false-positive risk | Higher (bundles a downloader) | Lower |

Everything about *covering* your MP3s — drag & drop, batching multiple
files, auto-downscaling oversized covers, optional crop-to-square,
dark/light mode — is identical in both. The only functional difference is
the full version's "Download a song from YouTube → MP3" feature, which
Lite leaves out entirely (and with it, the yt-dlp/FFmpeg dependency that
makes the full build so much larger and slower to scan).

Both builds share the same per-user settings file, so dark mode, last-used
folder, and crop preference stay in sync if you use both.

See each folder's own README for the full feature rundown:

- [`MP3 Cover Tool/README.md`](MP3%20Cover%20Tool/README.md)
- [`MP3 Cover Tool Lite/README.md`](MP3%20Cover%20Tool%20Lite/README.md)

## Step-by-step: install and build

1. Install Python from https://www.python.org/downloads/
   — during install, check the box **"Add python.exe to PATH"**.
2. Download this repo: green **Code** button → **Download ZIP**, then
   unzip it (or `git clone` it if you have Git).
3. Open the folder for the version you want — `MP3 Cover Tool` (full) or
   `MP3 Cover Tool Lite` — and double-click **build_exe.bat**.
4. Wait for it to finish. First build takes a few minutes (it installs a
   few Python packages, and the full version also downloads FFmpeg if it
   isn't already nearby). This creates `MP3CoverTool.exe` (or
   `MP3CoverToolLite.exe`) in that same folder.

That `.exe` is now a standalone app — copy just that one file anywhere
(USB stick, another PC) and it works without Python installed there.

## Step-by-step: using the app

1. Double-click the `.exe`. The first time, Windows may show a blue
   **"Windows protected your PC"** warning because the app isn't from a
   registered publisher. Click **More info → Run anyway** — this is
   normal for homemade apps.
2. Choose a cover image (JPG or PNG, any aspect ratio — a live thumbnail
   preview shows what you picked). Tick **"Crop the cover to a square"**
   if you want it to fill Spotify's tile edge-to-edge instead of being
   letterboxed.
   - Alternatively, paste a YouTube video link into the "…or paste a
     YouTube link" box and click **Get thumbnail** to use that video's
     thumbnail as your cover (tick square-crop too, since thumbnails are
     wide).
3. Choose one or more MP3 files — repeated picks or drops accumulate into
   one batch instead of replacing it (use **Clear** to start over). You
   can also drag image and MP3 files straight onto the window.
4. Click **Add cover**. You'll be asked before overwriting any files left
   over from a previous run.

New copies with the artwork embedded appear in a **with-covers** folder
next to your original MP3s — your originals are never changed.

**Full version only** — to download a song from YouTube as an MP3 with
its thumbnail already embedded: paste a video or playlist link into the
**"Download a song from YouTube"** section, optionally pick a save
location, and click **Download**. Only download content you have the
rights to (your own uploads, Creative Commons, public domain, etc.) — see
that folder's README for the full disclaimer.

## Step-by-step: connecting Spotify to your local files

Spotify can play your own files (not just streamed ones) if you point it
at a folder — this is how the covered MP3s actually show up with artwork
in your Spotify library:

1. Open Spotify (desktop app — this doesn't work in the web player).
2. Click your profile name (top-right) → **Settings**.
3. Scroll to **Local Files** and turn on **"Show local files"**.
4. Click **Add a source**, then browse to and select your
   **with-covers** folder (or wherever your YouTube downloads landed).
5. Go to **Your Library → Local Files** in the sidebar to see and play
   them — the embedded cover art shows up there and while playing.
6. If a cover doesn't appear right away, toggle "Show local files" off
   and back on, or fully restart Spotify — it caches local artwork
   stubbornly and sometimes needs a nudge to refresh.

## Building

Both are plain Python + Tkinter apps, packaged into a standalone `.exe`
with PyInstaller via each folder's `build_exe.bat`. Requires Python
(with "Add python.exe to PATH" checked during install) on Windows.
