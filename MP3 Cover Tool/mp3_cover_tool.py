"""MP3 Cover Tool

Small window app: pick a cover image, pick one or more MP3 files,
click "Add cover". Copies of the MP3s with the artwork embedded are
written to a "with-covers" folder next to the originals — the original
files are never modified. The embedded tag is the standard ID3v2.3
front-cover picture, which Spotify's local-files feature reads.

You can also drag image / MP3 files straight onto the window (when the
optional tkinterdnd2 package is available), and paste a YouTube link to
use that video's thumbnail as the cover, or download the song itself as
an MP3 (single video or playlist) with its thumbnail embedded automatically.

Oversized covers are automatically downscaled and re-encoded as JPEG
before embedding, so a huge PNG doesn't bloat every MP3. Small images
are left exactly as-is. An optional "crop to square" makes non-square
art fill Spotify's square tile without stretching.

The window has a light/dark mode toggle; the choice is remembered
between launches. Note that the native file-picker and popup dialogs
(from tkinter.filedialog / tkinter.messagebox) are drawn by the OS and
can't be recolored from here — only the main window themes.

A note on the YouTube downloader: only download content you have the
rights to (your own uploads, Creative Commons, public domain, etc.) —
downloading copyrighted music without permission may violate YouTube's
Terms of Service and copyright law in your country. This tool doesn't
enforce that; it's on you.
"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox
from urllib.request import Request, urlopen

from mutagen.id3 import ID3, APIC, TIT2, TPE1, TALB, ID3NoHeaderError
from mutagen.mp3 import MP3

# Pillow is optional. If it's missing we fall back to embedding the raw
# image bytes (the old behavior), so the app still works without it.
try:
    from PIL import Image, ImageTk
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

# tkinterdnd2 is optional too. If present we get drag-and-drop; if not,
# the file-picker buttons still work exactly as before.
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAVE_DND = True
except Exception:
    HAVE_DND = False

# yt-dlp is optional. Without it the cover-embedding features all still
# work; only the "Download a song from YouTube" section is disabled.
try:
    import yt_dlp
    HAVE_YTDLP = True
except Exception:
    HAVE_YTDLP = False

OUTPUT_FOLDER_NAME = "with-covers"

# Covers larger than this on their longest side are downscaled. 1000 px is
# plenty for Spotify and every player tested; going higher just bloats files.
MAX_COVER_DIM = 1000
# Images whose raw file is under this AND already within MAX_COVER_DIM are
# embedded untouched — no point re-encoding a small, already-fine JPG.
RAW_SIZE_LIMIT = 300 * 1024  # 300 KB
JPEG_QUALITY = 85

IMAGE_EXTS = (".jpg", ".jpeg", ".png")
THUMB_SIZE = 96  # preview box, px

# UI colors. The accent is used for the primary button in both themes so the
# app has one consistent "brand" color.
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
ACCENT_FG = "#ffffff"
UI_FONT = ("Segoe UI", 10)
UI_FONT_BOLD = ("Segoe UI", 10, "bold")
UI_FONT_TITLE = ("Segoe UI Semibold", 14)
UI_FONT_SMALL = ("Segoe UI", 8)

THEMES = {
    "light": {
        "bg": "#f4f5f7",
        "card": "#ffffff",
        "fg": "#1b1b1f",
        "fg_dim": "#6b7280",
        "btn_bg": "#e6e8eb",
        "btn_fg": "#1b1b1f",
        "btn_active_bg": "#d6d9dd",
        "thumb_bg": "#e9ebee",
    },
    "dark": {
        "bg": "#181a1f",
        "card": "#22252b",
        "fg": "#e8e8e8",
        "fg_dim": "#9aa0a6",
        "btn_bg": "#31353c",
        "btn_fg": "#e8e8e8",
        "btn_active_bg": "#3d424a",
        "thumb_bg": "#2a2e34",
    },
}


# ---------------------------------------------------------------------------
# settings (remembered between launches)
# ---------------------------------------------------------------------------
def _config_dir():
    """Per-user folder for the settings file.

    Uses %APPDATA% on Windows, XDG_CONFIG_HOME / ~/.config elsewhere. This
    lives in the user profile rather than next to the .exe on purpose: a
    onefile .exe runs from a temp folder and may sit on a read-only USB
    stick, so we can't reliably write beside it.

    This is the SAME config folder used by the Lite build, so dark/light
    mode, last folder, and crop preference stay in sync between the two.
    """
    base = os.environ.get("APPDATA")
    if not base:
        base = (os.environ.get("XDG_CONFIG_HOME")
                or os.path.join(os.path.expanduser("~"), ".config"))
    return os.path.join(base, "MP3CoverTool")


def _settings_file():
    return os.path.join(_config_dir(), "settings.json")


def load_settings():
    """Return the saved settings dict, or {} if none / unreadable."""
    try:
        with open(_settings_file(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def save_settings(new_values):
    """Merge new_values into the settings file. Never raises — a failure to
    save a preference should not crash or interrupt the app."""
    try:
        data = load_settings()
        data.update(new_values)
        os.makedirs(_config_dir(), exist_ok=True)
        with open(_settings_file(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def resource_path(name):
    """Path to a bundled resource, working both as a script and as a
    PyInstaller onefile .exe (which unpacks data into sys._MEIPASS)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def _ffmpeg_dir():
    """Directory containing a bundled ffmpeg.exe/ffprobe.exe, if this build
    included them (see build_exe.bat / MP3CoverTool.spec), else None to let
    yt-dlp fall back to a system FFmpeg on PATH."""
    candidate = resource_path("ffmpeg.exe")
    if os.path.exists(candidate):
        return os.path.dirname(candidate)
    return None


def open_folder(path):
    """Open a folder in the OS file browser. Best-effort, cross-platform."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


def merge_paths(existing, new):
    """Append `new` paths to `existing`, skipping duplicates (case-insensitive,
    resolved to absolute) while preserving order. Lets the user build up a
    batch across several drops / picks from different folders."""
    seen = {os.path.normcase(os.path.abspath(p)) for p in existing}
    out = list(existing)
    for p in new:
        key = os.path.normcase(os.path.abspath(p))
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def youtube_id(url):
    """Return the 11-char video id from a YouTube URL (or a bare id), else None.
    Handles watch?v=, youtu.be/, /shorts/, /embed/, /live/ and /vi/ forms."""
    if not url:
        return None
    url = url.strip()
    m = re.search(
        r"(?:v=|/vi?/|youtu\.be/|/embed/|/shorts/|/live/)([0-9A-Za-z_-]{11})",
        url)
    if m:
        return m.group(1)
    if re.fullmatch(r"[0-9A-Za-z_-]{11}", url):
        return url
    return None


def looks_like_youtube_link(url):
    """True for anything worth handing to yt-dlp: a single video (matched by
    youtube_id) or a playlist link (which youtube_id won't match, since a
    bare playlist URL has no 11-char video id)."""
    if not url:
        return False
    if youtube_id(url) is not None:
        return True
    return "list=" in url and ("youtube.com" in url or "youtu.be" in url)


def _looks_like_real_thumb(data):
    """Reject empty bodies and YouTube's 120x90 grey 'no thumbnail' placeholder."""
    if len(data) < 2048:
        return False
    if HAVE_PIL:
        try:
            with Image.open(io.BytesIO(data)) as im:
                return min(im.size) >= 200
        except Exception:
            return False
    return True


def download_youtube_thumbnail(url, dest_dir):
    """Download the best available thumbnail for a YouTube link into dest_dir
    and return its local path. Tries maxres → sd → hq. Raises on failure."""
    vid = youtube_id(url)
    if not vid:
        raise ValueError("That doesn't look like a YouTube link.")
    last_err = None
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        thumb_url = f"https://img.youtube.com/vi/{vid}/{name}.jpg"
        try:
            req = Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=15) as resp:
                data = resp.read()
        except Exception as e:  # 404 for missing maxres, network errors, etc.
            last_err = e
            continue
        if not _looks_like_real_thumb(data):
            continue
        out = os.path.join(dest_dir, f"yt_{vid}.jpg")
        with open(out, "wb") as f:
            f.write(data)
        return out
    raise RuntimeError(
        "No thumbnail could be downloaded for that video"
        + (f" ({last_err})" if last_err else "")
        + ". Check the link and your internet connection.")


def image_mime(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    return None


def prepare_cover(image_path, crop_square=False):
    """Return (image_bytes, mime) ready to embed.

    Optionally center-crops to a square. Oversized or heavy images are
    downscaled to MAX_COVER_DIM and re-encoded as JPEG. Small images that
    are already within limits (and not being cropped) are returned as-is,
    preserving their original bytes and mime. Falls back to raw bytes if
    Pillow isn't installed.
    """
    with open(image_path, "rb") as f:
        raw = f.read()
    mime = image_mime(image_path)

    if not HAVE_PIL:
        return raw, mime  # No Pillow: behave like the original tool.

    try:
        with Image.open(io.BytesIO(raw)) as im:
            width, height = im.size
            square = width == height
            oversized = max(width, height) > MAX_COVER_DIM
            heavy = len(raw) > RAW_SIZE_LIMIT
            need_crop = crop_square and not square

            # Nothing to do — return the original untouched.
            if not oversized and not heavy and not need_crop:
                return raw, mime

            im = im.convert("RGB")  # JPEG has no alpha; flatten any transparency.

            if need_crop:
                side = min(im.size)
                left = (im.width - side) // 2
                top = (im.height - side) // 2
                im = im.crop((left, top, left + side, top + side))

            if max(im.size) > MAX_COVER_DIM:
                im.thumbnail((MAX_COVER_DIM, MAX_COVER_DIM), Image.LANCZOS)

            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            new_bytes = buf.getvalue()

        # If we didn't crop and re-encoding didn't actually help, keep original.
        if not need_crop and not oversized and len(new_bytes) >= len(raw):
            return raw, mime
        return new_bytes, "image/jpeg"
    except Exception:
        return raw, mime  # Any Pillow failure: fall back to raw bytes.


def _apply_cover(mp3_path, image_bytes, mime):
    """Embed image as the single front cover on an existing MP3 (in place)."""
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()

    # Remove any existing embedded pictures so there is exactly one cover.
    tags.delall("APIC")
    tags.add(
        APIC(
            encoding=3,          # UTF-8
            mime=mime,
            type=3,              # 3 = front cover
            desc="Cover (front)",
            data=image_bytes,
        )
    )
    # v2.3 is the most widely supported version (Spotify, Windows, car stereos).
    tags.save(mp3_path, v2_version=3)


def embed_cover(mp3_path, image_bytes, mime, out_dir):
    """Copy mp3_path into out_dir and embed the image as front cover."""
    out_path = os.path.join(out_dir, os.path.basename(mp3_path))
    shutil.copy2(mp3_path, out_path)
    _apply_cover(out_path, image_bytes, mime)
    return out_path


# ---------------------------------------------------------------------------
# YouTube -> MP3 downloader
# ---------------------------------------------------------------------------
def _best_title(entry):
    """Prefer yt-dlp's structured 'track' field (the actual song title, only
    populated when YouTube exposes music metadata) over the raw video title."""
    return (entry.get("track") or entry.get("title") or "").strip() or None


def _best_artist(entry):
    """Best-effort artist name for a downloaded YouTube track — this is a
    guess, not a verified credit.

    YouTube's structured music metadata ('artist'/'creator') is only present
    for a minority of videos, even ones that are clearly music. The most
    reliably available fallback is the channel/uploader name: for a real
    artist's own channel that IS the artist, but it's just as often a fan
    channel, a label/compilation channel, or an unrelated uploader — there's
    no way to tell the difference from the metadata alone. Worth a glance in
    Spotify after downloading, especially for anything from a channel that
    isn't obviously the artist's own.
    """
    return (entry.get("artist") or entry.get("creator")
            or entry.get("channel") or entry.get("uploader") or "").strip() or None


def _apply_track_tags(mp3_path, entry, image_bytes=None, mime=None):
    """Write best-effort title/artist/album tags (and optionally a cover) onto
    a freshly downloaded MP3, in a single ID3 load/save. Any field yt-dlp
    couldn't determine is simply left unset rather than guessed further."""
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()

    title = _best_title(entry)
    if title:
        tags.delall("TIT2")
        tags.add(TIT2(encoding=3, text=title))

    artist = _best_artist(entry)
    if artist:
        tags.delall("TPE1")
        tags.add(TPE1(encoding=3, text=artist))

    album = (entry.get("album") or "").strip() or None
    if album:
        tags.delall("TALB")
        tags.add(TALB(encoding=3, text=album))

    if image_bytes is not None:
        tags.delall("APIC")
        tags.add(
            APIC(encoding=3, mime=mime, type=3, desc="Cover (front)",
                data=image_bytes)
        )

    tags.save(mp3_path, v2_version=3)



def download_youtube_audio(url, out_dir, ffmpeg_dir=None, crop_square=False,
                            progress=None):
    """Download a YouTube video or playlist as MP3(s) into out_dir, embedding
    each track's own video thumbnail as cover art, plus best-effort
    title/artist/album ID3 tags (see _best_artist for the artist-guessing
    caveat) so Spotify shows more than just a bare filename.

    Returns the list of MP3 paths written. A playlist with some unavailable
    entries still returns the ones that succeeded (yt-dlp's `ignoreerrors`).
    Raises RuntimeError if nothing could be downloaded at all, or if yt-dlp
    isn't available in this build.

    `progress`, if given, is called with short human-readable status strings
    — safe to call from a background thread as long as the caller marshals
    UI updates back to the main thread itself (the GUI does this via
    `root.after`).
    """
    if not HAVE_YTDLP:
        raise RuntimeError(
            "This build doesn't include the YouTube downloader (yt-dlp). "
            "Use the full MP3CoverTool build, not the Lite one.")

    os.makedirs(out_dir, exist_ok=True)

    def _hook(d):
        if progress is None:
            return
        try:
            if d.get("status") == "downloading":
                pct = (d.get("_percent_str") or "").strip()
                name = os.path.basename(d.get("filename", "") or "")
                progress(f"Downloading {name}: {pct}".strip())
            elif d.get("status") == "finished":
                progress("Converting to MP3…")
        except Exception:
            pass

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "ignoreerrors": True,
        "noprogress": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [_hook],
    }
    if ffmpeg_dir:
        ydl_opts["ffmpeg_location"] = ffmpeg_dir

    if progress:
        progress("Looking up the link…")

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info is None:
            raise RuntimeError("Couldn't read that link. Check it and try again.")

        entries = info.get("entries") if "entries" in info else [info]
        entries = list(entries) if entries else []

        mp3_paths = []
        for entry in entries:
            if not entry:
                continue  # skipped by ignoreerrors (unavailable/private/etc.)
            try:
                base = os.path.splitext(ydl.prepare_filename(entry))[0]
            except Exception:
                continue
            mp3_path = base + ".mp3"
            if not os.path.exists(mp3_path):
                continue

            image_bytes, mime = None, None
            thumb_url = entry.get("thumbnail")
            if thumb_url:
                if progress:
                    progress(f"Embedding cover for {os.path.basename(mp3_path)}…")
                tmp_path = mp3_path + ".cover.jpg"
                try:
                    req = Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urlopen(req, timeout=15) as resp:
                        raw = resp.read()
                    with open(tmp_path, "wb") as f:
                        f.write(raw)
                    image_bytes, mime = prepare_cover(tmp_path, crop_square=crop_square)
                except Exception:
                    if progress:
                        progress(f"Warning: couldn't embed a cover for "
                                 f"{os.path.basename(mp3_path)} (audio is fine).")
                finally:
                    if os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except Exception:
                            pass

            try:
                _apply_track_tags(mp3_path, entry, image_bytes=image_bytes, mime=mime)
            except Exception:
                if progress:
                    progress(f"Warning: couldn't write title/artist tags for "
                             f"{os.path.basename(mp3_path)} (audio is fine).")

            mp3_paths.append(mp3_path)

    if not mp3_paths:
        raise RuntimeError(
            "Nothing was downloaded. Check the link, your internet connection, "
            "and that the video/playlist is public.")
    return mp3_paths


class App:
    def __init__(self, root):
        self.root = root
        self.image_path = None
        self.mp3_paths = []
        settings = load_settings()
        self.dark_mode = bool(settings.get("dark_mode", False))
        self.last_dir = settings.get("last_dir") or None
        self.dl_dir = settings.get("dl_dir") or None

        self._themed = []        # (widget, role) for bg/fg/card
        self._state_labels = []  # labels whose fg depends on filled state
        self._secondary_buttons = []  # themed flat buttons w/ hover
        self._thumb_photo = None  # keep a ref so the image isn't GC'd

        root.title("MP3 Cover Tool")
        root.geometry("480x900")
        root.resizable(False, False)
        try:
            root.iconbitmap(resource_path("app_icon.ico"))
        except Exception:
            pass  # non-Windows or missing icon — not fatal

        self.crop_var = tk.BooleanVar(value=bool(settings.get("crop_square", False)))

        # ---- header ----
        header = tk.Frame(root)
        header.pack(fill="x", padx=20, pady=(16, 4))
        self._themed.append((header, "bg"))
        title = tk.Label(header, text="MP3 Cover Tool", font=UI_FONT_TITLE,
                         anchor="w")
        title.pack(side="left")
        self._themed.append((title, "fg"))
        self.theme_button = tk.Button(header, text="\U0001F319 Dark",
                                      font=UI_FONT, relief="flat", bd=0,
                                      cursor="hand2", padx=10, pady=4,
                                      command=self.toggle_theme)
        self.theme_button.pack(side="right")
        self._secondary_buttons.append(self.theme_button)

        subtitle = tk.Label(
            root, anchor="w", font=UI_FONT,
            text="Embed album art into MP3s for Spotify local files.")
        subtitle.pack(fill="x", padx=20, pady=(0, 10))
        self._state_labels.append(subtitle)
        subtitle.is_filled = False

        # ---- step 1: image ----
        step1 = tk.Label(root, text="1.  Cover image (JPG or PNG)",
                         font=UI_FONT_BOLD, anchor="w")
        step1.pack(fill="x", padx=20, pady=(4, 4))
        self._themed.append((step1, "fg"))

        row1 = tk.Frame(root)
        row1.pack(fill="x", padx=20)
        self._themed.append((row1, "bg"))
        # Thumbnail preview box.
        self.thumb = tk.Label(row1, width=THUMB_SIZE, height=THUMB_SIZE,
                              text="no\nimage", font=UI_FONT_SMALL)
        self.thumb.configure(width=12, height=6)  # text units until an image loads
        self.thumb.pack(side="left")
        self._themed.append((self.thumb, "thumb"))

        right1 = tk.Frame(row1)
        right1.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self._themed.append((right1, "bg"))
        img_btn = tk.Button(right1, text="Choose image…", font=UI_FONT,
                            relief="flat", bd=0, cursor="hand2", padx=12, pady=6,
                            command=self.pick_image)
        img_btn.pack(anchor="w")
        self._secondary_buttons.append(img_btn)
        self.image_label = tk.Label(right1, text="no image chosen", anchor="w",
                                    font=UI_FONT, wraplength=260, justify="left")
        self.image_label.pack(anchor="w", pady=(8, 0))
        self.image_label.is_filled = False
        self._state_labels.append(self.image_label)

        crop_chk = tk.Checkbutton(
            root, text="Crop the cover to a square (fills Spotify's tile)",
            variable=self.crop_var, font=UI_FONT, anchor="w",
            command=self._on_crop_toggle)
        crop_chk.pack(fill="x", padx=20, pady=(8, 2))
        self.crop_chk = crop_chk
        self._themed.append((crop_chk, "check"))

        # ---- or: YouTube thumbnail ----
        yt_lbl = tk.Label(root, text="…or paste a YouTube link to use its "
                          "thumbnail:", font=UI_FONT_SMALL, anchor="w")
        yt_lbl.pack(fill="x", padx=20, pady=(8, 2))
        yt_lbl.is_filled = False
        self._state_labels.append(yt_lbl)

        yt_row = tk.Frame(root)
        yt_row.pack(fill="x", padx=20)
        self._themed.append((yt_row, "bg"))
        self.yt_entry = tk.Entry(yt_row, font=UI_FONT)
        self.yt_entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.yt_entry.bind("<Return>", lambda e: self.fetch_youtube())
        self._themed.append((self.yt_entry, "entry"))
        self.yt_btn = tk.Button(yt_row, text="Get thumbnail", font=UI_FONT,
                                relief="flat", bd=0, cursor="hand2",
                                padx=12, pady=6, command=self.fetch_youtube)
        self.yt_btn.pack(side="left", padx=(8, 0))
        self._secondary_buttons.append(self.yt_btn)

        # ---- step 2: mp3s ----
        step2 = tk.Label(root, text="2.  MP3 file(s)", font=UI_FONT_BOLD,
                         anchor="w")
        step2.pack(fill="x", padx=20, pady=(10, 4))
        self._themed.append((step2, "fg"))

        row2 = tk.Frame(root)
        row2.pack(fill="x", padx=20)
        self._themed.append((row2, "bg"))
        mp3_btn = tk.Button(row2, text="Choose MP3s…", font=UI_FONT,
                            relief="flat", bd=0, cursor="hand2", padx=12, pady=6,
                            command=self.pick_mp3s)
        mp3_btn.pack(side="left")
        self._secondary_buttons.append(mp3_btn)
        self.clear_btn = tk.Button(row2, text="Clear", font=UI_FONT,
                                   relief="flat", bd=0, cursor="hand2",
                                   padx=10, pady=6, command=self.clear_mp3s)
        self.clear_btn.pack(side="right")
        self._secondary_buttons.append(self.clear_btn)
        self.mp3_label = tk.Label(row2, text="no files chosen", anchor="w",
                                  font=UI_FONT)
        self.mp3_label.pack(side="left", padx=12)
        self.mp3_label.is_filled = False
        self._state_labels.append(self.mp3_label)

        # ---- step 3: go ----
        step3 = tk.Label(root, text="3.  Add the cover", font=UI_FONT_BOLD,
                         anchor="w")
        step3.pack(fill="x", padx=20, pady=(12, 6))
        self._themed.append((step3, "fg"))

        self.go_button = tk.Button(root, text="Add cover", font=UI_FONT_BOLD,
                                   relief="flat", bd=0, cursor="hand2",
                                   fg=ACCENT_FG, bg=ACCENT,
                                   activebackground=ACCENT_HOVER,
                                   activeforeground=ACCENT_FG,
                                   padx=20, pady=10, command=self.run)
        self.go_button.pack(padx=20, fill="x")
        self.go_button.bind("<Enter>",
                            lambda e: self.go_button.configure(bg=ACCENT_HOVER))
        self.go_button.bind("<Leave>",
                            lambda e: self.go_button.configure(bg=ACCENT))

        default_status = ("New copies are saved to a \"with-covers\" folder "
                          "next to your MP3s.\nOriginals are never changed.")
        if HAVE_DND:
            default_status += "\nTip: you can also drag files onto this window."
        self.status = tk.Label(root, text=default_status, justify="left",
                               font=UI_FONT, anchor="w")
        self.status.pack(fill="x", padx=20, pady=(12, 4))
        self.status.is_filled = False
        self._state_labels.append(self.status)

        note = tk.Label(root, justify="left", font=UI_FONT_SMALL, anchor="w",
                        text=("Note: the file picker and popup windows keep your "
                              "Windows theme\nregardless of this setting — only "
                              "this window changes."))
        note.pack(fill="x", padx=20, pady=(0, 10))
        note.is_filled = False
        self._state_labels.append(note)

        # ---- divider ----
        divider = tk.Frame(root, height=1)
        divider.pack(fill="x", padx=20, pady=(4, 4))
        self._themed.append((divider, "divider"))

        # ---- YouTube -> MP3 downloader ----
        dl_title = tk.Label(root, text="Download a song from YouTube",
                            font=UI_FONT_BOLD, anchor="w")
        dl_title.pack(fill="x", padx=20, pady=(8, 2))
        self._themed.append((dl_title, "fg"))

        dl_sub_text = ("Paste a video or playlist link. The song is saved as "
                       "an MP3 with its thumbnail\nembedded as the cover, "
                       "automatically.")
        if not HAVE_YTDLP:
            dl_sub_text = ("This build doesn't include the YouTube downloader "
                           "(yt-dlp missing).\nUse the full build, not Lite, "
                           "for this feature.")
        dl_sub = tk.Label(root, text=dl_sub_text, font=UI_FONT_SMALL,
                          anchor="w", justify="left")
        dl_sub.pack(fill="x", padx=20, pady=(0, 6))
        dl_sub.is_filled = False
        self._state_labels.append(dl_sub)

        dl_url_row = tk.Frame(root)
        dl_url_row.pack(fill="x", padx=20)
        self._themed.append((dl_url_row, "bg"))
        self.dl_url_entry = tk.Entry(dl_url_row, font=UI_FONT)
        self.dl_url_entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.dl_url_entry.bind("<Return>", lambda e: self.start_download())
        self._themed.append((self.dl_url_entry, "entry"))

        dl_dir_row = tk.Frame(root)
        dl_dir_row.pack(fill="x", padx=20, pady=(6, 0))
        self._themed.append((dl_dir_row, "bg"))
        self.dl_dir_btn = tk.Button(dl_dir_row, text="Save to…", font=UI_FONT,
                                    relief="flat", bd=0, cursor="hand2",
                                    padx=10, pady=5, command=self._pick_dl_dir)
        self.dl_dir_btn.pack(side="left")
        self._secondary_buttons.append(self.dl_dir_btn)
        self.dl_dir_label = tk.Label(
            dl_dir_row, anchor="w", font=UI_FONT_SMALL,
            text=self.dl_dir or "Downloads folder (default)")
        self.dl_dir_label.pack(side="left", padx=10)
        self.dl_dir_label.is_filled = bool(self.dl_dir)
        self._state_labels.append(self.dl_dir_label)

        self.dl_button = tk.Button(root, text="Download", font=UI_FONT_BOLD,
                                   relief="flat", bd=0, cursor="hand2",
                                   fg=ACCENT_FG, bg=ACCENT,
                                   activebackground=ACCENT_HOVER,
                                   activeforeground=ACCENT_FG,
                                   padx=20, pady=10, command=self.start_download,
                                   state=("normal" if HAVE_YTDLP else "disabled"))
        self.dl_button.pack(padx=20, pady=(10, 0), fill="x")
        self.dl_button.bind("<Enter>",
                            lambda e: self.dl_button.configure(bg=ACCENT_HOVER)
                            if self.dl_button["state"] != "disabled" else None)
        self.dl_button.bind("<Leave>",
                            lambda e: self.dl_button.configure(bg=ACCENT)
                            if self.dl_button["state"] != "disabled" else None)

        self.dl_status = tk.Label(root, text="", justify="left", font=UI_FONT,
                                  anchor="w", wraplength=440)
        self.dl_status.pack(fill="x", padx=20, pady=(8, 4))
        self.dl_status.is_filled = False
        self._state_labels.append(self.dl_status)

        copyright_note = tk.Label(
            root, justify="left", font=UI_FONT_SMALL, anchor="w",
            text=("Only download content you have the rights to (your own "
                  "uploads,\nCreative Commons, public domain, etc.)."))
        copyright_note.pack(fill="x", padx=20, pady=(0, 12))
        copyright_note.is_filled = False
        self._state_labels.append(copyright_note)

        self._themed.append((root, "bg"))
        self.apply_theme()

        if self.image_path:
            self._update_thumb(self.image_path)

        if HAVE_DND:
            self._enable_dnd()

    # ---- drag and drop -------------------------------------------------
    def _enable_dnd(self):
        try:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass

    def _on_drop(self, event):
        try:
            paths = self.root.tk.splitlist(event.data)
        except Exception:
            paths = event.data.split()

        images, mp3s = [], []
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext in IMAGE_EXTS:
                images.append(p)
            elif ext == ".mp3":
                mp3s.append(p)

        if images:
            self._set_image(images[-1])
        if mp3s:
            self._add_mp3s(mp3s)
        if not images and not mp3s:
            messagebox.showinfo(
                "MP3 Cover Tool",
                "Drop a JPG/PNG image and/or one or more .mp3 files.")

    # ---- theming -------------------------------------------------------
    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        save_settings({"dark_mode": self.dark_mode})

    def apply_theme(self):
        c = THEMES["dark"] if self.dark_mode else THEMES["light"]

        for widget, role in self._themed:
            if role == "bg":
                widget.configure(bg=c["bg"])
            elif role == "fg":
                widget.configure(bg=c["bg"], fg=c["fg"])
            elif role == "thumb":
                # Only recolor the background when it's the placeholder; a
                # loaded photo keeps its own pixels.
                widget.configure(bg=c["thumb_bg"], fg=c["fg_dim"])
            elif role == "check":
                widget.configure(bg=c["bg"], fg=c["fg"],
                                 activebackground=c["bg"], activeforeground=c["fg"],
                                 selectcolor=c["card"])
            elif role == "entry":
                widget.configure(bg=c["card"], fg=c["fg"],
                                 insertbackground=c["fg"], relief="flat",
                                 highlightthickness=1, highlightcolor=ACCENT,
                                 highlightbackground=c["btn_bg"],
                                 disabledbackground=c["card"])
            elif role == "divider":
                widget.configure(bg=c["btn_bg"])

        for label in self._state_labels:
            fg = c["fg"] if getattr(label, "is_filled", False) else c["fg_dim"]
            label.configure(bg=c["bg"], fg=fg)

        for btn in self._secondary_buttons:
            btn.configure(bg=c["btn_bg"], fg=c["btn_fg"],
                          activebackground=c["btn_active_bg"],
                          activeforeground=c["btn_fg"])
            btn.bind("<Enter>",
                     lambda e, b=btn, col=c["btn_active_bg"]: b.configure(bg=col))
            btn.bind("<Leave>",
                     lambda e, b=btn, col=c["btn_bg"]: b.configure(bg=col))

        self.theme_button.configure(
            text="☀ Light" if self.dark_mode else "\U0001F319 Dark")

    def _set_label(self, label, text, filled):
        label.config(text=text)
        label.is_filled = filled
        c = THEMES["dark"] if self.dark_mode else THEMES["light"]
        label.configure(fg=c["fg"] if filled else c["fg_dim"])

    # ---- thumbnail -----------------------------------------------------
    def _update_thumb(self, image_path):
        if not HAVE_PIL:
            return
        try:
            with Image.open(image_path) as im:
                im = im.convert("RGB")
                im.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
                self._thumb_photo = ImageTk.PhotoImage(im)
            # Switch the label from text placeholder to the image.
            self.thumb.configure(image=self._thumb_photo, text="",
                                 width=THUMB_SIZE, height=THUMB_SIZE)
        except Exception:
            pass

    # ---- selection helpers ---------------------------------------------
    def _set_image(self, path, remember=True):
        self.image_path = path
        self._set_label(self.image_label, os.path.basename(path), True)
        self._update_thumb(path)
        if remember:  # don't remember temp folders (e.g. downloaded thumbnails)
            self._remember_dir(path)

    def fetch_youtube(self):
        url = self.yt_entry.get().strip()
        if not url:
            return
        if youtube_id(url) is None:
            messagebox.showwarning(
                "MP3 Cover Tool",
                "That doesn't look like a YouTube link. Paste a full video URL "
                "(youtube.com/watch?v=… or youtu.be/…).")
            return
        self.yt_btn.configure(state="disabled", text="Fetching…")
        self._set_label(self.status, "Downloading thumbnail…", True)
        self.root.update_idletasks()  # show the message before the blocking call
        path = None
        try:
            path = download_youtube_thumbnail(url, tempfile.gettempdir())
        except Exception as e:
            messagebox.showerror("MP3 Cover Tool",
                                 f"Couldn't get that thumbnail.\n\n{e}")
        finally:
            self.yt_btn.configure(state="normal", text="Get thumbnail")
        if path:
            self._set_image(path, remember=False)
            self._set_label(self.status,
                            "YouTube thumbnail loaded as the cover.\n"
                            "Tip: tick \"Crop to a square\" so it isn't "
                            "letterboxed.", True)

    def _add_mp3s(self, paths):
        """Add MP3s to the current batch (append + de-dupe), so the same cover
        can be applied to files gathered from several folders / drops."""
        before = len(self.mp3_paths)
        self.mp3_paths = merge_paths(self.mp3_paths, paths)
        added = len(self.mp3_paths) - before
        self._refresh_mp3_label(just_added=added)
        if self.mp3_paths:
            self._remember_dir(self.mp3_paths[-1])

    def _refresh_mp3_label(self, just_added=None):
        n = len(self.mp3_paths)
        if n == 0:
            self._set_label(self.mp3_label, "no files chosen", False)
            return
        if n == 1:
            text = os.path.basename(self.mp3_paths[0])
        else:
            text = f"{n} files chosen"
        if just_added is not None and just_added < n and just_added > 0:
            text += f"  (+{just_added})"
        self._set_label(self.mp3_label, text, True)

    def clear_mp3s(self):
        self.mp3_paths = []
        self._refresh_mp3_label()

    def _remember_dir(self, path):
        d = os.path.dirname(path)
        if d:
            self.last_dir = d
            save_settings({"last_dir": d})

    def _on_crop_toggle(self):
        save_settings({"crop_square": bool(self.crop_var.get())})

    # ---- file pickers --------------------------------------------------
    def pick_image(self):
        path = filedialog.askopenfilename(
            title="Choose cover image", initialdir=self.last_dir or None,
            filetypes=[("Images", "*.jpg *.jpeg *.png")])
        if path:
            self._set_image(path)

    def pick_mp3s(self):
        paths = filedialog.askopenfilenames(
            title="Choose MP3 files", initialdir=self.last_dir or None,
            filetypes=[("MP3 files", "*.mp3")])
        if paths:
            self._add_mp3s(list(paths))

    def _pick_dl_dir(self):
        path = filedialog.askdirectory(
            title="Choose where downloaded songs are saved",
            initialdir=self.dl_dir or self.last_dir or None)
        if path:
            self.dl_dir = path
            self.dl_dir_label.config(text=path)
            self._set_label(self.dl_dir_label, path, True)
            save_settings({"dl_dir": path})

    # ---- run (cover embedding) ------------------------------------------
    def run(self):
        if not self.image_path:
            messagebox.showwarning("MP3 Cover Tool", "Choose a cover image first.")
            return
        if not self.mp3_paths:
            messagebox.showwarning("MP3 Cover Tool", "Choose at least one MP3 file.")
            return
        if image_mime(self.image_path) is None:
            messagebox.showwarning("MP3 Cover Tool",
                                   "The image must be a JPG or PNG file.")
            return

        # Warn before overwriting previous output.
        existing = []
        for mp3_path in self.mp3_paths:
            out = os.path.join(os.path.dirname(mp3_path), OUTPUT_FOLDER_NAME,
                               os.path.basename(mp3_path))
            if os.path.exists(out):
                existing.append(os.path.basename(mp3_path))
        if existing:
            preview = ", ".join(existing[:3]) + ("…" if len(existing) > 3 else "")
            if not messagebox.askyesno(
                    "MP3 Cover Tool",
                    f"{len(existing)} file(s) already exist in a \"with-covers\" "
                    f"folder and will be overwritten:\n\n{preview}\n\nContinue?"):
                return

        try:
            image_bytes, mime = prepare_cover(self.image_path,
                                              crop_square=self.crop_var.get())
        except Exception:
            messagebox.showerror("MP3 Cover Tool",
                                 "Could not read that image. Try a different "
                                 "JPG or PNG.")
            return

        done, errors = [], []
        for mp3_path in self.mp3_paths:
            try:
                out_dir = os.path.join(os.path.dirname(mp3_path),
                                       OUTPUT_FOLDER_NAME)
                os.makedirs(out_dir, exist_ok=True)
                MP3(mp3_path)  # sanity check it's a real MP3
                embed_cover(mp3_path, image_bytes, mime, out_dir)
                done.append(mp3_path)
            except PermissionError:
                errors.append(f"{os.path.basename(mp3_path)}: file is open in "
                              f"another program (close it and try again).")
            except Exception:
                errors.append(f"{os.path.basename(mp3_path)}:\n"
                              f"{traceback.format_exc(limit=1)}")

        if errors:
            messagebox.showerror(
                "MP3 Cover Tool",
                f"Finished with problems.\n\nWorked: {len(done)}\n"
                f"Failed: {len(errors)}\n\n" + "\n".join(errors[:3]))
        else:
            out_dir = os.path.join(os.path.dirname(done[0]), OUTPUT_FOLDER_NAME)
            if messagebox.askyesno(
                    "MP3 Cover Tool",
                    f"Done! {len(done)} file(s) saved with the cover embedded.\n\n"
                    f"Find them in:\n{out_dir}\n\n"
                    "Open that folder now?"):
                open_folder(out_dir)

    # ---- YouTube -> MP3 downloader (UI side) ----------------------------
    def start_download(self):
        url = self.dl_url_entry.get().strip()
        if not url:
            return
        if not HAVE_YTDLP:
            messagebox.showerror(
                "MP3 Cover Tool",
                "This build doesn't include the YouTube downloader. Use the "
                "full MP3CoverTool build, not the Lite one.")
            return
        if not looks_like_youtube_link(url):
            messagebox.showwarning(
                "MP3 Cover Tool",
                "That doesn't look like a YouTube video or playlist link.")
            return

        out_dir = self.dl_dir or os.path.join(
            os.path.expanduser("~"), "Downloads", "MP3CoverTool Downloads")
        # Read the checkbox on the main thread — tkinter variables aren't
        # thread-safe, so the background worker must receive a plain bool
        # rather than touching self.crop_var itself.
        crop_square = bool(self.crop_var.get())

        self.dl_button.configure(state="disabled", text="Downloading…")
        self._set_label(self.dl_status, "Starting…", True)
        threading.Thread(target=self._download_worker,
                         args=(url, out_dir, crop_square), daemon=True).start()

    def _download_worker(self, url, out_dir, crop_square):
        def progress(msg):
            self.root.after(0, self._set_label, self.dl_status, msg, True)

        try:
            paths = download_youtube_audio(
                url, out_dir, ffmpeg_dir=_ffmpeg_dir(),
                crop_square=crop_square, progress=progress)
        except Exception as e:
            err_text = str(e)
            self.root.after(0, self._download_failed, err_text)
            return
        self.root.after(0, self._download_done, paths, out_dir)

    def _download_done(self, paths, out_dir):
        self.dl_button.configure(state="normal", text="Download")
        self._set_label(
            self.dl_status,
            f"Done! {len(paths)} file(s) saved as MP3 with cover art.", True)
        if messagebox.askyesno(
                "MP3 Cover Tool",
                f"Downloaded {len(paths)} file(s) to:\n{out_dir}\n\n"
                "Open that folder now?"):
            open_folder(out_dir)

    def _download_failed(self, message):
        self.dl_button.configure(state="normal", text="Download")
        self._set_label(self.dl_status, "Download failed — see the message.", True)
        messagebox.showerror("MP3 Cover Tool", f"Download failed:\n\n{message}")


def run_cli(image_path, mp3_paths, crop_square=False):
    """Command-line mode used for testing:
    python mp3_cover_tool.py cover.jpg a.mp3 [b.mp3 ...]"""
    if image_mime(image_path) is None:
        sys.exit("Image must be a .jpg/.jpeg/.png file")
    image_bytes, mime = prepare_cover(image_path, crop_square=crop_square)
    for mp3_path in mp3_paths:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(mp3_path)),
                               OUTPUT_FOLDER_NAME)
        os.makedirs(out_dir, exist_ok=True)
        MP3(mp3_path)
        out = embed_cover(mp3_path, image_bytes, mime, out_dir)
        print(f"ok: {out}  (cover {len(image_bytes)} bytes, {mime})")


def make_root():
    """Create the Tk root, using the drag-and-drop-capable one when available."""
    if HAVE_DND:
        try:
            return TkinterDnD.Tk()
        except Exception:
            pass
    return tk.Tk()


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        run_cli(sys.argv[1], sys.argv[2:])
    else:
        root = make_root()
        App(root)
        root.mainloop()
