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

See each folder's own README for setup and build instructions:

- [`MP3 Cover Tool/README.md`](MP3%20Cover%20Tool/README.md)
- [`MP3 Cover Tool Lite/README.md`](MP3%20Cover%20Tool%20Lite/README.md)

## Building

Both are plain Python + Tkinter apps, packaged into a standalone `.exe`
with PyInstaller via each folder's `build_exe.bat`. Requires Python
(with "Add python.exe to PATH" checked during install) on Windows.
