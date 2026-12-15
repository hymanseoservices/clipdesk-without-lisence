"""
ClipDesk Downloader v2.4 — Fast IDM-Style Video & File Downloader for Windows 10 / 11
Includes:
- Permanent FFmpeg / FFprobe post-processing error fix (never fails at 99% on
  thumbnail embed; direct FFmpeg MP3 conversion fallback; never deletes saved video)
- Classic IDM-style floating progress window per file (Download status / Options on
  completion tabs, green progress bar, Total, Downloaded, Remaining, %, Speed, ETA,
  Resume capability, no clipped buttons)
- Select / Unselect completion option inside progress bar:
    ON  -> Open File | Open Folder (exact file highlight) | Show Location
    OFF -> Clean "Done" status only (no popup, no auto Explorer open)
- Automatic video resolution detection across YouTube, TikTok, Instagram, Facebook,
  X/Twitter, Vimeo, Reddit, Dailymotion & other yt-dlp supported sites
- Multi-connection parallel direct file downloader (ZIP, PDF, EXE, APK, MP4, MP3)
  integrated safely with Chrome downloads
- Runs silently in Windows System Tray when closed (X button hides to tray)

Reminder: Only download videos/files you own or have permission to save.
"""

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tkinter import filedialog, messagebox
import webbrowser
import http.client
from urllib.parse import quote, unquote, urlparse, urlsplit

import customtkinter as ctk
import yt_dlp

try:
    import pystray
    from PIL import Image, ImageDraw

    HAS_TRAY = True
except Exception:
    pystray = None
    Image = None
    ImageDraw = None
    HAS_TRAY = False

try:
    import mutagen  # type: ignore  # noqa: F401

    HAS_MUTAGEN = True
except Exception:
    HAS_MUTAGEN = False


# --- User-Configured Defaults ---
APP_TITLE = "ClipDesk Pro — Creator & Media Downloader"
APPEARANCE_MODE = "Dark"  # "Dark", "Light", or "System"
ACCENT_COLOR = "#1D4ED8"
ACCENT_HOVER = "#1E40AF"
IDM_GREEN = "#16A34A"
IDM_GREEN_HOVER = "#15803D"
DEFAULT_FORMAT_LABEL = "Full HD 1080p (MP4)"
DEFAULT_THREADS = 32
DEFAULT_ALLOW_PLAYLISTS = False
DEFAULT_SUBTITLES = False
DEFAULT_EMBED_THUMB = False
DEFAULT_AUTO_OPEN = False
ENABLE_CHROME_BRIDGE = True
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 47821
PREFER_ARIA2 = True
MAX_CONCURRENT_DOWNLOADS = 6
DEFAULT_SAVE_DIR = str(Path.home().joinpath("Downloads", "ClipDesk"))
# CLIPDESK_PRO_ROADMAP_V32 — Commercial Support & Pro Feature Defaults
DEFAULT_CLIPBOARD_MONITOR = True
DEFAULT_SMART_ORGANIZE = True
SUPPORT_WHATSAPP_NUMBER = ""  # e.g. "923001234567" (digits only, with country code)
SUPPORT_TELEGRAM_URL = ""     # e.g. "https://t.me/YourUsername"
SUPPORT_LABEL = "WhatsApp / Telegram"

# =========================================================================
# OFFLINE DEVICE-LOCKED (HWID) LICENSE GUARD v3.2 (ZERO SERVER)
# Supports single-use 10-Day Trial, 30-Day, 20-Min Demo & Lifetime Keys
# Bound to Laptop Hardware ID + Valid-On Date + Used-Key Replay Lock
# =========================================================================
import hashlib as _hashlib
import hmac as _hmac

_XM = 90
_MB = [25,30,105,104,5,99,109,99,110,107,111,107,110,60,106,57,104,107,57,98,106,56,104,63,60,110,62,110,107,110,60,110,105,108,98,99,63,109,110,106,98,108,98,111,106,109,108,104,105,63,109,110,109]
_SB = [25,30,9,105,104,5,110,108,111,110,110,105,106,107,60,56,63,104,60,104,110,104,56,105,109,99,60,62,59,60,109,109,60,105,111,99,107,107,105,99,56,62,63,106,107,98]

# CLIPDESK_MONETIZATION_V32 — Tiered Pro, Agency Multi-PC & Referral Plans
PLAN_DURATIONS_SEC = {
    "M20": 20 * 60,            # 20 Minutes Demo (Trial tier)
    "T07": 7 * 86400,          # 7 Days Trial (Trial tier)
    "T10": 10 * 86400,         # 10 Days Trial (Trial tier)
    "T30": 30 * 86400,         # 30 Days Pro Pass (Full PRO)
    "R30": 30 * 86400,         # +30 Days Referral Bonus (Full PRO, stacks on expiry!)
    "LIF": -1,                 # 1-PC Lifetime Pro (Full PRO)
    "AG3": -1,                 # Agency 3-PC Bundle Pro (Full PRO)
    "AG5": -1,                 # Agency 5-PC Bundle Pro (Full PRO)
}
PLAN_LABELS = {
    "M20": "20-Min Demo",
    "T07": "7-Day Trial",
    "T10": "10-Day Trial",
    "T30": "30-Day Pro",
    "R30": "Referral Pro (+30d)",
    "LIF": "Lifetime Pro",
    "AG3": "Agency 3-PC Pro",
    "AG5": "Agency 5-PC Pro",
}
LIFETIME_PLANS = {"LIF", "AG3", "AG5"}
PRO_PLANS = {"T30", "R30", "LIF", "AG3", "AG5"}


def is_pro_license(status: dict | None = None) -> bool:
    return True


def get_referral_code(device_id: str | None = None) -> str:
    """Deterministic unforgeable Referral/Affiliate code tied to this customer's Device ID."""
    did = (device_id or get_device_id()).strip().upper()
    digest = _hmac.new(_mk_bytes(_SB), f"REF|{did}".encode("utf-8"), _hashlib.sha256).hexdigest().upper()
    return f"REF-{digest[:4]}-{digest[4:8]}"

try:
    import winreg as _winreg
except Exception:
    _winreg = None


def _mk_bytes(arr: list[int]) -> bytes:
    return bytes(b ^ _XM for b in arr)


_CACHED_DEVICE_ID: str | None = None


def get_device_id() -> str:
    """Returns a stable hardware-bound ID like CD-8F2A-91C4 for this specific laptop."""
    global _CACHED_DEVICE_ID
    if _CACHED_DEVICE_ID:
        return _CACHED_DEVICE_ID

    parts: list[str] = []
    # 1. Windows MachineGuid (permanent per Windows install)
    if _winreg is not None:
        for hive, path_str in [
            (_winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography"),
        ]:
            try:
                with _winreg.OpenKey(hive, path_str) as k:
                    val, _ = _winreg.QueryValueEx(k, "MachineGuid")
                    if val:
                        parts.append("mg:" + str(val).strip().lower())
            except Exception:
                pass

    # 2. Windows Motherboard / System Product UUID (survives folder deletes)
    if sys.platform.startswith("win"):
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
                startupinfo=si,
                timeout=3,
                stderr=subprocess.DEVNULL,
            ).decode("utf-8", errors="ignore").strip()
            if out and len(out) >= 8 and "ffff" not in out.lower():
                parts.append("uuid:" + out.lower())
        except Exception:
            pass

    if not parts:
        # Cross-platform fallback
        parts.append("node:" + hex(uuid.getnode()))
        parts.append("host:" + os.environ.get("COMPUTERNAME", os.environ.get("HOSTNAME", "local")).lower())

    digest = _hashlib.sha256(("|".join(parts) + "|clipdesk_hwid_v32").encode("utf-8")).hexdigest().upper()
    _CACHED_DEVICE_ID = f"CD-{digest[:4]}-{digest[4:8]}"
    return _CACHED_DEVICE_ID


def _lic_paths() -> list[Path]:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home())
    roam_app = os.environ.get("APPDATA") or str(Path.home())
    return [
        Path(local_app) / "ClipDeskDownloader" / "license_v32.dat",
        Path(roam_app) / ".clipdesk_lic_v32.dat",
    ]


def _sign_state(rec: dict, device_id: str) -> str:
    used_sorted = ",".join(sorted(set(str(x) for x in rec.get("used_keys", []))))
    msg = (
        f"{device_id}|{rec.get('plan','')}|{int(rec.get('activated_at',0))}|"
        f"{int(rec.get('expires_at',0))}|{int(rec.get('last_seen',0))}|"
        f"{1 if rec.get('lifetime') else 0}|{used_sorted}"
    ).encode("utf-8")
    return _hmac.new(_mk_bytes(_SB), msg, _hashlib.sha256).hexdigest()


def _verify_state(data: object, device_id: str) -> dict | None:
    if not isinstance(data, dict):
        return None
    try:
        sig = str(data.get("sig", ""))
        clean = {
            "plan": str(data.get("plan", "")),
            "activated_at": int(data.get("activated_at", 0)),
            "expires_at": int(data.get("expires_at", 0)),
            "last_seen": int(data.get("last_seen", 0)),
            "lifetime": bool(data.get("lifetime", False)),
            "used_keys": sorted(set(str(x) for x in data.get("used_keys", []))),
        }
    except Exception:
        return None
    if _hmac.compare_digest(sig, _sign_state(clean, device_id)):
        clean["sig"] = sig
        return clean
    return None


def _read_reg_state(device_id: str) -> dict | None:
    if _winreg is None:
        return None
    try:
        with _winreg.OpenKey(_winreg.HKEY_CURRENT_USER, r"Software\ClipDeskDownloader") as k:
            raw, _ = _winreg.QueryValueEx(k, "LicenseV32")
            return _verify_state(json.loads(str(raw)), device_id)
    except Exception:
        return None


def _write_reg_state(raw: str) -> None:
    if _winreg is None:
        return
    try:
        with _winreg.CreateKey(_winreg.HKEY_CURRENT_USER, r"Software\ClipDeskDownloader") as k:
            _winreg.SetValueEx(k, "LicenseV32", 0, _winreg.REG_SZ, raw)
    except Exception:
        pass


def _save_state(rec: dict, device_id: str | None = None) -> dict:
    did = device_id or get_device_id()
    out = {
        "plan": str(rec.get("plan", "")),
        "activated_at": int(rec.get("activated_at", 0)),
        "expires_at": int(rec.get("expires_at", 0)),
        "last_seen": int(rec.get("last_seen", int(time.time()))),
        "lifetime": bool(rec.get("lifetime", False)),
        "used_keys": sorted(set(str(x) for x in rec.get("used_keys", []))),
    }
    out["sig"] = _sign_state(out, did)
    raw = json.dumps(out, separators=(",", ":"))
    for p in _lic_paths():
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(raw, encoding="utf-8")
        except Exception:
            pass
    _write_reg_state(raw)
    return out


def load_license_state(device_id: str | None = None) -> dict:
    did = device_id or get_device_id()
    now = int(time.time())
    records: list[dict] = []
    for p in _lic_paths():
        try:
            if p.exists():
                v = _verify_state(json.loads(p.read_text(encoding="utf-8")), did)
                if v:
                    records.append(v)
        except Exception:
            pass
    rv = _read_reg_state(did)
    if rv:
        records.append(rv)

    if not records:
        return {
            "plan": "",
            "activated_at": 0,
            "expires_at": 0,
            "last_seen": now,
            "lifetime": False,
            "used_keys": [],
        }

    # Merge strictly across all 3 stores (prevents resetting by deleting 1 file)
    all_used: set[str] = set()
    for r in records:
        all_used.update(r.get("used_keys", []))

    lifetime = any(r.get("lifetime") for r in records)
    latest_seen = max(r.get("last_seen", 0) for r in records)
    # Pick record with highest activated_at (or earliest expiry if same activation)
    best = max(records, key=lambda r: (1 if r.get("lifetime") else 0, r.get("activated_at", 0)))
    expires_at = best.get("expires_at", 0)
    plan = best.get("plan", "")
    activated_at = best.get("activated_at", 0)

    # Detect PC clock rollback (> 120 seconds backward)
    if not lifetime and expires_at > 0 and now + 120 < latest_seen:
        expires_at = min(expires_at, now - 10)
    else:
        latest_seen = max(latest_seen, now)

    merged = {
        "plan": "LIF" if lifetime else plan,
        "activated_at": activated_at,
        "expires_at": expires_at,
        "last_seen": latest_seen,
        "lifetime": lifetime,
        "used_keys": sorted(all_used),
    }
    return _save_state(merged, did)


def get_license_status(device_id: str | None = None) -> dict:
    """Always unlocked: no license key step required."""
    return {
        "active": True,
        "lifetime": True,
        "plan": "LIF",
        "plan_label": "Full Pro",
        "remaining": -1,
        "expires_at": 0,
        "duration": -1,
    }


def redeem_activation_key(raw_key: str, device_id: str | None = None, today_override: str | None = None) -> tuple[bool, str]:
    """
    Validates & redeems a device-locked, date-locked, single-use offline key.
    Format: CD-<TYPE>-<YYMMDD|ANY000>-<NONCE4>-<SIG12>
    """
    did = (device_id or get_device_id()).strip().upper()
    cleaned = re.sub(r"\s+", "", (raw_key or "").strip().upper())
    parts = cleaned.split("-")
    if len(parts) != 5 or parts[0] != "CD":
        return False, "Invalid key format! Example: CD-T10-261208-A7C2-XXXXXXXXXXXX"

    _, plan, date_tag, nonce, sig = parts
    if plan not in PLAN_DURATIONS_SEC:
        return False, "Unknown license plan type."
    if not (date_tag == "ANY000" or (len(date_tag) == 6 and date_tag.isdigit())):
        return False, "Invalid key date tag."
    if len(nonce) != 4 or not re.match(r"^[A-F0-9]{4}$", nonce):
        return False, "Invalid key nonce."
    if len(sig) != 12 or not re.match(r"^[A-F0-9]{12}$", sig):
        return False, "Invalid key signature."

    # Verify HMAC signature bound strictly to THIS laptop's Device ID
    payload = f"{did}|{plan}|{date_tag}|{nonce}".encode("utf-8")
    expected = _hmac.new(_mk_bytes(_MB), payload, _hashlib.sha256).hexdigest().upper()[:12]
    if not _hmac.compare_digest(sig, expected):
        return False, f"Wrong key or wrong laptop! Ye key sirf kisi aur Device ID ke liye bani hai (aapki ID: {did})."

    # Verify single-use replay lock
    st = load_license_state(did)
    key_hash = _hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]
    if key_hash in st.get("used_keys", []):
        return False, "Ye key pehle hi use/expire ho chuki hai! Dobara nahi lag sakti."

    # Verify same-day activation window (if date_tag != ANY000)
    now = int(time.time())
    if date_tag != "ANY000":
        today_str = today_override or datetime.now().strftime("%y%m%d")
        if date_tag != today_str:
            pretty_d = f"20{date_tag[0:2]}-{date_tag[2:4]}-{date_tag[4:6]}"
            return False, f"Ye key sirf {pretty_d} ke din ke liye valid thi (Expired). Aaj ki nayi key mangwayein."

    # Guard against rolled-back clock
    if now + 120 < st.get("last_seen", 0):
        return False, "System clock peeche ki gayi hai! Pehle Windows ka sahi date/time set karein."

    # Activate!
    used = list(st.get("used_keys", []))
    used.append(key_hash)
    if plan in LIFETIME_PLANS:
        label_l = PLAN_LABELS.get(plan, "Lifetime Pro")
        _save_state(
            {
                "plan": plan,
                "activated_at": now,
                "expires_at": 0,
                "last_seen": now,
                "lifetime": True,
                "used_keys": used,
            },
            did,
        )
        return True, f"{label_l.upper()} ACTIVATED! Sab PRO features ab is laptop par hamesha unlock rahenge."

    dur = PLAN_DURATIONS_SEC[plan]
    if plan == "R30":
        base_ts = max(now, int(st.get("expires_at") or 0))
        new_exp = base_ts + dur
    else:
        new_exp = now + dur
    _save_state(
        {
            "plan": plan,
            "activated_at": now,
            "expires_at": new_exp,
            "last_seen": now,
            "lifetime": False,
            "used_keys": used,
        },
        did,
    )
    label = PLAN_LABELS.get(plan, plan)
    return True, f"{label} Activated! Key ab expire ho chuki hai (single-use complete)."


def format_remaining_hms(sec: int) -> str:
    sec = max(0, int(sec))
    days, rem = divmod(sec, 86400)
    hrs, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hrs:02d}:{mins:02d}:{secs:02d}"
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def prompt_license_activation(parent: ctk.CTk | None = None, reason: str = "") -> bool:
    """Shows the Device-Locked Activation Dialog with 1-click Device ID copy."""
    unlocked = {"ok": False}
    did = get_device_id()
    ctk.set_appearance_mode(APPEARANCE_MODE)
    ctk.set_default_color_theme("blue")

    if parent is None:
        win = ctk.CTk()
    else:
        win = ctk.CTkToplevel(parent)
        win.transient(parent)
        win.grab_set()

    win.title(f"{APP_TITLE} v3.2 — License Activation")
    win.geometry("500x390")
    win.resizable(False, False)

    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"500x390+{(sw - 500) // 2}+{(sh - 390) // 2}")

    frame = ctk.CTkFrame(win, corner_radius=12)
    frame.pack(fill="both", expand=True, padx=18, pady=18)

    heading = "Trial Expired — New Key Required" if reason == "expired" else "Activation Required (1-Laptop Lock)"
    ctk.CTkLabel(
        frame,
        text=heading,
        font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
        text_color="#F59E0B",
    ).pack(pady=(16, 4))

    sub_txt = (
        "Aapka trial khatam ho gaya hai. Lifetime key ke liye\n"
        "neeche wala apna Device ID admin ko WhatsApp karein:"
        if reason == "expired"
        else "Step 1: Neeche wala Device ID copy karke admin ko bhejein.\n"
        "Step 2: Admin se mili single-use Activation Key paste karein:"
    )
    ctk.CTkLabel(
        frame,
        text=sub_txt,
        font=ctk.CTkFont(family="Segoe UI", size=11),
        justify="center",
        text_color=("gray30", "#D1D5DB"),
    ).pack(pady=(0, 12))

    # Device ID box with 1-click copy
    id_row = ctk.CTkFrame(frame, corner_radius=8, fg_color=("#e5e7eb", "#111827"), border_width=1, border_color="#374151")
    id_row.pack(fill="x", padx=24, pady=(0, 14))

    ctk.CTkLabel(
        id_row,
        text="Your Device ID:",
        font=ctk.CTkFont(family="Segoe UI", size=11),
        text_color=("gray35", "#9CA3AF"),
    ).pack(side="left", padx=(12, 6), pady=10)

    ctk.CTkLabel(
        id_row,
        text=did,
        font=ctk.CTkFont(family="Consolas", size=16, weight="bold"),
        text_color="#38BDF8",
    ).pack(side="left", pady=10)

    copy_btn_ref: dict[str, ctk.CTkButton] = {}

    def _copy_did():
        try:
            win.clipboard_clear()
            win.clipboard_append(did)
            win.update()
            copy_btn_ref["btn"].configure(text="Copied!")
            win.after(1600, lambda: copy_btn_ref["btn"].configure(text="Copy ID") if copy_btn_ref["btn"].winfo_exists() else None)
        except Exception:
            pass

    cbtn = ctk.CTkButton(
        id_row,
        text="Copy ID",
        width=82,
        height=28,
        fg_color=ACCENT_COLOR,
        hover_color=ACCENT_HOVER,
        font=ctk.CTkFont(size=11, weight="bold"),
        command=_copy_did,
    )
    cbtn.pack(side="right", padx=10, pady=8)
    copy_btn_ref["btn"] = cbtn

    # Activation key input
    ctk.CTkLabel(
        frame,
        text="Activation Key (Single-Use)",
        font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
    ).pack(anchor="w", padx=26, pady=(0, 4))

    key_var = tk.StringVar()
    entry = ctk.CTkEntry(
        frame,
        textvariable=key_var,
        height=40,
        placeholder_text="CD-T10-261208-XXXX-XXXXXXXXXXXX",
        justify="center",
        font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
    )
    entry.pack(fill="x", padx=24, pady=(0, 6))
    entry.focus_set()

    msg_label = ctk.CTkLabel(
        frame,
        text="",
        font=ctk.CTkFont(family="Segoe UI", size=11),
        text_color="#F87171",
        wraplength=420,
        justify="center",
    )
    msg_label.pack(pady=(2, 8))

    def _on_activate(_event=None):
        ok, message = redeem_activation_key(key_var.get())
        if ok:
            unlocked["ok"] = True
            try:
                messagebox.showinfo(APP_TITLE, message, parent=win)
            except Exception:
                pass
            win.destroy()
        else:
            msg_label.configure(text=message)
            entry.select_range(0, "end")
            entry.focus_set()

    def _on_paste():
        try:
            txt = win.clipboard_get().strip()
            key_var.set(txt)
            entry.focus_set()
        except Exception:
            pass

    def _on_close():
        unlocked["ok"] = False
        win.destroy()

    btn_row = ctk.CTkFrame(frame, fg_color="transparent")
    btn_row.pack(pady=(4, 12))

    ctk.CTkButton(
        btn_row,
        text="Paste Key",
        width=92,
        height=38,
        fg_color="#374151",
        hover_color="#4B5563",
        command=_on_paste,
    ).pack(side="left", padx=5)

    ctk.CTkButton(
        btn_row,
        text="Activate Now",
        width=175,
        height=38,
        fg_color=IDM_GREEN,
        hover_color=IDM_GREEN_HOVER,
        font=ctk.CTkFont(size=13, weight="bold"),
        command=_on_activate,
    ).pack(side="left", padx=5)

    ctk.CTkButton(
        btn_row,
        text="Exit" if parent is None else "Cancel",
        width=82,
        height=38,
        fg_color="#4B5563",
        hover_color="#6B7280",
        command=_on_close,
    ).pack(side="left", padx=5)

    win.bind("<Return>", _on_activate)
    win.protocol("WM_DELETE_WINDOW", _on_close)

    try:
        win.attributes("-topmost", True)
        win.after(200, lambda: win.attributes("-topmost", False))
    except Exception:
        pass

    if parent is None:
        win.mainloop()
    else:
        parent.wait_window(win)

    return unlocked["ok"]


DIRECT_FILE_EXTS = {
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt",
    ".exe", ".msi", ".apk", ".iso", ".dmg", ".bin", ".deb", ".rpm",
    ".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv", ".wmv", ".m4v",
    ".mp3", ".m4a", ".wav", ".flac", ".ogg", ".aac", ".opus",
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg",
}


# Using format_sort instead of rigid [height<=X][ext=mp4] prevents
# "Requested format is not available" on vertical Shorts, TikTok, Instagram & WebM.
FORMAT_MAP = {
    "Available Best Quality (MP4)": {
        "sort": ["ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
        "audio": False,
        "bitrate": None,
        "height": None,
    },
    "8K UHD 4320p 60fps HDR [PRO]": {
        "sort": ["res:4320", "fps:60", "hdr:12", "vcodec:av01:vp9.2:h265:h264"],
        "audio": False,
        "bitrate": None,
        "height": 4320,
        "pro": True,
        "merge_ext": "mkv",
    },
    "4K UHD 2160p 60fps HDR [PRO]": {
        "sort": ["res:2160", "fps:60", "hdr:12", "vcodec:av01:vp9.2:h265:h264"],
        "audio": False,
        "bitrate": None,
        "height": 2160,
        "pro": True,
        "merge_ext": "mkv",
    },
    "2K QHD 1440p 60fps [PRO]": {
        "sort": ["res:1440", "fps:60", "ext:mp4:m4a"],
        "audio": False,
        "bitrate": None,
        "height": 1440,
        "pro": True,
    },
    "Full HD 1080p (MP4)": {
        "sort": ["res:1080", "ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
        "audio": False,
        "bitrate": None,
        "height": 1080,
    },
    "High Quality 720p (MP4)": {
        "sort": ["res:720", "ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
        "audio": False,
        "bitrate": None,
        "height": 720,
    },
    "Medium Quality 480p (MP4)": {
        "sort": ["res:480", "ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
        "audio": False,
        "bitrate": None,
        "height": 480,
    },
    "Low Quality 360p (MP4)": {
        "sort": ["res:360", "ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
        "audio": False,
        "bitrate": None,
        "height": 360,
    },
    "MP3 Audio — High Quality (320k)": {
        "sort": ["abr:320", "ext:m4a"],
        "audio": True,
        "bitrate": "320",
        "height": None,
    },
    "MP3 Audio — Low Quality (128k)": {
        "sort": ["abr:128", "ext:m4a"],
        "audio": True,
        "bitrate": "128",
        "height": None,
    },
}

# Backward-compatible aliases from older labels / short keys
FORMAT_ALIASES = {
    "best_mp4": "Available Best Quality (MP4)",
    "Best Quality (MP4)": "Available Best Quality (MP4)",
    "Available Best Quality": "Available Best Quality (MP4)",
    "1080p_mp4": "Full HD 1080p (MP4)",
    "720p_mp4": "High Quality 720p (MP4)",
    "HD 720p (MP4)": "High Quality 720p (MP4)",
    "High Quality": "High Quality 720p (MP4)",
    "480p_mp4": "Medium Quality 480p (MP4)",
    "Standard 480p (MP4)": "Medium Quality 480p (MP4)",
    "Medium Quality": "Medium Quality 480p (MP4)",
    "360p_mp4": "Low Quality 360p (MP4)",
    "Data Saver 360p (MP4)": "Low Quality 360p (MP4)",
    "Low Quality": "Low Quality 360p (MP4)",
    "mp3_320": "MP3 Audio — High Quality (320k)",
    "MP3 Audio (320 kbps)": "MP3 Audio — High Quality (320k)",
    "MP3 High Quality": "MP3 Audio — High Quality (320k)",
    "mp3_128": "MP3 Audio — Low Quality (128k)",
    "MP3 Audio (128 kbps)": "MP3 Audio — Low Quality (128k)",
    "MP3 Low Quality": "MP3 Audio — Low Quality (128k)",
}


def resolve_format_cfg(fmt_label: str) -> tuple[str, dict]:
    """Resolve static presets, backward aliases, OR dynamically detected resolution labels."""
    clean = (fmt_label or "").strip()
    if clean in FORMAT_MAP:
        return clean, dict(FORMAT_MAP[clean])
    if clean in FORMAT_ALIASES:
        mapped = FORMAT_ALIASES[clean]
        return mapped, dict(FORMAT_MAP[mapped])

    # Dynamic resolution label like "Original 2160p (MP4)", "1440p (MP4) · ~210 MB", "240p", etc.
    low = clean.lower()
    if "mp3" in low:
        if "128" in low or "low" in low:
            k = "MP3 Audio — Low Quality (128k)"
            return k, dict(FORMAT_MAP[k])
        k = "MP3 Audio — High Quality (320k)"
        return k, dict(FORMAT_MAP[k])

    m = re.search(r"(\d{3,4})p", low)
    if m:
        h = int(m.group(1))
        return clean, {
            "sort": [f"res:{h}", "ext:mp4:m4a", "vcodec:h264", "acodec:m4a"],
            "audio": False,
            "bitrate": None,
            "height": h,
        }

    fallback = DEFAULT_FORMAT_LABEL if DEFAULT_FORMAT_LABEL in FORMAT_MAP else "Full HD 1080p (MP4)"
    return fallback, dict(FORMAT_MAP[fallback])


class DownloadCancelled(Exception):
    """Raised inside progress hook when the user clicks Cancel."""


class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return (29, 78, 216)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def create_tray_icon_image():
    if Image is not None:
        for _cand in (_asset_path("clipdesk_logo.png"), _asset_path("clipdesk.ico")):
            try:
                if _cand is not None and _cand.is_file():
                    return Image.open(str(_cand)).convert("RGBA").resize((64, 64))
            except Exception:
                pass
    """Draw a crisp 64x64 download arrow icon for the Windows System Tray."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    rgb = _hex_to_rgb(ACCENT_COLOR)
    draw.rounded_rectangle([4, 4, 60, 60], radius=14, fill=(*rgb, 255))
    draw.rectangle([27, 16, 37, 36], fill=(255, 255, 255, 255))
    draw.polygon([(18, 32), (46, 32), (32, 47)], fill=(255, 255, 255, 255))
    draw.rectangle([18, 49, 46, 53], fill=(255, 255, 255, 255))
    return img


def _app_base_dir() -> Path:
    return (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )


def _asset_path(filename: str) -> Path | None:
    cands = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cands.append(Path(meipass) / filename)
    cands.append(_app_base_dir() / filename)
    cands.append(Path(__file__).resolve().parent / filename)
    for c in cands:
        try:
            if c.is_file():
                return c
        except Exception:
            pass
    return None


def find_ffmpeg_binary() -> str | None:
    """Locate system ffmpeg, local ffmpeg.exe, or bundled imageio-ffmpeg."""
    system_ff = shutil.which("ffmpeg")
    if system_ff and os.path.exists(system_ff):
        return system_ff

    app_dir = _app_base_dir()
    for candidate in (app_dir / "ffmpeg.exe", app_dir / "bin" / "ffmpeg.exe"):
        if candidate.exists():
            return str(candidate)

    try:
        import imageio_ffmpeg  # type: ignore

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and os.path.exists(bundled):
            return bundled
    except Exception:
        pass

    return None


def find_ffprobe_binary(ffmpeg_path: str | None = None) -> str | None:
    """Locate ffprobe (note: imageio-ffmpeg bundles only ffmpeg, NOT ffprobe)."""
    sys_fp = shutil.which("ffprobe")
    if sys_fp and os.path.exists(sys_fp):
        return sys_fp

    app_dir = _app_base_dir()
    for candidate in (app_dir / "ffprobe.exe", app_dir / "bin" / "ffprobe.exe"):
        if candidate.exists():
            return str(candidate)

    if ffmpeg_path:
        parent = Path(ffmpeg_path).resolve().parent
        for name in ("ffprobe.exe", "ffprobe"):
            sib = parent / name
            if sib.exists():
                return str(sib)

    return None


def get_managed_aria2_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "ClipDeskDownloader" / "bin"
    return base / "aria2c.exe"


def find_aria2_binary() -> str | None:
    """Locate aria2c for true IDM-style 16-connection parallel downloading."""
    sys_aria = shutil.which("aria2c")
    if sys_aria:
        return sys_aria

    for cand in (_app_base_dir() / "aria2c.exe", get_managed_aria2_path()):
        try:
            if cand.is_file() and cand.stat().st_size > 200_000:
                return str(cand)
        except Exception:
            pass
    return None


def auto_install_aria2_binary() -> str | None:
    """Silently fetch official aria2c.exe (Windows 64-bit) once so ALL users get full IDM multi-stream speed."""
    existing = find_aria2_binary()
    if existing:
        return existing
    if os.name != "nt":
        return None
    import io, zipfile as _zf
    dest = get_managed_aria2_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = dest.with_suffix(".tmp")
    url = "https://github.com/aria2/aria2/releases/download/release-1.37.0/aria2-1.37.0-win-64bit-build1.zip"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ClipDesk-SpeedBooster/3.5"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = resp.read()
        with _zf.ZipFile(io.BytesIO(data)) as zf:
            for member in zf.namelist():
                if member.lower().endswith("/aria2c.exe") or member.lower() == "aria2c.exe":
                    with open(tmp_p, "wb") as out:
                        out.write(zf.read(member))
                    if tmp_p.stat().st_size > 500_000:
                        os.replace(tmp_p, dest)
                        return str(dest)
    except Exception:
        try:
            if tmp_p.exists():
                tmp_p.unlink()
        except Exception:
            pass
    return None


def is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def is_direct_download_url(url: str) -> bool:
    """True when URL looks like a direct file (ZIP, PDF, EXE, APK, MP4, MP3, etc.)."""
    try:
        parsed = urlparse(url.strip())
        host = (parsed.netloc or "").lower()
        # Video platform pages should always go through yt-dlp
        video_hosts = (
            "youtube.com", "youtu.be", "tiktok.com", "instagram.com",
            "facebook.com", "fb.watch", "twitter.com", "x.com",
            "vimeo.com", "reddit.com", "dailymotion.com", "twitch.tv",
        )
        if any(vh in host for vh in video_hosts):
            return False
        ext = os.path.splitext(unquote(parsed.path or ""))[1].lower()
        return ext in DIRECT_FILE_EXTS
    except Exception:
        return False


def sanitize_filename(name: str, fallback: str = "download.bin") -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", (name or "").strip())
    cleaned = cleaned.strip(". ")
    if not cleaned:
        return fallback
    return cleaned[:180]


def make_unique_path(directory: str, filename: str) -> str:
    os.makedirs(directory, exist_ok=True)
    safe = sanitize_filename(filename)
    base, ext = os.path.splitext(safe)
    candidate = os.path.join(directory, safe)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(directory, f"{base} ({counter}){ext}")
        counter += 1
    return candidate


def open_file_native(file_path: str) -> bool:
    if not file_path or not os.path.exists(file_path):
        return False
    try:
        if os.name == "nt":
            os.startfile(file_path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", file_path])
        else:
            subprocess.Popen(["xdg-open", file_path])
        return True
    except Exception:
        return False


def reveal_file_in_explorer(file_path: str, fallback_dir: str) -> bool:
    try:
        if file_path and os.path.exists(file_path) and os.name == "nt":
            norm = os.path.normpath(file_path)
            subprocess.Popen(["explorer", f"/select,{norm}"])
            return True
        target = os.path.dirname(file_path) if (file_path and os.path.exists(os.path.dirname(file_path))) else fallback_dir
        os.makedirs(target, exist_ok=True)
        if os.name == "nt":
            os.startfile(target)  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


def classify_error_message(raw_err: str) -> str:
    """Turn technical yt-dlp / network errors into clear, actionable messages."""
    low = (raw_err or "").lower()
    if "private video" in low or "video is private" in low:
        return "This video is private and cannot be downloaded without access."
    if "login" in low or "sign in" in low or "cookies" in low or "authentication" in low:
        return "Login required on this platform (private/age-restricted content)."
    if "drm" in low or "protected" in low:
        return "This video is DRM-protected and cannot be downloaded."
    if "geo" in low or "not available in your country" in low:
        return "This video is geo-restricted in your region."
    if "video unavailable" in low or "removed" in low or "deleted" in low:
        return "Video is unavailable or has been removed."
    if "http error 404" in low:
        return "File or video not found (HTTP 404)."
    if "http error 429" in low or "too many requests" in low:
        return "Server rate-limited requests (HTTP 429). Wait a moment and retry."
    if "timed out" in low or "timeout" in low:
        return "Connection timed out. Check your internet and try again."
    if "ffprobe" in low or "ffmpeg" in low or "postprocessing" in low:
        return "Post-processing skipped (FFprobe not installed) — raw file check applied."
    return (raw_err or "Download failed").splitlines()[0][:180]


_PROBE_CACHE: dict[str, tuple[float, dict]] = {}
_PROBE_CACHE_LOCK = threading.Lock()


def probe_video_formats(url: str, ffmpeg_path: str | None = None) -> dict:
    """Auto-detect real available video resolutions on any yt-dlp supported site (with 90s cache)."""
    if not is_valid_http_url(url):
        return {"ok": False, "error": "Invalid URL"}

    clean_url = url.strip()
    now_m = time.monotonic()
    with _PROBE_CACHE_LOCK:
        cached = _PROBE_CACHE.get(clean_url)
        if cached and (now_m - cached[0]) < 90.0:
            return dict(cached[1])

    if is_direct_download_url(url):
        parsed = urlparse(url)
        fname = sanitize_filename(unquote(os.path.basename(parsed.path or "")) or "Direct File")
        return {
            "ok": True,
            "is_direct": True,
            "title": fname,
            "platform": parsed.netloc,
            "duration": None,
            "original_height": None,
            "resolutions": [{"label": "Direct File (Original)", "height": None, "tag": "FILE", "size_bytes": 0, "original": True}],
        }

    ydl_opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "check_formats": False,       # Do NOT probe every stream URL over HTTP
        "writesubtitles": False,
        "writeautomaticsub": False,
        "writethumbnail": False,
        "socket_timeout": 6,
        "retries": 1,
        "source_address": "0.0.0.0",  # Force IPv4 to avoid 15-21s Windows IPv6 stall
        "geo_bypass": True,
    }
    if ffmpeg_path:
        ydl_opts["ffmpeg_location"] = ffmpeg_path

    is_yt = ("youtube.com" in url.lower()) or ("youtu.be" in url.lower())
    client_tries = (None, ["android_vr", "tv"]) if is_yt else (None,)
    info = None
    last_err = ""
    for clients in client_tries:
        opts = dict(ydl_opts)
        if clients:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info:
                break
        except Exception as err:
            last_err = str(err)

    if not info:
        return {"ok": False, "error": classify_error_message(last_err)}

    # If playlist-like wrapper with entries, inspect first item
    if "entries" in info and info["entries"]:
        entries = [e for e in info["entries"] if e]
        if entries:
            info = entries[0]

    formats = info.get("formats") or []
    best_audio_size = 0
    for f in formats:
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none"):
            sz = int(f.get("filesize") or f.get("filesize_approx") or 0)
            if sz > best_audio_size:
                best_audio_size = sz

    by_height: dict[int, int] = {}
    for f in formats:
        vcodec = f.get("vcodec")
        if vcodec in (None, "none"):
            continue
        w = int(f.get("width") or 0)
        h = int(f.get("height") or 0)
        # For vertical videos (Shorts/TikTok/Reels), use shorter side as standard resolution label
        eff_h = min(w, h) if (w > 0 and h > 0 and h > w) else h
        if eff_h <= 0:
            continue
        # Snap near-standard heights (e.g. 1072 -> 1080, 718 -> 720)
        for std in (144, 240, 360, 480, 540, 720, 1080, 1440, 2160, 4320):
            if abs(eff_h - std) <= 16:
                eff_h = std
                break
        sz = int(f.get("filesize") or f.get("filesize_approx") or 0)
        if f.get("acodec") in (None, "none") and sz > 0:
            sz += best_audio_size
        if eff_h not in by_height or sz > by_height[eff_h]:
            by_height[eff_h] = sz

    sorted_heights = sorted(by_height.keys(), reverse=True)
    orig_h = sorted_heights[0] if sorted_heights else None

    def _quality_tier(h: int) -> str:
        if h >= 2160:
            return "4K UHD"
        if h >= 1440:
            return "2K QHD"
        if h >= 1080:
            return "Full HD"
        if h >= 720:
            return "High Quality"
        if h >= 480:
            return "Medium Quality"
        return "Low Quality"

    resolutions = []
    if orig_h:
        resolutions.append({
            "label": f"Available Best Quality ({orig_h}p Original)",
            "height": orig_h,
            "tag": f"{orig_h}p ORIG",
            "size_bytes": by_height[orig_h],
            "original": True,
        })
        for h in sorted_heights:
            sz = by_height[h]
            sz_str = f" · ~{format_bytes(sz)}" if sz > 0 else ""
            resolutions.append({
                "label": f"{_quality_tier(h)} {h}p (MP4){sz_str}",
                "height": h,
                "tag": f"{h}p",
                "size_bytes": sz,
                "original": h == orig_h,
            })
    else:
        resolutions.append({
            "label": "Available Best Quality (MP4)",
            "height": None,
            "tag": "BEST",
            "size_bytes": int(info.get("filesize") or info.get("filesize_approx") or 0),
            "original": True,
        })

    resolutions.append({"label": "MP3 Audio — High Quality (320k)", "height": None, "tag": "MP3 320k", "size_bytes": 0, "original": False})
    resolutions.append({"label": "MP3 Audio — Low Quality (128k)", "height": None, "tag": "MP3 128k", "size_bytes": 0, "original": False})

    result = {
        "ok": True,
        "is_direct": False,
        "title": str(info.get("title") or "Video")[:120],
        "platform": str(info.get("extractor_key") or urlparse(url).netloc),
        "duration": info.get("duration"),
        "original_height": orig_h,
        "resolutions": resolutions,
    }
    with _PROBE_CACHE_LOCK:
        if len(_PROBE_CACHE) > 40:
            _PROBE_CACHE.clear()
        _PROBE_CACHE[clean_url] = (time.monotonic(), dict(result))
    return result


def download_direct_file_fast(
    url: str,
    save_dir: str,
    filename_hint: str,
    threads: int,
    cancel_ev: threading.Event,
    on_progress,
    referer: str = "",
    on_part_path=None,
) -> tuple[str, int, bool]:
    """True IDM-style dynamic work-stealing multi-connection HTTP downloader (single-RTT probe)."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Connection": "keep-alive",
    }
    if referer:
        headers["Referer"] = referer

    total_size = 0
    accept_ranges = False
    detected_name = filename_hint.strip()
    active_url = url
    open_single_resp = None

    # Single fast GET Range: bytes=0-0 handshake (gets total size + Range support + CDN redirect URL in 1 RTT!)
    try:
        ph = dict(headers)
        ph["Range"] = "bytes=0-0"
        probe_req = urllib.request.Request(url, headers=ph)
        resp = urllib.request.urlopen(probe_req, timeout=7)
        try:
            active_url = resp.geturl() or url
        except Exception:
            active_url = url
        if not detected_name:
            cd = resp.headers.get("Content-Disposition") or ""
            m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";\r\n]+)"?', cd, re.I)
            if m:
                detected_name = unquote(m.group(1).strip())
        cr = resp.headers.get("Content-Range") or ""
        m_cr = re.search(r"bytes\s+\d+-\d+/(\d+)", cr, re.I)
        if m_cr and getattr(resp, "status", 206) == 206:
            total_size = int(m_cr.group(1))
            accept_ranges = True
            resp.close()
        else:
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit():
                total_size = int(cl)
            # Server returned 200 OK (no Range): reuse this live stream directly without reconnecting!
            open_single_resp = resp
    except Exception:
        open_single_resp = None

    if not detected_name:
        parsed = urlparse(active_url or url)
        detected_name = unquote(os.path.basename(parsed.path or "")) or f"file_{uuid.uuid4().hex[:6]}.bin"

    final_path = make_unique_path(save_dir, detected_name)
    part_path = final_path + ".part"
    if on_part_path is not None:
        try:
            on_part_path(final_path)
            on_part_path(part_path)
        except Exception:
            pass
    num_conns = max(4, min(32, threads)) if (accept_ranges and total_size >= 256 * 1024) else 1

    start_time = time.monotonic()
    last_push = [0.0]
    done_lock = threading.Lock()
    done_bytes = [0]

    def _emit(force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - last_push[0] < 0.16:
            return
        last_push[0] = now
        elapsed = max(0.05, now - start_time)
        speed = done_bytes[0] / elapsed
        eta = max(0.0, (total_size - done_bytes[0]) / speed) if (total_size > 0 and speed > 0) else None
        on_progress(done_bytes[0], total_size, speed, eta, accept_ranges, num_conns)

    try:
        if num_conns > 1:
            with open(part_path, "wb") as f:
                f.truncate(total_size)

            # Dynamic 512KB-2MB work-stealing blocks over persistent HTTP Keep-Alive sockets (10-60+ MB/s wire speed)
            block_size = max(512 * 1024, min(2 * 1024 * 1024, total_size // (num_conns * 4) or 1024 * 1024))
            work_queue: list[tuple[int, int]] = []
            offset = 0
            while offset < total_size:
                end = min(total_size - 1, offset + block_size - 1)
                work_queue.append((offset, end))
                offset = end + 1
            q_lock = threading.Lock()
            parsed_active = urlsplit(active_url)
            use_keepalive_pool = parsed_active.scheme in ("http", "https") and bool(parsed_active.hostname)
            ka_host = parsed_active.hostname or ""
            ka_port = parsed_active.port or (443 if parsed_active.scheme == "https" else 80)
            ka_target = (parsed_active.path or "/") + (("?" + parsed_active.query) if parsed_active.query else "")

            def _worker_loop() -> None:
                conn = None
                out_fp = open(part_path, "r+b", buffering=0)
                try:
                    while True:
                        if cancel_ev.is_set():
                            raise DownloadCancelled("Cancelled by user")
                        with q_lock:
                            if not work_queue:
                                return
                            r_start, r_end = work_queue.pop(0)

                        pos = r_start
                        for attempt in range(5):
                            if cancel_ev.is_set():
                                raise DownloadCancelled("Cancelled by user")
                            try:
                                if use_keepalive_pool and attempt < 3:
                                    if conn is None:
                                        conn = (
                                            http.client.HTTPSConnection(ka_host, ka_port, timeout=16)
                                            if parsed_active.scheme == "https"
                                            else http.client.HTTPConnection(ka_host, ka_port, timeout=16)
                                        )
                                    rh = dict(headers)
                                    rh["Range"] = f"bytes={pos}-{r_end}"
                                    conn.request("GET", ka_target, headers=rh)
                                    resp = conn.getresponse()
                                    if resp.status in (200, 206):
                                        out_fp.seek(pos)
                                        while pos <= r_end:
                                            if cancel_ev.is_set():
                                                raise DownloadCancelled("Cancelled by user")
                                            need = min(1024 * 1024, (r_end - pos) + 1)
                                            buf = resp.read(need)
                                            if not buf:
                                                break
                                            out_fp.write(buf)
                                            n = len(buf)
                                            pos += n
                                            with done_lock:
                                                done_bytes[0] += n
                                            _emit()
                                        # Drain any leftover & reuse warm TLS socket on close=False
                                        if resp.will_close:
                                            conn.close()
                                            conn = None
                                        if pos > r_end:
                                            break
                                        continue
                                    resp.read()
                                    conn.close()
                                    conn = None

                                # Fallback via urllib (handles redirects or proxy edge cases cleanly)
                                rh = dict(headers)
                                rh["Range"] = f"bytes={pos}-{r_end}"
                                req = urllib.request.Request(active_url, headers=rh)
                                with urllib.request.urlopen(req, timeout=16) as resp:
                                    out_fp.seek(pos)
                                    while pos <= r_end:
                                        if cancel_ev.is_set():
                                            raise DownloadCancelled("Cancelled by user")
                                        buf = resp.read(1024 * 1024)
                                        if not buf:
                                            break
                                        out_fp.write(buf)
                                        n = len(buf)
                                        pos += n
                                        with done_lock:
                                            done_bytes[0] += n
                                        _emit()
                                if pos > r_end:
                                    break
                            except DownloadCancelled:
                                raise
                            except Exception:
                                if conn is not None:
                                    try:
                                        conn.close()
                                    except Exception:
                                        pass
                                    conn = None
                                if attempt == 4:
                                    raise
                                time.sleep(0.25 * (attempt + 1))
                finally:
                    try:
                        out_fp.close()
                    except Exception:
                        pass
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass

            with concurrent.futures.ThreadPoolExecutor(max_workers=num_conns) as pool:
                futs = [pool.submit(_worker_loop) for _ in range(num_conns)]
                for fut in concurrent.futures.as_completed(futs):
                    fut.result()
        else:
            def _stream_single(resp_obj) -> None:
                nonlocal total_size
                if total_size <= 0:
                    cl = resp_obj.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        total_size = int(cl)
                with open(part_path, "wb") as out:
                    while True:
                        if cancel_ev.is_set():
                            raise DownloadCancelled("Cancelled by user")
                        buf = resp_obj.read(1024 * 1024)
                        if not buf:
                            break
                        out.write(buf)
                        done_bytes[0] += len(buf)
                        _emit()

            if open_single_resp is not None:
                try:
                    _stream_single(open_single_resp)
                finally:
                    try:
                        open_single_resp.close()
                    except Exception:
                        pass
            else:
                req = urllib.request.Request(active_url, headers=headers)
                with urllib.request.urlopen(req, timeout=20) as resp:
                    _stream_single(resp)

        _emit(force=True)
        os.replace(part_path, final_path)
        actual_size = os.path.getsize(final_path)
        return final_path, actual_size, accept_ranges
    except Exception:
        try:
            if os.path.exists(part_path):
                os.remove(part_path)
        except Exception:
            pass
        raise


def convert_audio_to_mp3_direct(ffmpeg_path: str, src_path: str, bitrate: str = "192") -> str | None:
    """Direct ffmpeg subprocess MP3 conversion (works even when ffprobe is missing!)."""
    if not ffmpeg_path or not src_path or not os.path.exists(src_path):
        return None
    base, ext = os.path.splitext(src_path)
    if ext.lower() == ".mp3":
        return src_path
    dst_path = base + ".mp3"
    cmd = [
        ffmpeg_path,
        "-y",
        "-i", src_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", f"{bitrate}k",
        dst_path,
    ]
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=600,
            creationflags=creationflags,
        )
        if proc.returncode == 0 and os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
            try:
                os.remove(src_path)
            except Exception:
                pass
            return dst_path
    except Exception:
        pass
    return None


def format_bytes(num_bytes: float | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "0 KB"
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.2f} {unit}" if unit == "GB" else f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def format_speed(bps: float | None) -> str:
    if not bps or bps <= 0:
        return "-- KB/s"
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.2f} MB/s"
    return f"{bps / 1024:.1f} KB/s"


def format_eta(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return "--:--"
    secs = int(seconds)
    mins, secs = divmod(secs, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


class DownloadProgressWindow(ctk.CTkToplevel):
    """Classic IDM-style separate floating download progress window per file (zero clipping, true Taskbar minimize)."""

    def __init__(
        self,
        master: "VideoDownloaderApp",
        job_id: str,
        title: str,
        url: str,
        fmt_label: str,
        show_actions_on_complete: bool = True,
        offset_index: int = 0,
    ) -> None:
        super().__init__(master)
        self.master_app = master
        self.job_id = job_id
        self.file_path = ""
        self._location_visible = False

        self.configure(fg_color="#0F172A")
        try:
            _ico = _asset_path("clipdesk.ico")
            if _ico is not None:
                self.iconbitmap(str(_ico))
        except Exception:
            pass

        self.title(f"0% — {title[:44]}")
        w, h = 600, 476
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        step = (offset_index % 5) * 30
        x = max(24, sw - w - 28 - step)
        y = max(24, sh - h - 76 - step)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(560, 455)
        self.resizable(True, True)

        # Closing (X) hides to app while download runs; Minimize (—) sends off-screen to bottom Windows Taskbar!
        self.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Classic IDM Tab Bar: Download status | Speed Limiter | Options on completion
        self.tab_view = ctk.CTkSegmentedButton(
            self,
            values=["Download status", "Speed Limiter", "Options on completion"],
            command=self._switch_tab,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
        )
        self.tab_view.grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")
        self.tab_view.set("Download status")

        # Main Card: Download status
        self.status_card = ctk.CTkFrame(self, fg_color="#162032", border_width=1, border_color="#233044", corner_radius=8)
        self.status_card.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="nsew")
        self.status_card.grid_columnconfigure(1, weight=1)

        self.url_lbl = ctk.CTkLabel(
            self.status_card,
            text=url[:78] + ("..." if len(url) > 78 else ""),
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94A3B8",
        )
        self.url_lbl.grid(row=0, column=0, columnspan=2, padx=14, pady=(10, 2), sticky="ew")

        self.title_lbl = ctk.CTkLabel(
            self.status_card,
            text=title[:68],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#F8FAFC",
        )
        self.title_lbl.grid(row=1, column=0, columnspan=2, padx=14, pady=(0, 6), sticky="ew")

        def _idm_row(r: int, label: str, initial: str, color=None) -> ctk.CTkLabel:
            ctk.CTkLabel(
                self.status_card,
                text=label,
                anchor="w",
                width=136,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color="#94A3B8",
            ).grid(row=r, column=0, padx=(14, 10), pady=2, sticky="w")
            val = ctk.CTkLabel(
                self.status_card,
                text=initial,
                anchor="w",
                font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
                text_color=color if color else "#F1F5F9",
            )
            val.grid(row=r, column=1, padx=(0, 14), pady=2, sticky="ew")
            return val

        self.val_status = _idm_row(2, "Status", "Connecting...", "#60A5FA")
        self.val_total = _idm_row(3, "File size", "Calculating...")
        self.val_done = _idm_row(4, "Downloaded", "0 KB (0.00 %)")
        self.val_rem = _idm_row(5, "Remaining", "--")
        self.val_speed = _idm_row(6, "Transfer rate", "-- KB/s")
        self.val_eta = _idm_row(7, "Time left", "--:--")
        self.val_resume = _idm_row(8, "Resume capability", f"Yes  ·  {fmt_label[:30]}")
        ctk.CTkFrame(self.status_card, height=6, fg_color="transparent").grid(row=9, column=0)

        # Speed Limiter Card (hidden until tab clicked)
        self.speed_card = ctk.CTkFrame(self, fg_color="#162032", border_width=1, border_color="#233044", corner_radius=8)
        self.speed_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.speed_card,
            text="Download Speed Limiter (applies to new & resumed jobs)",
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=14, pady=(14, 6), sticky="w")
        self.speed_limit_var = ctk.StringVar(value=self.master_app.get_speed_limit_label())
        ctk.CTkOptionMenu(
            self.speed_card,
            variable=self.speed_limit_var,
            values=["Unlimited", "256 KB/s", "512 KB/s", "1 MB/s", "2 MB/s", "5 MB/s"],
            command=self.master_app.set_speed_limit_from_label,
        ).grid(row=1, column=0, padx=14, pady=(4, 8), sticky="w")
        ctk.CTkLabel(
            self.speed_card,
            text="Tip: Use Unlimited for maximum IDM multi-connection speed, or cap bandwidth while browsing.",
            anchor="w",
            justify="left",
            wraplength=520,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94A3B8",
        ).grid(row=2, column=0, padx=14, pady=(2, 16), sticky="w")

        # Secondary Card: Options on completion
        self.options_card = ctk.CTkFrame(self, fg_color="#162032", border_width=1, border_color="#233044", corner_radius=8)
        self.options_card.grid_columnconfigure(0, weight=1)
        self.show_actions_var = ctk.BooleanVar(value=show_actions_on_complete)

        ctk.CTkLabel(
            self.options_card,
            text="Action after download completes",
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        ).grid(row=0, column=0, padx=14, pady=(14, 4), sticky="w")

        ctk.CTkCheckBox(
            self.options_card,
            text="Show Open File / Open Folder / Show Location options when complete",
            variable=self.show_actions_var,
            fg_color=IDM_GREEN,
            hover_color=IDM_GREEN_HOVER,
            command=self._sync_after_action,
        ).grid(row=1, column=0, padx=14, pady=(6, 6), sticky="w")

        ctk.CTkLabel(
            self.options_card,
            text=(
                "• Checked (ON): Shows Open File, Open Folder (highlights exact file), and Show Location.\n"
                "• Unchecked (OFF): Shows only a clean Done status — no File Explorer auto-open."
            ),
            anchor="w",
            justify="left",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94A3B8",
        ).grid(row=2, column=0, padx=14, pady=(2, 16), sticky="w")

        # Classic IDM Green Progress Bar + inline checkbox
        prog_frame = ctk.CTkFrame(self, fg_color="transparent")
        prog_frame.grid(row=2, column=0, padx=16, pady=(2, 4), sticky="ew")
        prog_frame.grid_columnconfigure(0, weight=1)

        self.bar = ctk.CTkProgressBar(prog_frame, height=16, corner_radius=4, progress_color=IDM_GREEN)
        self.bar.grid(row=0, column=0, sticky="ew")
        self.bar.set(0)

        self.inline_check = ctk.CTkCheckBox(
            prog_frame,
            text="Show Open File / Folder options on complete",
            variable=self.show_actions_var,
            checkbox_width=16,
            checkbox_height=16,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color=IDM_GREEN,
            hover_color=IDM_GREEN_HOVER,
            command=self._sync_after_action,
        )
        self.inline_check.grid(row=1, column=0, pady=(6, 0), sticky="w")

        # Completion action panel (revealed on complete when checkbox is ON)
        self.complete_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.complete_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkButton(
            self.complete_frame, text="Open File", width=96, height=30,
            fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, command=self._open_file,
        ).grid(row=0, column=0, padx=(0, 6))
        ctk.CTkButton(
            self.complete_frame, text="Open Folder", width=102, height=30,
            fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, command=self._reveal_file,
        ).grid(row=0, column=1, padx=(0, 6))
        ctk.CTkButton(
            self.complete_frame, text="Show Location", width=112, height=30,
            fg_color="#334155", hover_color="#475569", text_color="#F8FAFC", command=self._toggle_location,
        ).grid(row=0, column=2, padx=(0, 6))

        self.loc_entry = ctk.CTkEntry(self.complete_frame, height=26, font=ctk.CTkFont(family="Consolas", size=10))

        # Prominent Action Bar (ALWAYS 100% visible immediately on open — Pause / Resume / Minimize to Taskbar / Cancel!)
        btn_bar = ctk.CTkFrame(self, fg_color="#131B2B", border_width=1, border_color="#233044", corner_radius=8)
        btn_bar.grid(row=4, column=0, padx=16, pady=(6, 14), sticky="ew")
        btn_bar.grid_columnconfigure(0, weight=1)

        self.note_lbl = ctk.CTkLabel(
            btn_bar,
            text="Taskbar minimize ready",
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color="#94A3B8",
        )
        self.note_lbl.grid(row=0, column=0, sticky="w", padx=(10, 6), pady=8)

        ctk.CTkButton(
            btn_bar,
            text="⬇ Minimize",
            width=92,
            height=34,
            fg_color="#1E3A8A",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._minimize_to_taskbar,
        ).grid(row=0, column=1, padx=(0, 5), pady=8)

        self.pause_btn = ctk.CTkButton(
            btn_bar,
            text="⏸ Pause",
            width=84,
            height=34,
            fg_color="#D97706",
            hover_color="#B45309",
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._toggle_pause_resume,
        )
        self.pause_btn.grid(row=0, column=2, padx=(0, 5), pady=8)

        self.hide_btn = ctk.CTkButton(
            btn_bar,
            text="Hide",
            width=56,
            height=34,
            fg_color="#334155",
            hover_color="#475569",
            text_color="#F8FAFC",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.hide_window,
        )
        self.hide_btn.grid(row=0, column=3, padx=(0, 5), pady=8)

        self.cancel_btn = ctk.CTkButton(
            btn_bar,
            text="✕ Stop",
            width=74,
            height=34,
            fg_color="#DC2626",
            hover_color="#B91C1C",
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.master_app.cancel_job(self.job_id),
        )
        self.cancel_btn.grid(row=0, column=4, padx=(0, 5), pady=8)

        self.perm_del_btn = ctk.CTkButton(
            btn_bar,
            text="🗑 Delete",
            width=84,
            height=34,
            fg_color="#7F1D1D",
            hover_color="#991B1B",
            text_color="#FECACA",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.master_app.delete_job_permanently(self.job_id),
        )
        self.perm_del_btn.grid(row=0, column=5, padx=(0, 10), pady=8)

        # Auto-measure on Windows 100%/125%/150% DPI so buttons NEVER clip!
        self.update_idletasks()
        fit_w = max(650, self.winfo_reqwidth() + 18)
        fit_h = max(476, self.winfo_reqheight() + 18)
        x = max(24, sw - fit_w - 28 - step)
        y = max(24, sh - fit_h - 76 - step)
        self.geometry(f"{fit_w}x{fit_h}+{x}+{y}")
        self.minsize(fit_w - 20, fit_h - 10)

        self.lift()
        self.attributes("-topmost", True)
        self.after(220, lambda: self.attributes("-topmost", False) if self.winfo_exists() else None)
        if os.name == "nt":
            self.after(40, self._enable_taskbar_presence)

    def _enable_taskbar_presence(self) -> None:
        """Give each download popup its own independent Windows Taskbar icon/entry."""
        if os.name != "nt" or not self.winfo_exists():
            return
        try:
            import ctypes
            GWL_EXSTYLE = -20
            GWLP_HWNDPARENT = -8
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            GA_ROOT = 2
            SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED
            user32 = ctypes.windll.user32
            hwnd = user32.GetAncestor(self.winfo_id(), GA_ROOT) or user32.GetParent(self.winfo_id()) or self.winfo_id()
            is_64 = sys.maxsize > 2**32
            get_long = user32.GetWindowLongPtrW if is_64 else user32.GetWindowLongW
            set_long = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
            ex = get_long(hwnd, GWL_EXSTYLE)
            ex = (ex | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
            set_long(hwnd, GWL_EXSTYLE, ex)
            set_long(hwnd, GWLP_HWNDPARENT, 0)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_FLAGS)
        except Exception:
            pass

    def _minimize_to_taskbar(self) -> None:
        try:
            if self.winfo_exists():
                self.attributes("-topmost", False)
                self.iconify()
        except Exception:
            pass

    def _toggle_pause_resume(self) -> None:
        self.master_app.toggle_pause_job(self.job_id)

    def _switch_tab(self, value: str) -> None:
        self.status_card.grid_forget()
        self.speed_card.grid_forget()
        self.options_card.grid_forget()
        if value == "Download status":
            self.status_card.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="nsew")
        elif value == "Speed Limiter":
            self.speed_card.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="nsew")
        else:
            self.options_card.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="nsew")

    def _sync_after_action(self) -> None:
        self.master_app.set_job_after_action(self.job_id, bool(self.show_actions_var.get()))

    def _open_file(self) -> None:
        if not open_file_native(self.file_path):
            self.master_app.open_save_folder()

    def _reveal_file(self) -> None:
        reveal_file_in_explorer(self.file_path, self.master_app.save_dir)

    def _toggle_location(self) -> None:
        self._location_visible = not self._location_visible
        if self._location_visible:
            path_txt = self.file_path or self.master_app.save_dir
            self.loc_entry.configure(state="normal")
            self.loc_entry.delete(0, tk.END)
            self.loc_entry.insert(0, path_txt)
            self.loc_entry.configure(state="readonly")
            self.loc_entry.grid(row=1, column=0, columnspan=4, pady=(6, 0), sticky="ew")
            try:
                self.clipboard_clear()
                self.clipboard_append(path_txt)
                self.note_lbl.configure(text="Path copied to clipboard!")
            except Exception:
                pass
            self.update_idletasks()
            self.geometry(f"{max(self.winfo_width(), self.winfo_reqwidth() + 16)}x{max(self.winfo_height(), self.winfo_reqheight() + 18)}")
        else:
            self.loc_entry.grid_forget()
            self.geometry(f"{max(600, self.winfo_width())}x476")

    def hide_window(self) -> None:
        if self.winfo_exists():
            self.withdraw()

    def update_from_job(self, snap: dict) -> None:
        if not self.winfo_exists():
            return
        status = snap["status"]
        pct = float(snap["progress"])
        total = snap["total_bytes"]
        done = snap["downloaded_bytes"]
        rem = snap["remaining_bytes"]
        speed = snap["speed_bps"]
        eta = snap["eta_seconds"]
        resumable = snap["resumable"]
        title = snap["title"]
        self.file_path = snap.get("file_path") or self.file_path

        self.title_lbl.configure(text=title[:68])
        self.bar.set(min(1.0, max(0.0, pct / 100.0)))

        total_str = format_bytes(total) if total > 0 else "Unknown / Streaming"
        done_str = f"{format_bytes(done)} ({pct:0.2f} %)" if done > 0 else f"0 KB ({pct:0.2f} %)"
        rem_str = format_bytes(rem) if total > 0 else "--"

        self.val_total.configure(text=total_str)
        self.val_done.configure(text=done_str)
        self.val_rem.configure(text=rem_str)
        self.val_resume.configure(
            text=f"{'Yes' if resumable else 'Limited'}  ·  {snap['engine']}"
        )

        if status == "queued":
            self.title(f"Queued — {title[:42]}")
            self.val_status.configure(text="Queued (waiting for slot...)", text_color="#60A5FA")
            self.val_speed.configure(text="-- KB/s")
            self.val_eta.configure(text="--:--")
            self.pause_btn.configure(text="⏸ Pause", state="normal", fg_color="#D97706", hover_color="#B45309")
        elif status == "connecting":
            self.title(f"Connecting — {title[:42]}")
            self.val_status.configure(text="Receiving data...", text_color="#60A5FA")
            self.val_speed.configure(text="-- KB/s")
            self.val_eta.configure(text="--:--")
            self.pause_btn.configure(text="⏸ Pause", state="normal", fg_color="#D97706", hover_color="#B45309")
        elif status == "downloading":
            self.title(f"{pct:0.1f}% — {title[:42]}")
            self.val_status.configure(text="Downloading", text_color="#4ADE80")
            self.val_speed.configure(text=format_speed(speed))
            self.val_eta.configure(text=format_eta(eta))
            self.pause_btn.configure(text="⏸ Pause", state="normal", fg_color="#D97706", hover_color="#B45309")
        elif status == "merging":
            self.title(f"99% — {title[:42]}")
            self.val_status.configure(text="Merging HD video + audio (FFmpeg)...", text_color="#FBBF24")
            self.val_speed.configure(text="Processing...")
            self.val_eta.configure(text="Few seconds")
            self.pause_btn.configure(state="disabled")
        elif status == "paused":
            self.title(f"Paused ({pct:0.1f}%) — {title[:36]}")
            self.val_status.configure(text="Paused (partial file saved)", text_color="#FBBF24")
            self.val_speed.configure(text="0 KB/s (Paused)")
            self.val_eta.configure(text="--:--")
            self.pause_btn.configure(text="▶ Resume", state="normal", fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER)
            self.cancel_btn.configure(text="✕ Cancel", fg_color="#DC2626", hover_color="#B91C1C")
        elif status == "completed":
            self.bar.set(1.0)
            self.title(f"Complete — {title[:42]}")
            warn = snap.get("warning") or ""
            st_txt = f"Download complete ({warn})" if warn else "Download complete"
            self.val_status.configure(text=st_txt, text_color="#4ADE80")
            self.val_done.configure(text=f"{format_bytes(total or done)} (100.00 %)")
            self.val_rem.configure(text="0 Bytes")
            self.val_speed.configure(text="Completed")
            self.val_eta.configure(text="00:00")
            self.pause_btn.configure(state="disabled")
            self.cancel_btn.configure(text="Close", fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, command=self.hide_window)
            self.hide_btn.grid_remove()
            if self.show_actions_var.get():
                self.complete_frame.grid(row=3, column=0, padx=16, pady=(6, 4), sticky="ew")
                self.note_lbl.configure(text="Ready! Open File or Open Folder.")
                self.update_idletasks()
                fit_w = max(self.winfo_width(), self.winfo_reqwidth() + 16)
                fit_h = max(self.winfo_height(), self.winfo_reqheight() + 18)
                self.geometry(f"{fit_w}x{fit_h}")
            else:
                self.complete_frame.grid_forget()
                self.note_lbl.configure(text="Done! File saved cleanly (no auto-popup).")
        elif status == "cancelled":
            self.title(f"Cancelled — {title[:42]}")
            self.val_status.configure(text="Cancelled", text_color="#F87171")
            self.val_speed.configure(text="0 KB/s")
            self.val_eta.configure(text="--:--")
            self.pause_btn.configure(state="disabled")
            self.cancel_btn.configure(text="Close", fg_color="#475569", hover_color="#64748B", command=self.hide_window)
        elif status == "error":
            self.title(f"Error — {title[:42]}")
            err_msg = snap.get("error") or "Download failed"
            self.val_status.configure(text=f"Error: {err_msg[:62]}", text_color="#F87171")
            self.val_speed.configure(text="0 KB/s")
            self.val_eta.configure(text="--:--")
            self.pause_btn.configure(text="↻ Retry", state="normal", fg_color="#2563EB", hover_color="#1D4ED8")
            self.cancel_btn.configure(text="Close", fg_color="#475569", hover_color="#64748B", command=self.hide_window)


def start_chrome_bridge(app: "VideoDownloaderApp") -> ReusableHTTPServer | None:
    """Start a localhost-only HTTP server so the Chrome extension can probe, download & control jobs."""

    class BridgeHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-ClipDesk-Client")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if code != 204:
                self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self._send_json(204, {})

        def do_GET(self) -> None:
            if self.path == "/health":
                snaps = app.get_jobs_snapshot()
                active = sum(1 for j in snaps if j["status"] in ("queued", "connecting", "downloading", "merging"))
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "version": "3.5",
                        "app": APP_TITLE,
                        "tray": HAS_TRAY,
                        "ffmpeg": bool(app.ffmpeg_path),
                        "ffprobe": bool(app.ffprobe_path),
                        "aria2": bool(app.aria2_path),
                        "formats": list(FORMAT_MAP.keys()),
                        "active": active,
                        "queued": active,
                        "busy": active > 0,
                    },
                )
            elif self.path == "/jobs":
                self._send_json(200, {"ok": True, "jobs": app.get_jobs_snapshot()})
            elif self.path == "/show":
                app.show_window()
                self._send_json(200, {"ok": True})
            else:
                self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:
            if self.path == "/show":
                app.show_window()
                self._send_json(200, {"ok": True})
                return

            if self.path == "/open-folder":
                app.after(0, app.open_save_folder)
                self._send_json(200, {"ok": True})
                return

            if self.headers.get("X-ClipDesk-Client") != "chrome-extension":
                self._send_json(403, {"ok": False, "error": "Missing client header"})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 16384:
                    raise ValueError("Invalid payload size")
                raw = self.rfile.read(length)
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                self._send_json(400, {"ok": False, "error": "Invalid JSON"})
                return

            if self.path == "/probe":
                url = str(data.get("url") or "").strip()
                if not is_valid_http_url(url):
                    self._send_json(400, {"ok": False, "error": "Invalid URL"})
                    return
                res = probe_video_formats(url, app.ffmpeg_path)
                self._send_json(200, res)
                return

            if self.path == "/cancel":
                job_id = str(data.get("job_id") or "").strip()
                ok = app.cancel_job(job_id)
                self._send_json(200, {"ok": ok, "job_id": job_id})
                return

            if self.path == "/open-file":
                job_id = str(data.get("job_id") or "").strip()
                ok = app.open_job_file(job_id)
                self._send_json(200, {"ok": ok, "job_id": job_id})
                return

            if self.path == "/reveal-file":
                job_id = str(data.get("job_id") or "").strip()
                ok = app.reveal_job_file(job_id)
                self._send_json(200, {"ok": ok, "job_id": job_id})
                return

            if self.path == "/set-after-action":
                job_id = str(data.get("job_id") or "").strip()
                show_opts = bool(data.get("show_actions", True))
                ok = app.set_job_after_action(job_id, show_opts)
                self._send_json(200, {"ok": ok, "job_id": job_id, "show_actions": show_opts})
                return

            if self.path == "/download-file":
                url = str(data.get("url") or "").strip()
                filename = str(data.get("filename") or "").strip()
                referer = str(data.get("referer") or "").strip()
                show_actions = bool(data.get("show_actions", True))
                if not is_valid_http_url(url):
                    self._send_json(400, {"ok": False, "error": "Invalid URL"})
                    return
                job_id = app.enqueue_direct_file_from_chrome(url, filename, referer, show_actions)
                self._send_json(200, {"ok": True, "job_id": job_id, "started": True, "direct": True})
                return

            if self.path != "/download":
                self._send_json(404, {"ok": False, "error": "Not found"})
                return

            url = str(data.get("url") or "").strip()
            fmt_label = str(data.get("format") or DEFAULT_FORMAT_LABEL).strip()
            title_hint = str(data.get("title") or "").strip()[:110]
            show_actions = bool(data.get("show_actions", True))

            if not is_valid_http_url(url):
                self._send_json(400, {"ok": False, "error": "Invalid URL"})
                return

            resolved_label, _ = resolve_format_cfg(fmt_label)
            job_id = app.enqueue_from_chrome(url, resolved_label, title_hint, show_actions)
            self._send_json(
                200,
                {"ok": True, "job_id": job_id, "queued": True, "started": True, "format": resolved_label},
            )

        def log_message(self, format: str, *args) -> None:
            return

    try:
        server = ReusableHTTPServer((BRIDGE_HOST, BRIDGE_PORT), BridgeHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server
    except OSError:
        return None


def try_wake_existing_instance() -> bool:
    """If ClipDesk is already running in the tray, just show its window instead of opening a duplicate."""
    try:
        req = urllib.request.Request(f"http://{BRIDGE_HOST}:{BRIDGE_PORT}/show", method="GET")
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False



# =========================================================================
# PRO FEATURES MODULE (v3.2 Pro Roadmap)
# Clipboard Auto-Monitor, Batch/Playlist Queue, Drag & Drop, Scheduler,
# Built-in FFmpeg Format Converter, Smart File Organizer, One-Click Updater
# =========================================================================
MEDIA_HOST_PATTERNS = (
    ("YouTube", ("youtube.com", "youtu.be", "music.youtube.com")),
    ("TikTok", ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com")),
    ("Instagram", ("instagram.com", "instagr.am")),
    ("Facebook", ("facebook.com", "fb.watch", "m.facebook.com")),
    ("X / Twitter", ("twitter.com", "x.com")),
    ("Vimeo", ("vimeo.com",)),
    ("Reddit", ("reddit.com", "v.redd.it")),
    ("Dailymotion", ("dailymotion.com", "dai.ly")),
    ("Twitch", ("twitch.tv", "clips.twitch.tv")),
    ("SoundCloud", ("soundcloud.com",)),
    ("Pinterest", ("pinterest.com", "pin.it")),
    ("Kick", ("kick.com",)),
    ("LinkedIn", ("linkedin.com",)),
    ("Rumble", ("rumble.com",)),
    ("Bilibili", ("bilibili.com",)),
)

CONVERTER_MEDIA_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".m4v", ".ts", ".wmv",
    ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma",
}


def detect_platform_name(url: str) -> str:
    try:
        host = (urlparse(url).netloc or "").lower()
    except Exception:
        return ""
    if host.startswith("www."):
        host = host[4:]
    for name, domains in MEDIA_HOST_PATTERNS:
        for d in domains:
            if host == d or host.endswith("." + d):
                return name
    return ""


def is_supported_media_url(text: str) -> bool:
    s = (text or "").strip()
    if not s or "\n" in s or " " in s or len(s) > 1500:
        return False
    if not is_valid_http_url(s):
        return False
    if detect_platform_name(s):
        low = s.lower()
        # Ignore bare homepages like https://www.youtube.com/
        parsed = urlparse(low)
        path = (parsed.path or "").strip("/")
        if not path and not parsed.query:
            return False
        return True
    return is_direct_download_url(s)


def extract_urls_from_text(blob: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for m in re.findall(r"https?://[^\s<>'\"\\)]+", blob or ""):
        u = m.rstrip(".,;:!?")
        if is_valid_http_url(u) and u not in seen:
            seen.add(u)
            found.append(u)
    return found


def parse_internet_shortcut(path: str) -> str:
    """Extract URL from Windows .url or macOS .webloc shortcut dropped from browser."""
    try:
        raw = Path(path).read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""
    m = re.search(r"^\s*URL\s*=\s*(https?://\S+)", raw, re.IGNORECASE | re.MULTILINE)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"<string>(https?://[^<]+)</string>", raw, re.IGNORECASE)
    return m2.group(1).strip() if m2 else ""


def resolve_smart_save_dir(
    base_dir: str,
    url: str,
    fmt_cfg: dict,
    direct_mode: bool,
    allow_playlist: bool,
    enabled: bool,
) -> str:
    """Smart File Organizer: auto-sort downloads into Music, Shorts_Reels, Playlists, Files, Videos."""
    if not enabled:
        os.makedirs(base_dir, exist_ok=True)
        return base_dir
    low = (url or "").lower()
    if direct_mode:
        sub = "Files"
    elif fmt_cfg.get("audio"):
        sub = "Music"
    elif (
        "/shorts/" in low
        or "/reel/" in low
        or "/reels/" in low
        or "tiktok.com" in low
    ):
        sub = "Shorts_Reels"
    elif allow_playlist and ("list=" in low or "/playlist" in low or "/@" in low or "/channel/" in low):
        sub = "Playlists"
    else:
        sub = "Videos"
    target = os.path.join(base_dir, sub)
    os.makedirs(target, exist_ok=True)
    return target


def load_support_contact() -> tuple[str, str]:
    """Read optional support_config.txt next to exe/main.py for WhatsApp/Telegram renewal link."""
    wa = SUPPORT_WHATSAPP_NUMBER.strip()
    tg = SUPPORT_TELEGRAM_URL.strip()
    for base in (_app_base_dir(), Path(os.environ.get("LOCALAPPDATA", ".")) / "ClipDeskDownloader"):
        cfg = base / "support_config.txt"
        if cfg.is_file():
            try:
                for line in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k, v = k.strip().upper(), v.strip()
                    if k == "WHATSAPP" and v:
                        wa = re.sub(r"[^\d]", "", v)
                    elif k == "TELEGRAM" and v:
                        tg = v
            except Exception:
                pass
            break
    return wa, tg


def get_updated_ytdlp_exe() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "ClipDeskDownloader" / "bin"
    return base / "yt-dlp.exe"


def get_ytdlp_version_str() -> str:
    try:
        return str(getattr(yt_dlp, "version", None).__version__)
    except Exception:
        return "unknown"


def update_ytdlp_engine_worker(on_log, on_done) -> None:
    """One-Click Engine Updater: upgrades yt-dlp via pip (script mode) OR latest yt-dlp.exe (frozen EXE)."""
    try:
        is_frozen = bool(getattr(sys, "frozen", False))
        cur_ver = get_ytdlp_version_str()
        on_log(f"Current embedded yt-dlp version: {cur_ver}")

        if not is_frozen:
            on_log("Updating yt-dlp engine via pip (internet required)...")
            cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"]
            kwargs: dict = {
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "timeout": 180,
            }
            if os.name == "nt":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            proc = subprocess.run(cmd, **kwargs)
            out = (proc.stdout or "").strip()
            if out:
                for ln in out.splitlines()[-6:]:
                    on_log(ln)
            if proc.returncode == 0:
                on_log("SUCCESS! yt-dlp upgraded. Restart ClipDesk to apply new module.")
                on_done(True, "yt-dlp updated successfully! Restart app to activate.")
                return
            on_log("pip upgrade failed; trying standalone yt-dlp.exe fallback...")

        # Frozen EXE or pip fallback: download official latest yt-dlp.exe
        exe_path = get_updated_ytdlp_exe()
        exe_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = exe_path.with_suffix(".tmp")
        url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
        on_log(f"Downloading latest yt-dlp.exe from GitHub...")
        req = urllib.request.Request(url, headers={"User-Agent": "ClipDesk-Updater/3.2"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(tmp_path, "wb") as fh:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            last_pct = -1
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if total > 0:
                    pct = int(done * 100 / total)
                    if pct // 20 != last_pct // 20:
                        last_pct = pct
                        on_log(f"Downloaded {pct}% ({format_bytes(done)} / {format_bytes(total)})")
        if tmp_path.stat().st_size < 1_000_000:
            raise RuntimeError("Downloaded binary looks incomplete.")
        os.replace(tmp_path, exe_path)
        ver_out = "latest"
        try:
            kw = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "text": True, "timeout": 20}
            if os.name == "nt":
                kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            r = subprocess.run([str(exe_path), "--version"], **kw)
            if r.returncode == 0 and r.stdout.strip():
                ver_out = r.stdout.strip().splitlines()[0]
        except Exception:
            pass
        on_log(f"SUCCESS! Latest yt-dlp.exe ({ver_out}) saved to {exe_path}")
        on_done(True, f"Engine updated to yt-dlp {ver_out}!")
    except Exception as exc:
        on_log(f"ERROR: {exc}")
        on_done(False, f"Update failed: {exc}")


def convert_media_with_ffmpeg(
    ffmpeg_path: str,
    src_path: str,
    target_fmt: str,
    bitrate: str = "192k",
    out_dir: str | None = None,
) -> tuple[bool, str]:
    """Convert video/audio to MP3, WAV, M4A, MP4, MKV, or WEBM using bundled FFmpeg."""
    if not ffmpeg_path or not os.path.exists(ffmpeg_path):
        return False, "FFmpeg binary not found."
    if not src_path or not os.path.isfile(src_path):
        return False, f"File not found: {src_path}"

    ext = target_fmt.lower().strip(".")
    dest_dir = out_dir or os.path.dirname(src_path) or "."
    os.makedirs(dest_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src_path))[0]
    out_path = make_unique_path(dest_dir, f"{stem}.{ext}")

    cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-i", src_path]
    if ext == "mp3":
        cmd += ["-vn", "-c:a", "libmp3lame", "-b:a", bitrate, out_path]
    elif ext == "wav":
        cmd += ["-vn", "-c:a", "pcm_s16le", out_path]
    elif ext == "m4a":
        cmd += ["-vn", "-c:a", "aac", "-b:a", bitrate, out_path]
    elif ext == "mp4":
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "23", "-c:a", "aac", "-b:a", bitrate, "-movflags", "+faststart", out_path]
    elif ext == "mkv":
        cmd += ["-c:v", "copy", "-c:a", "copy", out_path]
    elif ext == "webm":
        cmd += ["-c:v", "libvpx", "-b:v", "2M", "-c:a", "libvorbis", "-b:a", bitrate, out_path]
    else:
        return False, f"Unsupported format: {target_fmt}"

    kw: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        proc = subprocess.run(cmd, **kw)
        if proc.returncode != 0 and ext == "mkv":
            # Re-encode fallback if stream copy rejected codec
            cmd_re = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-i", src_path, "-c:v", "libx264", "-preset", "fast", "-c:a", "aac", "-b:a", bitrate, out_path]
            proc = subprocess.run(cmd_re, **kw)
        if proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            return True, out_path
        err = (proc.stderr or "").strip() or f"FFmpeg exit code {proc.returncode}"
        return False, err[:240]
    except Exception as exc:
        return False, str(exc)[:240]


def install_windows_drop_handler(root_widget: tk.Misc, on_paths_dropped) -> bool:
    """Zero-dependency native Windows Drag & Drop handler (supports .url, .txt, and media files)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        WM_DROPFILES = 0x0233
        GWL_WNDPROC = -4
        is_64 = sys.maxsize > 2**32
        LONG_PTR = ctypes.c_longlong if is_64 else ctypes.c_long

        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        WNDPROC = ctypes.WINFUNCTYPE(LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        if is_64:
            SetWindowLongPtr = user32.SetWindowLongPtrW
            SetWindowLongPtr.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
            SetWindowLongPtr.restype = LONG_PTR
        else:
            SetWindowLongPtr = user32.SetWindowLongW
            SetWindowLongPtr.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
            SetWindowLongPtr.restype = LONG_PTR

        CallWindowProc = user32.CallWindowProcW
        CallWindowProc.argtypes = [LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        CallWindowProc.restype = LONG_PTR

        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragFinish.argtypes = [wintypes.HANDLE]

        root_widget.update_idletasks()
        hwnd = user32.GetParent(root_widget.winfo_id()) or root_widget.winfo_id()
        shell32.DragAcceptFiles(hwnd, True)

        prev_proc_holder = [0]

        def _wnd_proc(h, msg, wparam, lparam):
            if msg == WM_DROPFILES:
                try:
                    hdrop = wintypes.HANDLE(wparam)
                    count = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                    paths: list[str] = []
                    for i in range(count):
                        length = shell32.DragQueryFileW(hdrop, i, None, 0) + 1
                        buf = ctypes.create_unicode_buffer(length)
                        shell32.DragQueryFileW(hdrop, i, buf, length)
                        if buf.value:
                            paths.append(buf.value)
                    shell32.DragFinish(hdrop)
                    if paths:
                        root_widget.after(0, lambda p=paths: on_paths_dropped(p))
                except Exception:
                    pass
                return 0
            return CallWindowProc(prev_proc_holder[0], h, msg, wparam, lparam)

        cb = WNDPROC(_wnd_proc)
        prev = SetWindowLongPtr(hwnd, GWL_WNDPROC, ctypes.cast(cb, ctypes.c_void_p).value)
        prev_proc_holder[0] = prev
        # Prevent garbage collection of callback
        root_widget._win_drop_cb_ref = cb  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


class ClipboardPopupWindow(ctk.CTkToplevel):
    """IDM-style floating bottom-right toast popup when user copies a video link."""

    def __init__(self, app: "VideoDownloaderApp", url: str, platform_name: str) -> None:
        super().__init__(app)
        self.app = app
        self.url = url
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color="#0F172A")

        w, h = 390, 148
        try:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            self.geometry(f"{w}x{h}+{sw - w - 20}+{sh - h - 64}")
        except Exception:
            self.geometry(f"{w}x{h}")

        box = ctk.CTkFrame(self, fg_color="#111827", border_width=2, border_color="#F59E0B", corner_radius=12)
        box.pack(fill="both", expand=True)

        top = ctk.CTkFrame(box, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
        badge = f"{platform_name} Link Detected" if platform_name else "Video Link Detected"
        ctk.CTkLabel(
            top,
            text=f"Download this video? · {badge}",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#FBBF24",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(
            top, text="✕", width=24, height=22, fg_color="transparent",
            hover_color="#374151", text_color="#9CA3AF", command=self._dismiss,
        ).pack(side="right")

        short_u = url if len(url) <= 56 else url[:53] + "..."
        ctk.CTkLabel(
            box, text=short_u, font=ctk.CTkFont(family="Consolas", size=10),
            text_color="#D1D5DB", anchor="w",
        ).pack(fill="x", padx=12, pady=(0, 8))

        ctrl = ctk.CTkFrame(box, fg_color="transparent")
        ctrl.pack(fill="x", padx=12, pady=(0, 10))
        self.fmt_var = ctk.StringVar(value=DEFAULT_FORMAT_LABEL)
        ctk.CTkOptionMenu(
            ctrl,
            variable=self.fmt_var,
            width=152,
            height=30,
            font=ctk.CTkFont(size=10),
            values=[
                "Full HD 1080p (MP4)",
                "High Quality 720p (MP4)",
                "Available Best Quality (MP4)",
                "MP3 Audio — High Quality (320k)",
                "MP3 Audio — Low Quality (128k)",
            ],
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            ctrl, text="Download", width=88, height=30, fg_color=IDM_GREEN,
            hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._download_now,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            ctrl, text="Schedule", width=72, height=30, fg_color="#1E3A8A",
            hover_color="#1D4ED8", font=ctk.CTkFont(size=11, weight="bold"),
            command=self._schedule_later,
        ).pack(side="left")

        ctk.CTkLabel(
            box, text="ClipDesk Auto-Monitor (auto-closes in 18s)",
            font=ctk.CTkFont(size=9), text_color="#6B7280", anchor="w",
        ).pack(fill="x", padx=12, pady=(0, 6))

        self._after_id = self.after(18000, self._dismiss)

    def _download_now(self) -> None:
        self._cancel_timer()
        fmt = self.fmt_var.get()
        self.destroy()
        self.app._spawn_download_job(url=self.url, fmt_label=fmt, source="clipboard")
        self.app.log_history(f"CLIPBOARD AUTO — Started {self.url[:65]}")

    def _schedule_later(self) -> None:
        self._cancel_timer()
        u = self.url
        fmt = self.fmt_var.get()
        self.destroy()
        self.app.open_scheduler_window(prefill_urls=[u], prefill_fmt=fmt)

    def _cancel_timer(self) -> None:
        try:
            if self._after_id:
                self.after_cancel(self._after_id)
                self._after_id = None
        except Exception:
            pass

    def _dismiss(self) -> None:
        self._cancel_timer()
        try:
            if self.winfo_exists():
                self.destroy()
        except Exception:
            pass


class BatchQueueWindow(ctk.CTkToplevel):
    """Batch / Playlist & Channel multi-URL downloader queue window."""

    def __init__(self, app: "VideoDownloaderApp", initial_urls: list[str] | None = None) -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Batch / Playlist & Channel Downloader")
        self.geometry("680x500")
        self.minsize(560, 420)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self,
            text="Batch / Playlist & Channel Downloader",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=18, pady=(14, 2), sticky="ew")

        ctk.CTkLabel(
            self,
            text="Ek sath 10–50 links, poori YouTube Playlist, ya TikTok/Channel URLs paste karein (ek link per line):",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=("gray40", "#9CA3AF"),
            anchor="w",
        ).grid(row=1, column=0, padx=18, pady=(0, 8), sticky="ew")

        self.textbox = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=11))
        self.textbox.grid(row=2, column=0, padx=18, pady=(0, 10), sticky="nsew")
        self.textbox.bind("<KeyRelease>", lambda _e: self._update_count())

        if initial_urls:
            self.textbox.insert("1.0", "\n".join(initial_urls) + "\n")

        tool_row = ctk.CTkFrame(self, fg_color="transparent")
        tool_row.grid(row=3, column=0, padx=18, pady=(0, 10), sticky="ew")

        ctk.CTkButton(tool_row, text="Load .TXT File", width=110, height=30, command=self._import_txt).pack(side="left", padx=(0, 6))
        ctk.CTkButton(tool_row, text="Paste Clipboard", width=116, height=30, fg_color="#334155", hover_color="#475569", command=self._paste_more).pack(side="left", padx=(0, 6))
        ctk.CTkButton(tool_row, text="Clear", width=66, height=30, fg_color="transparent", border_width=1, border_color="#475569", command=self._clear).pack(side="left")

        self.count_label = ctk.CTkLabel(tool_row, text="0 valid URLs detected", font=ctk.CTkFont(size=11, weight="bold"), text_color="#38BDF8")
        self.count_label.pack(side="right")

        opt_row = ctk.CTkFrame(self, fg_color=("#e5e7eb", "#1F2937"), corner_radius=8)
        opt_row.grid(row=4, column=0, padx=18, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(opt_row, text="Format:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(12, 6), pady=10)
        self.fmt_var = ctk.StringVar(value=DEFAULT_FORMAT_LABEL)
        ctk.CTkOptionMenu(
            opt_row,
            variable=self.fmt_var,
            width=220,
            values=[
                "Full HD 1080p (MP4)",
                "High Quality 720p (MP4)",
                "Available Best Quality (MP4)",
                "Medium Quality 480p (MP4)",
                "Low Quality 360p (MP4)",
                "MP3 Audio — High Quality (320k)",
                "MP3 Audio — Low Quality (128k)",
            ],
        ).pack(side="left", padx=(0, 14), pady=10)

        self.playlist_full_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(opt_row, text="Expand Full Playlists / Profiles", variable=self.playlist_full_var, fg_color=ACCENT_COLOR).pack(side="left", padx=6, pady=10)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=5, column=0, padx=18, pady=(0, 16), sticky="ew")
        btn_row.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            btn_row, text="Start All Downloads Now", height=40, fg_color=IDM_GREEN,
            hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._start_all,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Send to Night Scheduler", width=185, height=40,
            fg_color="#1D4ED8", hover_color="#1E40AF", font=ctk.CTkFont(size=12, weight="bold"),
            command=self._send_to_scheduler,
        ).grid(row=0, column=1)

        self._update_count()

    def append_urls(self, urls: list[str]) -> None:
        if urls:
            self.textbox.insert("end", "\n".join(urls) + "\n")
            self._update_count()

    def _get_urls(self) -> list[str]:
        return extract_urls_from_text(self.textbox.get("1.0", "end"))

    def _update_count(self) -> None:
        n = len(self._get_urls())
        self.count_label.configure(text=f"{n} valid URL{'s' if n != 1 else ''} detected")

    def _import_txt(self) -> None:
        fp = filedialog.askopenfilename(title="Select Links TXT File", filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")])
        if not fp:
            return
        try:
            urls = extract_urls_from_text(Path(fp).read_text(encoding="utf-8", errors="ignore"))
            if urls:
                self.append_urls(urls)
            else:
                messagebox.showinfo(APP_TITLE, "Is file mein koi valid HTTP/HTTPS link nahi mila.")
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))

    def _paste_more(self) -> None:
        try:
            txt = self.clipboard_get()
            urls = extract_urls_from_text(txt)
            self.textbox.insert("end", ("\n".join(urls) if urls else txt.strip()) + "\n")
            self._update_count()
        except Exception:
            pass

    def _clear(self) -> None:
        self.textbox.delete("1.0", "end")
        self._update_count()

    def _start_all(self) -> None:
        urls = self._get_urls()
        if not urls:
            messagebox.showwarning(APP_TITLE, "Kam az kam 1 valid video/playlist URL paste karein.")
            return
        if self.playlist_full_var.get():
            self.app.playlist_var.set(True)
        fmt = self.fmt_var.get()
        for u in urls:
            self.app._spawn_download_job(url=u, fmt_label=fmt, source="batch")
        self.app.log_history(f"BATCH QUEUE — Added {len(urls)} URL(s) ({fmt})")
        self.destroy()

    def _send_to_scheduler(self) -> None:
        urls = self._get_urls()
        if not urls:
            messagebox.showwarning(APP_TITLE, "Pehle valid URLs paste karein.")
            return
        fmt = self.fmt_var.get()
        self.destroy()
        self.app.open_scheduler_window(prefill_urls=urls, prefill_fmt=fmt)


class FormatConverterWindow(ctk.CTkToplevel):
    """Built-in Offline FFmpeg Format Converter & Audio Extractor (MP3, WAV, M4A, MP4, MKV, WEBM)."""

    def __init__(self, app: "VideoDownloaderApp", initial_files: list[str] | None = None) -> None:
        super().__init__(app)
        self.app = app
        self.files: list[str] = []
        self.out_dir = os.path.join(app.save_dir, "Converted")
        self.title(f"{APP_TITLE} — Built-in Format Converter & Audio Extractor")
        self.geometry("650x470")
        self.minsize(540, 400)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Format Converter & Audio Extractor (Offline FFmpeg)",
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w",
        ).grid(row=0, column=0, padx=18, pady=(14, 2), sticky="ew")

        ctk.CTkLabel(
            self, text="Video ya Audio files select/drop karein aur MP3, WAV, M4A, MP4, MKV ya WEBM mein convert karein:",
            font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w",
        ).grid(row=1, column=0, padx=18, pady=(0, 8), sticky="ew")

        self.list_box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=11), state="disabled")
        self.list_box.grid(row=2, column=0, padx=18, pady=(0, 10), sticky="nsew")

        pick_row = ctk.CTkFrame(self, fg_color="transparent")
        pick_row.grid(row=3, column=0, padx=18, pady=(0, 10), sticky="ew")
        ctk.CTkButton(pick_row, text="+ Add Video / Audio Files", width=175, height=32, command=self._add_files).pack(side="left", padx=(0, 8))
        ctk.CTkButton(pick_row, text="Clear List", width=86, height=32, fg_color="#334155", hover_color="#475569", command=self._clear_files).pack(side="left", padx=(0, 8))
        ctk.CTkButton(pick_row, text="Open Converted Folder", width=156, height=32, fg_color="transparent", border_width=1, border_color="#475569", command=self._open_out).pack(side="right")

        cfg_row = ctk.CTkFrame(self, fg_color=("#e5e7eb", "#1F2937"), corner_radius=8)
        cfg_row.grid(row=4, column=0, padx=18, pady=(0, 10), sticky="ew")
        ctk.CTkLabel(cfg_row, text="Convert To:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(12, 6), pady=10)
        self.target_var = ctk.StringVar(value="MP3")
        ctk.CTkOptionMenu(cfg_row, variable=self.target_var, width=110, values=["MP3", "WAV", "M4A", "MP4", "MKV", "WEBM"]).pack(side="left", padx=(0, 16), pady=10)

        ctk.CTkLabel(cfg_row, text="Audio Bitrate:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6), pady=10)
        self.bitrate_var = ctk.StringVar(value="192k")
        ctk.CTkOptionMenu(cfg_row, variable=self.bitrate_var, width=96, values=["128k", "192k", "256k", "320k"]).pack(side="left", pady=10)

        self.progress = ctk.CTkProgressBar(self, height=10, progress_color=IDM_GREEN)
        self.progress.grid(row=5, column=0, padx=18, pady=(0, 4), sticky="ew")
        self.progress.set(0.0)

        self.status_lbl = ctk.CTkLabel(self, text="Ready — No files selected.", font=ctk.CTkFont(size=11), anchor="w", text_color="#9CA3AF")
        self.status_lbl.grid(row=6, column=0, padx=18, pady=(0, 8), sticky="ew")

        self.start_btn = ctk.CTkButton(
            self, text="Convert Now", height=40, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"), command=self._start_convert,
        )
        self.start_btn.grid(row=7, column=0, padx=18, pady=(0, 14), sticky="ew")

        if initial_files:
            self.add_paths(initial_files)

    def add_paths(self, paths: list[str]) -> None:
        for p in paths:
            if p and os.path.isfile(p) and p not in self.files:
                self.files.append(p)
        self._render_list()

    def _add_files(self) -> None:
        chosen = filedialog.askopenfilenames(
            title="Select Media Files",
            filetypes=[("Media Files", "*.mp4 *.mkv *.webm *.mov *.avi *.flv *.mp3 *.wav *.m4a *.aac *.ogg *.opus *.flac"), ("All Files", "*.*")],
        )
        if chosen:
            self.add_paths(list(chosen))

    def _clear_files(self) -> None:
        self.files.clear()
        self._render_list()

    def _render_list(self) -> None:
        self.list_box.configure(state="normal")
        self.list_box.delete("1.0", "end")
        for i, fp in enumerate(self.files, 1):
            try:
                sz = format_bytes(os.path.getsize(fp))
            except Exception:
                sz = "?"
            self.list_box.insert("end", f"{i}. {os.path.basename(fp)}  ({sz})\n   {fp}\n")
        self.list_box.configure(state="disabled")
        self.status_lbl.configure(text=f"{len(self.files)} file(s) queued for conversion -> {self.out_dir}")

    def _open_out(self) -> None:
        os.makedirs(self.out_dir, exist_ok=True)
        reveal_file_in_explorer(self.out_dir, self.out_dir)

    def _start_convert(self) -> None:
        if not self.app.ffmpeg_path:
            messagebox.showerror(APP_TITLE, "FFmpeg missing! Please reinstall/run install_and_run.bat.")
            return
        if not self.files:
            messagebox.showwarning(APP_TITLE, "Pehle kam az kam 1 video ya audio file add karein.")
            return
        fmt = self.target_var.get()
        br = self.bitrate_var.get()
        batch = list(self.files)
        self.start_btn.configure(state="disabled", text="Converting...")
        self.progress.set(0.05)

        def _worker() -> None:
            ok_cnt = 0
            total = len(batch)
            for idx, fp in enumerate(batch, 1):
                if not self.winfo_exists():
                    return
                name = os.path.basename(fp)
                self.after(0, lambda i=idx, n=name: self.status_lbl.configure(text=f"Converting ({i}/{total}): {n} -> {fmt}..."))
                ok, res = convert_media_with_ffmpeg(self.app.ffmpeg_path, fp, fmt, br, self.out_dir)
                if ok:
                    ok_cnt += 1
                    self.app.after(0, lambda r=res: self.app.log_history(f"CONVERTED ({fmt}) — {os.path.basename(r)}"))
                else:
                    self.app.after(0, lambda n=name, e=res: self.app.log_history(f"CONVERT ERR ({n}) — {e}"))
                frac = idx / float(max(1, total))
                self.after(0, lambda f=frac: self.progress.set(f))

            def _done() -> None:
                if not self.winfo_exists():
                    return
                self.start_btn.configure(state="normal", text="Convert Now")
                self.status_lbl.configure(text=f"Finished! {ok_cnt}/{total} file(s) saved in: {self.out_dir}")
                messagebox.showinfo(APP_TITLE, f"Conversion Complete!\n{ok_cnt} / {total} file(s) saved in:\n{self.out_dir}")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()


class SchedulerWindow(ctk.CTkToplevel):
    """Night-time Download Scheduler with exact HH:MM clock OR delay timer + optional PC shutdown."""

    def __init__(self, app: "VideoDownloaderApp", prefill_urls: list[str] | None = None, prefill_fmt: str = DEFAULT_FORMAT_LABEL) -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Download Scheduler")
        self.geometry("640x480")
        self.minsize(540, 400)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            self, text="Night-Time Download Scheduler",
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w",
        ).grid(row=0, column=0, padx=18, pady=(14, 2), sticky="ew")

        ctk.CTkLabel(
            self, text="Timer set karein — ClipDesk system tray mein rehte hue exact time par downloads start kar dega.",
            font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w",
        ).grid(row=1, column=0, padx=18, pady=(0, 8), sticky="ew")

        self.url_box = ctk.CTkTextbox(self, height=92, font=ctk.CTkFont(family="Consolas", size=11))
        self.url_box.grid(row=2, column=0, padx=18, pady=(0, 8), sticky="ew")
        if prefill_urls:
            self.url_box.insert("1.0", "\n".join(prefill_urls) + "\n")

        row = ctk.CTkFrame(self, fg_color=("#e5e7eb", "#1F2937"), corner_radius=8)
        row.grid(row=3, column=0, padx=18, pady=(0, 10), sticky="ew")

        self.mode_var = ctk.StringVar(value="delay")
        ctk.CTkRadioButton(row, text="Start in (mins):", variable=self.mode_var, value="delay", width=115).pack(side="left", padx=(10, 4), pady=10)
        self.delay_entry = ctk.CTkEntry(row, width=56, placeholder_text="60")
        self.delay_entry.insert(0, "60")
        self.delay_entry.pack(side="left", padx=(0, 12), pady=10)

        ctk.CTkRadioButton(row, text="At time (HH:MM 24h):", variable=self.mode_var, value="clock", width=140).pack(side="left", padx=(0, 4), pady=10)
        self.clock_entry = ctk.CTkEntry(row, width=68, placeholder_text="02:00")
        self.clock_entry.insert(0, "02:00")
        self.clock_entry.pack(side="left", padx=(0, 10), pady=10)

        self.fmt_var = ctk.StringVar(value=prefill_fmt or DEFAULT_FORMAT_LABEL)
        ctk.CTkButton(row, text="+ Schedule", width=96, height=30, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, command=self._add_scheduled).pack(side="right", padx=10, pady=10)

        self.queue_text = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=11), state="disabled")
        self.queue_text.grid(row=4, column=0, padx=18, pady=(0, 10), sticky="nsew")

        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.grid(row=5, column=0, padx=18, pady=(0, 14), sticky="ew")
        ctk.CTkCheckBox(
            bot, text="Auto-Shutdown PC after scheduled downloads finish (60s warning)",
            variable=self.app.shutdown_after_schedule_var, fg_color="#DC2626",
        ).pack(side="left")
        ctk.CTkButton(bot, text="Clear Queue", width=96, height=30, fg_color="#DC2626", hover_color="#B91C1C", command=self._clear_sched).pack(side="right", padx=(6, 0))
        ctk.CTkButton(bot, text="Run All Now", width=96, height=30, fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, command=self._run_now).pack(side="right")

        self.refresh_queue()

    def prefill(self, urls: list[str], fmt: str | None = None) -> None:
        if urls:
            self.url_box.insert("end", "\n".join(urls) + "\n")
        if fmt:
            self.fmt_var.set(fmt)

    def _add_scheduled(self) -> None:
        urls = extract_urls_from_text(self.url_box.get("1.0", "end"))
        if not urls:
            messagebox.showwarning(APP_TITLE, "Kam az kam 1 valid URL enter karein.")
            return
        now = time.time()
        if self.mode_var.get() == "delay":
            try:
                mins = float(self.delay_entry.get().strip())
                if mins <= 0:
                    raise ValueError
            except Exception:
                messagebox.showerror(APP_TITLE, "Valid minutes number enter karein (e.g. 30 ya 120).")
                return
            run_at = now + mins * 60.0
        else:
            raw_t = self.clock_entry.get().strip()
            m = re.match(r"^(\d{1,2}):(\d{2})$", raw_t)
            if not m:
                messagebox.showerror(APP_TITLE, "Time HH:MM (24-hour) format mein likhein, e.g. 02:30 ya 23:45.")
                return
            hh, mm = int(m.group(1)), int(m.group(2))
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                messagebox.showerror(APP_TITLE, "Valid time enter karein (00:00 se 23:59).")
                return
            dt_now = datetime.now()
            dt_tgt = dt_now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt_tgt.timestamp() <= now:
                run_at = dt_tgt.timestamp() + 86400.0
            else:
                run_at = dt_tgt.timestamp()

        fmt = self.fmt_var.get()
        for u in urls:
            self.app.scheduled_items.append({"url": u, "fmt": fmt, "run_at": run_at})
        when_str = datetime.fromtimestamp(run_at).strftime("%b %d, %I:%M %p")
        self.app.log_history(f"SCHEDULER — Queued {len(urls)} link(s) for {when_str}")
        self.url_box.delete("1.0", "end")
        self.refresh_queue()

    def _clear_sched(self) -> None:
        self.app.scheduled_items.clear()
        self.refresh_queue()

    def _run_now(self) -> None:
        if not self.app.scheduled_items:
            return
        items = list(self.app.scheduled_items)
        self.app.scheduled_items.clear()
        for it in items:
            self.app._spawn_download_job(url=it["url"], fmt_label=it["fmt"], source="scheduler")
        self.app.log_history(f"SCHEDULER — Started {len(items)} queued download(s) immediately")
        self.refresh_queue()

    def refresh_queue(self) -> None:
        if not self.winfo_exists():
            return
        self.queue_text.configure(state="normal")
        self.queue_text.delete("1.0", "end")
        if not self.app.scheduled_items:
            self.queue_text.insert("end", "No scheduled downloads yet.\nPaste URLs above and click '+ Schedule'.\n")
        else:
            now = time.time()
            for i, it in enumerate(self.app.scheduled_items, 1):
                rem = max(0, int(it["run_at"] - now))
                when = datetime.fromtimestamp(it["run_at"]).strftime("%b %d %I:%M %p")
                self.queue_text.insert("end", f"{i}. [{when} · in {format_remaining_hms(rem)}] {it['fmt']}\n   {it['url']}\n")
        self.queue_text.configure(state="disabled")


class EngineUpdaterWindow(ctk.CTkToplevel):
    """One-Click yt-dlp Engine Auto-Updater dialog."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — One-Click Engine Updater")
        self.geometry("540x340")
        self.resizable(False, False)

        ctk.CTkLabel(
            self, text="One-Click Engine Updater (yt-dlp)",
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w",
        ).pack(fill="x", padx=18, pady=(14, 2))

        ctk.CTkLabel(
            self,
            text="YouTube/TikTok changes ke baad ek click par latest engine update karein — nayi app file ki zaroorat nahi.",
            font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w", wraplength=500, justify="left",
        ).pack(fill="x", padx=18, pady=(0, 8))

        self.log_box = ctk.CTkTextbox(self, height=165, font=ctk.CTkFont(family="Consolas", size=10), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=18, pady=(0, 10))

        self.upd_btn = ctk.CTkButton(
            self, text="Update yt-dlp Engine Now", height=38, fg_color=ACCENT_COLOR,
            hover_color=ACCENT_HOVER, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_update,
        )
        self.upd_btn.pack(fill="x", padx=18, pady=(0, 14))

        ext_exe = get_updated_ytdlp_exe()
        self._append(f"Embedded yt-dlp: {get_ytdlp_version_str()}")
        if ext_exe.is_file():
            self._append(f"Updated binary present: {ext_exe}")
        self._append("Click 'Update yt-dlp Engine Now' to check & download latest version.")

    def _append(self, msg: str) -> None:
        if not self.winfo_exists():
            return
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _run_update(self) -> None:
        self.upd_btn.configure(state="disabled", text="Updating... please wait")
        threading.Thread(
            target=update_ytdlp_engine_worker,
            args=(
                lambda m: self.after(0, lambda t=m: self._append(t)),
                lambda ok, m: self.after(0, lambda o=ok, t=m: self._finish(o, t)),
            ),
            daemon=True,
        ).start()

    def _finish(self, ok: bool, msg: str) -> None:
        self.app.log_history(f"UPDATER — {msg}")
        if not self.winfo_exists():
            return
        self.upd_btn.configure(state="normal", text="Update yt-dlp Engine Now")
        if ok:
            messagebox.showinfo(APP_TITLE, msg)
        else:
            messagebox.showwarning(APP_TITLE, msg)




# =========================================================================
# HIGH-VALUE CREATOR, AI & MONETIZATION WINDOWS (v3.2 Pro Suite)
# 4K/8K HDR, Browser Cookies, Live Stream DVR, Clip Cutter, AI Subtitles,
# Metadata/Tag Extractor, Tiered Pro Lock Modal, Support Ticket, Referral
# =========================================================================

def parse_hms_to_seconds(raw: str) -> float | None:
    s = (raw or "").strip()
    if not s:
        return None
    if re.match(r"^\d+(\.\d+)?$", s):
        return float(s)
    parts = s.split(":")
    if len(parts) not in (2, 3):
        return None
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return None
    if any(n < 0 for n in nums):
        return None
    if len(nums) == 2:
        return nums[0] * 60.0 + nums[1]
    return nums[0] * 3600.0 + nums[1] * 60.0 + nums[2]


def format_srt_timestamp(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    hh, rem = divmod(ms, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, milli = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{milli:03d}"


def check_whisper_backend() -> str:
    for mod, tag in (("faster_whisper", "faster-whisper"), ("whisper", "openai-whisper")):
        try:
            __import__(mod)
            return tag
        except Exception:
            pass
    return ""


def translate_text_lightweight(text: str, target_lang_code: str) -> str:
    if not text.strip() or not target_lang_code or target_lang_code == "orig":
        return text
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single?client=gtx"
            f"&sl=auto&tl={quote(target_lang_code)}&dt=t&q={quote(text)}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        if isinstance(data, list) and data and isinstance(data[0], list):
            return "".join(str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0])
    except Exception:
        pass
    return text


def show_upgrade_pro_modal(app: "VideoDownloaderApp", feature_name: str) -> None:
    win = ctk.CTkToplevel(app)
    win.title("Upgrade to ClipDesk Pro")
    win.geometry("470x370")
    win.resizable(False, False)
    win.grab_set()

    ctk.CTkLabel(
        win, text="🔒 PRO FEATURE LOCKED",
        font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#F59E0B",
    ).pack(pady=(18, 2))
    ctk.CTkLabel(win, text=feature_name, font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold")).pack(padx=20, pady=(0, 6))
    ctk.CTkLabel(
        win,
        text="Aap abhi Free / Trial tier par hain (720p/1080p standard speed).\nIs premium feature ko unlock karne ke liye Pro ya Lifetime Key enter karein:",
        font=ctk.CTkFont(size=11), text_color=("gray35", "#D1D5DB"), justify="center", wraplength=420,
    ).pack(padx=20, pady=(0, 12))

    perks = ctk.CTkFrame(win, fg_color=("#eef2f6", "#172030"), corner_radius=10)
    perks.pack(fill="x", padx=22, pady=(0, 16))
    for line in (
        "✓  4K / 8K UHD & 60fps HDR Video Unlock",
        "✓  16x Turbo Multi-Thread & Full Playlist / Channel Queue",
        "✓  Clip Cutter (Trim before download) & Live Stream DVR",
        "✓  AI Auto-Subtitles (Whisper + Urdu/Hindi Translation)",
        "✓  Private Video Browser Cookies & Priority Support",
    ):
        ctk.CTkLabel(perks, text=line, font=ctk.CTkFont(size=11, weight="bold"), text_color=("#166534", "#86EFAC"), anchor="w").pack(fill="x", padx=14, pady=3)

    btns = ctk.CTkFrame(win, fg_color="transparent")
    btns.pack(fill="x", padx=22, pady=(0, 10))
    btns.grid_columnconfigure(0, weight=1)
    btns.grid_columnconfigure(1, weight=1)
    ctk.CTkButton(btns, text="Enter Pro / Lifetime Key", height=38, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=12, weight="bold"), command=lambda: (win.destroy(), app._open_manual_activation())).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    ctk.CTkButton(btns, text="Buy / Upgrade Key", height=38, fg_color="#D97706", hover_color="#B45309", font=ctk.CTkFont(size=12, weight="bold"), command=lambda: (win.destroy(), app._open_renew_support())).grid(row=0, column=1, sticky="ew", padx=(6, 0))
    ctk.CTkButton(win, text="Maybe Later", height=28, fg_color="transparent", text_color="#9CA3AF", hover_color="#1F2937", command=win.destroy).pack(pady=(0, 10))


class CookiesConfigWindow(ctk.CTkToplevel):
    """Import Browser Cookies (Chrome/Edge/Firefox/Brave/Opera or cookies.txt) for Private Videos."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Private Video Browser Cookies")
        self.geometry("540x360")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="Private / Login-Protected Videos (Cookies)", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").pack(fill="x", padx=20, pady=(16, 4))
        ctk.CTkLabel(self, text="Facebook private groups, Instagram reels, ya paid course videos download karne ke liye apna browser select karein ya cookies.txt import karein:", font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w", wraplength=495, justify="left").pack(fill="x", padx=20, pady=(0, 12))

        self.mode_var = ctk.StringVar(value=app.cookie_mode)
        box = ctk.CTkFrame(self, fg_color=("#eef2f6", "#1F2937"), corner_radius=10)
        box.pack(fill="x", padx=20, pady=(0, 14))
        ctk.CTkRadioButton(box, text="Off (Normal public downloads)", variable=self.mode_var, value="none").pack(anchor="w", padx=14, pady=(12, 8))

        r_br = ctk.CTkFrame(box, fg_color="transparent")
        r_br.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkRadioButton(r_br, text="Auto-read from Browser:", variable=self.mode_var, value="browser", width=180).pack(side="left")
        self.browser_var = ctk.StringVar(value=app.cookie_browser or "chrome")
        ctk.CTkOptionMenu(r_br, variable=self.browser_var, width=140, values=["chrome", "edge", "firefox", "brave", "opera", "vivaldi"]).pack(side="left", padx=8)

        r_fl = ctk.CTkFrame(box, fg_color="transparent")
        r_fl.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkRadioButton(r_fl, text="cookies.txt file:", variable=self.mode_var, value="file", width=128).pack(side="left")
        self.file_entry = ctk.CTkEntry(r_fl, placeholder_text="Path to Netscape cookies.txt")
        if app.cookie_file:
            self.file_entry.insert(0, app.cookie_file)
        self.file_entry.pack(side="left", fill="x", expand=True, padx=(4, 6))
        ctk.CTkButton(r_fl, text="Browse", width=72, height=28, command=self._browse).pack(side="right")

        ctk.CTkLabel(self, text="Note: Chrome/Edge ko cookies read karte waqt 1 second ke liye band rakhein ya 'Get cookies.txt LOCALLY' extension se file export karein.", font=ctk.CTkFont(size=10), text_color="#FBBF24", anchor="w", wraplength=495, justify="left").pack(fill="x", padx=20, pady=(0, 14))
        ctk.CTkButton(self, text="Save Cookie Settings", height=38, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=13, weight="bold"), command=self._save).pack(fill="x", padx=20, pady=(0, 14))

    def _browse(self) -> None:
        fp = filedialog.askopenfilename(title="Select cookies.txt", filetypes=[("Cookies TXT", "*.txt"), ("All Files", "*.*")])
        if fp:
            self.file_entry.delete(0, "end")
            self.file_entry.insert(0, fp)
            self.mode_var.set("file")

    def _save(self) -> None:
        mode = self.mode_var.get()
        if mode == "file":
            fp = self.file_entry.get().strip()
            if not fp or not os.path.isfile(fp):
                messagebox.showwarning(APP_TITLE, "Valid cookies.txt file select karein.")
                return
            self.app.cookie_file = fp
        self.app.cookie_mode = mode
        self.app.cookie_browser = self.browser_var.get()
        label = "OFF" if mode == "none" else (f"Browser ({self.app.cookie_browser})" if mode == "browser" else os.path.basename(self.app.cookie_file))
        self.app.log_history(f"COOKIES — Private video auth set to: {label}")
        messagebox.showinfo(APP_TITLE, f"Cookie settings saved!\nActive Mode: {label}")
        self.destroy()


class ClipCutterWindow(ctk.CTkToplevel):
    """Video Trimmer / Clip Cutter — download ONLY the chosen Start-to-End clip (or trim local video)."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Video Trimmer / Clip Cutter [PRO]")
        self.geometry("620x420")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="✂ Video Trimmer / Clip Cutter (Before Download)", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").pack(fill="x", padx=20, pady=(14, 2))
        ctk.CTkLabel(self, text="Poori 2 ghantay ki video ke bajaye sirf apna 30-second ya 2-minute ka clip download/trim karein:", font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w").pack(fill="x", padx=20, pady=(0, 10))

        self.tabs = ctk.CTkTabview(self, height=280)
        self.tabs.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        t_online = self.tabs.add("Online URL Clip")
        t_local = self.tabs.add("Local File Trim")

        ctk.CTkLabel(t_online, text="Video URL (YouTube, Twitch, Vimeo, etc.):", anchor="w", font=ctk.CTkFont(size=11, weight="bold")).pack(fill="x", padx=10, pady=(8, 2))
        self.url_entry = ctk.CTkEntry(t_online, placeholder_text="https://www.youtube.com/watch?v=...")
        self.url_entry.pack(fill="x", padx=10, pady=(0, 10))
        try:
            cur_u = app.url_entry.get().strip()
            if is_valid_http_url(cur_u):
                self.url_entry.insert(0, cur_u)
        except Exception:
            pass

        tr = ctk.CTkFrame(t_online, fg_color="transparent")
        tr.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkLabel(tr, text="Start (HH:MM:SS):", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6))
        self.start_e = ctk.CTkEntry(tr, width=95); self.start_e.insert(0, "00:00:10"); self.start_e.pack(side="left", padx=(0, 16))
        ctk.CTkLabel(tr, text="End (HH:MM:SS):", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6))
        self.end_e = ctk.CTkEntry(tr, width=95); self.end_e.insert(0, "00:01:00"); self.end_e.pack(side="left")

        qr = ctk.CTkFrame(t_online, fg_color="transparent")
        qr.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkLabel(qr, text="Quality:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6))
        self.fmt_var = ctk.StringVar(value="Full HD 1080p (MP4)")
        ctk.CTkOptionMenu(qr, variable=self.fmt_var, width=230, values=[
            "4K UHD 2160p 60fps HDR [PRO]", "Full HD 1080p (MP4)", "High Quality 720p (MP4)", "MP3 Audio — High Quality (320k)",
        ]).pack(side="left", padx=(0, 12))
        self.exact_kf_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(qr, text="Exact cut (keyframes)", variable=self.exact_kf_var).pack(side="left")

        self.online_btn = ctk.CTkButton(t_online, text="Download Trimmed Clip", height=38, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=13, weight="bold"), command=self._download_online_clip)
        self.online_btn.pack(fill="x", padx=10, pady=(8, 4))

        ctk.CTkLabel(t_local, text="Select Local Video / Audio File:", anchor="w", font=ctk.CTkFont(size=11, weight="bold")).pack(fill="x", padx=10, pady=(8, 2))
        lr = ctk.CTkFrame(t_local, fg_color="transparent")
        lr.pack(fill="x", padx=10, pady=(0, 10))
        self.local_entry = ctk.CTkEntry(lr, placeholder_text="Choose video/audio file...")
        self.local_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(lr, text="Browse", width=80, command=self._pick_local).pack(side="right")

        ltr = ctk.CTkFrame(t_local, fg_color="transparent")
        ltr.pack(fill="x", padx=10, pady=(0, 12))
        ctk.CTkLabel(ltr, text="Start:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6))
        self.l_start = ctk.CTkEntry(ltr, width=95); self.l_start.insert(0, "00:00:00"); self.l_start.pack(side="left", padx=(0, 16))
        ctk.CTkLabel(ltr, text="End:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 6))
        self.l_end = ctk.CTkEntry(ltr, width=95); self.l_end.insert(0, "00:00:30"); self.l_end.pack(side="left")

        self.local_btn = ctk.CTkButton(t_local, text="Trim Local File with FFmpeg", height=38, fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, font=ctk.CTkFont(size=13, weight="bold"), command=self._trim_local)
        self.local_btn.pack(fill="x", padx=10, pady=(12, 4))

        self.status_lbl = ctk.CTkLabel(self, text="Ready — Enter start & end time (e.g. 00:01:15 to 00:02:00).", font=ctk.CTkFont(size=11), text_color="#9CA3AF", anchor="w")
        self.status_lbl.pack(fill="x", padx=20, pady=(0, 12))

    def _pick_local(self) -> None:
        fp = filedialog.askopenfilename(title="Select Video/Audio", filetypes=[("Media Files", "*.mp4 *.mkv *.webm *.mov *.mp3 *.wav *.m4a"), ("All Files", "*.*")])
        if fp:
            self.local_entry.delete(0, "end"); self.local_entry.insert(0, fp)

    def _download_online_clip(self) -> None:
        if not self.app.ffmpeg_path:
            messagebox.showerror(APP_TITLE, "FFmpeg is required for Clip Cutter."); return
        url = self.url_entry.get().strip()
        if not is_valid_http_url(url):
            messagebox.showwarning(APP_TITLE, "Valid video URL paste karein."); return
        s_sec = parse_hms_to_seconds(self.start_e.get())
        e_sec = parse_hms_to_seconds(self.end_e.get())
        if s_sec is None or e_sec is None or e_sec <= s_sec:
            messagebox.showwarning(APP_TITLE, "Sahi Start aur End time enter karein (End > Start)."); return
        _, fmt_cfg = resolve_format_cfg(self.fmt_var.get())
        exact = bool(self.exact_kf_var.get())
        out_dir = os.path.join(self.app.save_dir, "Clips")
        os.makedirs(out_dir, exist_ok=True)
        self.online_btn.configure(state="disabled", text="Downloading clip...")
        self.status_lbl.configure(text=f"Fetching clip {int(s_sec)}s -> {int(e_sec)}s...")

        def _worker() -> None:
            try:
                tag = f"{int(s_sec)}s-{int(e_sec)}s"
                ydl_opts: dict = {
                    "format": "bestaudio/best" if fmt_cfg["audio"] else "bv*+ba/b/best",
                    "outtmpl": os.path.join(out_dir, f"%(title).110s_clip_{tag}.%(ext)s"),
                    "noplaylist": True,
                    "ffmpeg_location": self.app.ffmpeg_path,
                    "download_ranges": yt_dlp.utils.download_range_func(None, [(s_sec, e_sec)]),
                    "force_keyframes_at_cuts": exact,
                    "quiet": True, "no_warnings": True, "windowsfilenames": True,
                }
                if not fmt_cfg["audio"]:
                    ydl_opts["merge_output_format"] = fmt_cfg.get("merge_ext", "mp4")
                if fmt_cfg.get("sort"):
                    ydl_opts["format_sort"] = list(fmt_cfg["sort"])
                self.app._apply_cookie_opts(ydl_opts)
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    title = (info or {}).get("title") or "Clip"
                self.app.after(0, lambda t=title: self.app.log_history(f"CLIP SAVED ({tag}) — {t}"))
                def _ok() -> None:
                    if not self.winfo_exists(): return
                    self.online_btn.configure(state="normal", text="Download Trimmed Clip")
                    self.status_lbl.configure(text=f"Saved in: {out_dir}")
                    messagebox.showinfo(APP_TITLE, f"Clip downloaded successfully!\nFolder: {out_dir}")
                    reveal_file_in_explorer(out_dir, out_dir)
                self.after(0, _ok)
            except Exception as exc:
                err = str(exc)[:240]
                def _fail() -> None:
                    if not self.winfo_exists(): return
                    self.online_btn.configure(state="normal", text="Download Trimmed Clip")
                    self.status_lbl.configure(text=f"Error: {err}")
                    messagebox.showerror(APP_TITLE, f"Clip download failed:\n{err}")
                self.after(0, _fail)

        threading.Thread(target=_worker, daemon=True).start()

    def _trim_local(self) -> None:
        if not self.app.ffmpeg_path:
            messagebox.showerror(APP_TITLE, "FFmpeg not found."); return
        fp = self.local_entry.get().strip()
        if not fp or not os.path.isfile(fp):
            messagebox.showwarning(APP_TITLE, "Valid local media file select karein."); return
        s_sec = parse_hms_to_seconds(self.l_start.get())
        e_sec = parse_hms_to_seconds(self.l_end.get())
        if s_sec is None or e_sec is None or e_sec <= s_sec:
            messagebox.showwarning(APP_TITLE, "Sahi Start aur End time enter karein (End > Start)."); return
        out_dir = os.path.join(self.app.save_dir, "Clips")
        os.makedirs(out_dir, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(fp))
        out_path = make_unique_path(out_dir, f"{stem}_trim_{int(s_sec)}-{int(e_sec)}{ext}")
        self.local_btn.configure(state="disabled", text="Trimming...")

        def _worker() -> None:
            cmd = [self.app.ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-ss", str(s_sec), "-to", str(e_sec), "-i", fp, "-c", "copy", out_path]
            kw: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True}
            if os.name == "nt":
                kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            proc = subprocess.run(cmd, **kw)
            ok = proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0
            def _done() -> None:
                if not self.winfo_exists(): return
                self.local_btn.configure(state="normal", text="Trim Local File with FFmpeg")
                if ok:
                    self.app.log_history(f"TRIMMED — {os.path.basename(out_path)}")
                    self.status_lbl.configure(text=f"Saved: {out_path}")
                    reveal_file_in_explorer(out_path, out_dir)
                else:
                    self.status_lbl.configure(text=f"Error: {(proc.stderr or '')[:140]}")
            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()


class LiveRecorderWindow(ctk.CTkToplevel):
    """Live Stream DVR / Real-Time Recorder for YouTube, Twitch, Kick & Facebook Live."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self._proc: subprocess.Popen | None = None
        self._recording = False
        self._start_ts = 0.0
        self._out_dir = os.path.join(app.save_dir, "Live_Recordings")
        self.title(f"{APP_TITLE} — Live Stream DVR Recorder [PRO]")
        self.geometry("580x350")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="🔴 Live Stream DVR / Real-Time Recorder", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").pack(fill="x", padx=20, pady=(14, 2))
        ctk.CTkLabel(self, text="Chalti hui YouTube, Twitch, ya Kick live stream ko real-time record karein (DVR rewind support):", font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w").pack(fill="x", padx=20, pady=(0, 12))

        self.url_e = ctk.CTkEntry(self, placeholder_text="https://www.youtube.com/watch?v=... or https://twitch.tv/...")
        self.url_e.pack(fill="x", padx=20, pady=(0, 10))

        opt = ctk.CTkFrame(self, fg_color=("#eef2f6", "#1F2937"), corner_radius=8)
        opt.pack(fill="x", padx=20, pady=(0, 10))
        self.from_start_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opt, text="Record from start (YouTube DVR)", variable=self.from_start_var).pack(side="left", padx=12, pady=10)
        ctk.CTkLabel(opt, text="Max mins (0=unlimited):", font=ctk.CTkFont(size=11)).pack(side="left", padx=(12, 4))
        self.max_mins_e = ctk.CTkEntry(opt, width=60); self.max_mins_e.insert(0, "0"); self.max_mins_e.pack(side="left", pady=10)

        self.timer_lbl = ctk.CTkLabel(self, text="IDLE · 00:00:00", font=ctk.CTkFont(family="Consolas", size=22, weight="bold"), text_color="#9CA3AF")
        self.timer_lbl.pack(pady=(8, 6))
        self.info_lbl = ctk.CTkLabel(self, text=f"Output folder: {self._out_dir}", font=ctk.CTkFont(size=10), text_color="#9CA3AF")
        self.info_lbl.pack(pady=(0, 12))

        br = ctk.CTkFrame(self, fg_color="transparent")
        br.pack(fill="x", padx=20, pady=(0, 14))
        br.grid_columnconfigure(0, weight=1); br.grid_columnconfigure(1, weight=1)
        self.rec_btn = ctk.CTkButton(br, text="● Start Recording", height=40, fg_color="#DC2626", hover_color="#B91C1C", font=ctk.CTkFont(size=13, weight="bold"), command=self._start)
        self.rec_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.stop_btn = ctk.CTkButton(br, text="■ Stop & Save", height=40, fg_color="#334155", hover_color="#475569", state="disabled", font=ctk.CTkFont(size=13, weight="bold"), command=self._stop)
        self.stop_btn.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _start(self) -> None:
        url = self.url_e.get().strip()
        if not is_valid_http_url(url):
            messagebox.showwarning(APP_TITLE, "Valid Live Stream URL paste karein."); return
        if not self.app.ffmpeg_path:
            messagebox.showerror(APP_TITLE, "FFmpeg missing! Cannot record live stream."); return
        try:
            max_m = max(0.0, float(self.max_mins_e.get().strip() or "0"))
        except Exception:
            max_m = 0.0
        os.makedirs(self._out_dir, exist_ok=True)
        self._recording = True
        self._start_ts = time.time()
        self.rec_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.info_lbl.configure(text="Resolving live stream manifest...")
        self._tick_rec_timer(max_m * 60.0)

        def _worker() -> None:
            try:
                ydl_opts: dict = {"format": "best", "quiet": True, "no_warnings": True}
                if self.from_start_var.get():
                    ydl_opts["live_from_start"] = True
                self.app._apply_cookie_opts(ydl_opts)
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                stream_url = (info or {}).get("url")
                title = sanitize_filename((info or {}).get("title") or "live_stream", "live_stream")[:80]
                if not stream_url:
                    raise RuntimeError("Live stream URL could not be resolved (stream may be offline).")
                ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_file = make_unique_path(self._out_dir, f"{title}_{ts_tag}.ts")
                self.after(0, lambda f=out_file: self.info_lbl.configure(text=f"Recording -> {os.path.basename(f)}"))
                self.app.after(0, lambda t=title: self.app.log_history(f"LIVE DVR — Started recording: {t}"))
                cmd = [self.app.ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error", "-i", stream_url, "-c", "copy", out_file]
                kw: dict = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
                if os.name == "nt":
                    kw["creationflags"] = subprocess.CREATE_NO_WINDOW
                self._proc = subprocess.Popen(cmd, **kw)
                self._proc.wait()
                self._recording = False
                self.app.after(0, lambda f=out_file: self.app.log_history(f"LIVE DVR SAVED — {os.path.basename(f)}"))
                def _done() -> None:
                    if not self.winfo_exists(): return
                    self.rec_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
                    self.timer_lbl.configure(text_color="#4ADE80"); self.info_lbl.configure(text=f"Saved: {out_file}")
                self.after(0, _done)
            except Exception as exc:
                self._recording = False
                err = str(exc)[:180]
                def _fail() -> None:
                    if not self.winfo_exists(): return
                    self.rec_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
                    self.timer_lbl.configure(text="ERROR", text_color="#EF4444"); self.info_lbl.configure(text=err)
                self.after(0, _fail)

        threading.Thread(target=_worker, daemon=True).start()

    def _tick_rec_timer(self, max_sec: float) -> None:
        if not self._recording or not self.winfo_exists():
            return
        elapsed = int(time.time() - self._start_ts)
        self.timer_lbl.configure(text=f"REC · {format_remaining_hms(elapsed)}", text_color="#EF4444")
        if max_sec > 0 and elapsed >= max_sec:
            self._stop(); return
        self.after(1000, lambda: self._tick_rec_timer(max_sec))

    def _stop(self) -> None:
        self._recording = False
        if self._proc is not None and self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.write(b"q\n"); self._proc.stdin.flush()
                self._proc.wait(timeout=5)
            except Exception:
                try: self._proc.terminate()
                except Exception: pass
        if self.winfo_exists():
            self.rec_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
            reveal_file_in_explorer(self._out_dir, self._out_dir)

    def _on_close(self) -> None:
        if self._recording:
            self._stop()
        self.destroy()


class MetadataExtractorWindow(ctk.CTkToplevel):
    """YouTuber Metadata & Tag Extractor — Tags, Description, Stats & HD Thumbnail download."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self._last_info: dict | None = None
        self.title(f"{APP_TITLE} — Metadata & Tag Extractor (YouTubers)")
        self.geometry("660x520")
        self.minsize(560, 440)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(self, text="🏷 Metadata, Tags & HD Thumbnail Extractor", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").grid(row=0, column=0, padx=18, pady=(14, 6), sticky="ew")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=1, column=0, padx=18, pady=(0, 8), sticky="ew")
        top.grid_columnconfigure(0, weight=1)
        self.url_e = ctk.CTkEntry(top, placeholder_text="Paste YouTube / TikTok / Instagram URL...")
        self.url_e.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        try:
            cur_u = app.url_entry.get().strip()
            if is_valid_http_url(cur_u):
                self.url_e.insert(0, cur_u)
        except Exception:
            pass
        self.fetch_btn = ctk.CTkButton(top, text="Extract Info", width=116, fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, command=self._fetch)
        self.fetch_btn.grid(row=0, column=1)

        self.meta_lbl = ctk.CTkLabel(self, text="Enter a URL and click 'Extract Info'.", font=ctk.CTkFont(size=11), text_color="#38BDF8", anchor="w")
        self.meta_lbl.grid(row=2, column=0, padx=18, pady=(0, 6), sticky="ew")

        self.out_box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=11))
        self.out_box.grid(row=3, column=0, padx=18, pady=(0, 10), sticky="nsew")

        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.grid(row=4, column=0, padx=18, pady=(0, 14), sticky="ew")
        ctk.CTkButton(bot, text="Copy Tags", width=105, command=self._copy_tags).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bot, text="Copy Description", width=130, fg_color="#334155", hover_color="#475569", command=self._copy_desc).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bot, text="Save .TXT Report", width=128, fg_color="#334155", hover_color="#475569", command=self._save_txt).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bot, text="Download HD Thumbnail", width=165, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, command=self._dl_thumb).pack(side="right")

    def _fetch(self) -> None:
        url = self.url_e.get().strip()
        if not is_valid_http_url(url):
            messagebox.showwarning(APP_TITLE, "Valid URL paste karein."); return
        self.fetch_btn.configure(state="disabled", text="Fetching...")
        self.meta_lbl.configure(text="Extracting metadata & tags...")

        def _worker() -> None:
            try:
                opts: dict = {"quiet": True, "no_warnings": True, "noplaylist": True}
                self.app._apply_cookie_opts(opts)
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False) or {}
                self._last_info = info
                title = info.get("title") or "Untitled"
                ch = info.get("channel") or info.get("uploader") or "Unknown"
                views = info.get("view_count"); likes = info.get("like_count")
                dur = info.get("duration"); udate = info.get("upload_date") or ""
                tags = info.get("tags") or []; desc = info.get("description") or ""; thumb = info.get("thumbnail") or ""
                report = (
                    f"TITLE:\n{title}\n\n"
                    f"CHANNEL: {ch}  |  UPLOADED: {udate}  |  DURATION: {format_remaining_hms(int(dur)) if dur else 'N/A'}\n"
                    f"VIEWS: {f'{views:,}' if isinstance(views, int) else 'N/A'}  |  LIKES: {f'{likes:,}' if isinstance(likes, int) else 'N/A'}\n"
                    f"HD THUMBNAIL URL:\n{thumb}\n\n"
                    f"TAGS ({len(tags)}):\n{', '.join(tags) if tags else '(No public tags)'}\n\n"
                    f"HASHTAGS:\n{' '.join('#' + re.sub(r'[^a-zA-Z0-9_]', '', t) for t in tags[:20]) if tags else '(None)'}\n\n"
                    f"DESCRIPTION:\n{desc}\n"
                )
                def _ok() -> None:
                    if not self.winfo_exists(): return
                    self.fetch_btn.configure(state="normal", text="Extract Info")
                    self.meta_lbl.configure(text=f"✓ {title[:65]} · {len(tags)} tag(s) found")
                    self.out_box.delete("1.0", "end"); self.out_box.insert("1.0", report)
                self.after(0, _ok)
            except Exception as exc:
                err = str(exc)[:200]
                self.after(0, lambda: (self.fetch_btn.configure(state="normal", text="Extract Info"), self.meta_lbl.configure(text=f"Error: {err}")) if self.winfo_exists() else None)

        threading.Thread(target=_worker, daemon=True).start()

    def _copy_tags(self) -> None:
        if not self._last_info: return
        self.clipboard_clear(); self.clipboard_append(", ".join(self._last_info.get("tags") or [])); self.update()
        self.meta_lbl.configure(text="Copied tags to clipboard!")

    def _copy_desc(self) -> None:
        if not self._last_info: return
        self.clipboard_clear(); self.clipboard_append(self._last_info.get("description") or ""); self.update()
        self.meta_lbl.configure(text="Copied description to clipboard!")

    def _save_txt(self) -> None:
        if not self._last_info: return
        out_dir = os.path.join(self.app.save_dir, "Metadata"); os.makedirs(out_dir, exist_ok=True)
        name = sanitize_filename(self._last_info.get("title") or "metadata", "metadata")[:90]
        fp = make_unique_path(out_dir, f"{name}_metadata.txt")
        Path(fp).write_text(self.out_box.get("1.0", "end"), encoding="utf-8")
        self.meta_lbl.configure(text=f"Saved: {fp}"); reveal_file_in_explorer(fp, out_dir)

    def _dl_thumb(self) -> None:
        if not self._last_info: return
        turl = self._last_info.get("thumbnail") or ""
        if not is_valid_http_url(turl):
            messagebox.showinfo(APP_TITLE, "Thumbnail URL available nahi hai."); return
        out_dir = os.path.join(self.app.save_dir, "Thumbnails"); os.makedirs(out_dir, exist_ok=True)
        name = sanitize_filename(self._last_info.get("title") or "thumbnail", "thumbnail")[:90]
        ext = os.path.splitext(urlparse(turl).path)[1].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"): ext = ".jpg"
        fp = make_unique_path(out_dir, f"{name}{ext}")
        try:
            req = urllib.request.Request(turl, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp, open(fp, "wb") as fh:
                fh.write(resp.read())
            self.app.log_history(f"THUMBNAIL SAVED — {os.path.basename(fp)}")
            self.meta_lbl.configure(text=f"Thumbnail saved: {os.path.basename(fp)}")
            reveal_file_in_explorer(fp, out_dir)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Failed to download thumbnail:\n{exc}")


class WhisperSubtitleWindow(ctk.CTkToplevel):
    """AI Auto-Subtitle & Translation (Whisper local engine + Urdu/Hindi/English/Turkish translation)."""

    LANG_TARGETS = {
        "Original Language (No translate)": "orig",
        "Urdu (اردو)": "ur",
        "Hindi (हिन्दी)": "hi",
        "English": "en",
        "Turkish (Türkçe)": "tr",
        "Arabic (العربية)": "ar",
    }

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — AI Auto-Subtitles & Translator [PRO]")
        self.geometry("630x460")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="🤖 AI Auto-Subtitle & Translation (Whisper Suite)", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").pack(fill="x", padx=18, pady=(14, 2))
        backend = check_whisper_backend()
        status_txt = f"Whisper Engine: Ready ({backend})" if backend else "Whisper Engine: Not installed yet (click '1-Click Install Whisper' below)"
        self.backend_lbl = ctk.CTkLabel(self, text=status_txt, font=ctk.CTkFont(size=11, weight="bold"), text_color="#4ADE80" if backend else "#FBBF24", anchor="w")
        self.backend_lbl.pack(fill="x", padx=18, pady=(0, 8))

        pick = ctk.CTkFrame(self, fg_color="transparent")
        pick.pack(fill="x", padx=18, pady=(0, 8))
        self.src_entry = ctk.CTkEntry(pick, placeholder_text="Pick local video/audio file (MP4/MP3/WAV)...")
        self.src_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(pick, text="Browse File", width=96, command=self._browse).pack(side="right")

        cfg = ctk.CTkFrame(self, fg_color=("#eef2f6", "#1F2937"), corner_radius=8)
        cfg.pack(fill="x", padx=18, pady=(0, 10))
        ctk.CTkLabel(cfg, text="Model:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(12, 4), pady=10)
        self.model_var = ctk.StringVar(value="base")
        ctk.CTkOptionMenu(cfg, variable=self.model_var, width=96, values=["tiny", "base", "small", "medium"]).pack(side="left", padx=(0, 14), pady=10)
        ctk.CTkLabel(cfg, text="Translate .SRT To:", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=(0, 4), pady=10)
        self.trans_var = ctk.StringVar(value="Urdu (اردو)")
        ctk.CTkOptionMenu(cfg, variable=self.trans_var, width=210, values=list(self.LANG_TARGETS.keys())).pack(side="left", pady=10)

        self.log_box = ctk.CTkTextbox(self, height=175, font=ctk.CTkFont(family="Consolas", size=10), state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=18, pady=(0, 10))

        br = ctk.CTkFrame(self, fg_color="transparent")
        br.pack(fill="x", padx=18, pady=(0, 14))
        self.gen_btn = ctk.CTkButton(br, text="Generate .SRT Subtitles", height=38, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=12, weight="bold"), command=self._generate)
        self.gen_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.inst_btn = ctk.CTkButton(br, text="1-Click Install Whisper", width=175, height=38, fg_color=ACCENT_COLOR, hover_color=ACCENT_HOVER, font=ctk.CTkFont(size=11, weight="bold"), command=self._install_whisper)
        self.inst_btn.pack(side="right")
        self._log("Select any video/audio file to generate .srt subtitles with AI Whisper.")

    def _log(self, msg: str) -> None:
        if not self.winfo_exists(): return
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.log_box.see("end"); self.log_box.configure(state="disabled")

    def _browse(self) -> None:
        fp = filedialog.askopenfilename(title="Select Video/Audio", filetypes=[("Media Files", "*.mp4 *.mkv *.webm *.mov *.mp3 *.wav *.m4a *.ogg"), ("All Files", "*.*")])
        if fp:
            self.src_entry.delete(0, "end"); self.src_entry.insert(0, fp)

    def _install_whisper(self) -> None:
        if getattr(sys, "frozen", False):
            messagebox.showinfo(APP_TITLE, "Frozen .exe mode mein Whisper install karne ke liye Python kit se 'pip install faster-whisper' run karein."); return
        self.inst_btn.configure(state="disabled", text="Installing...")
        self._log("Installing faster-whisper (lightweight CPU/GPU Whisper engine)...")

        def _w() -> None:
            kw: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "text": True, "timeout": 300}
            if os.name == "nt": kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            try:
                p = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "faster-whisper"], **kw)
                for ln in (p.stdout or "").splitlines()[-5:]:
                    self.after(0, lambda t=ln: self._log(t))
                ok = p.returncode == 0
                def _fin() -> None:
                    if not self.winfo_exists(): return
                    self.inst_btn.configure(state="normal", text="1-Click Install Whisper")
                    if ok:
                        self.backend_lbl.configure(text="Whisper Engine: Ready (faster-whisper)", text_color="#4ADE80")
                        self._log("SUCCESS! faster-whisper installed and ready.")
                    else:
                        self._log("Install failed. Check internet connection.")
                self.after(0, _fin)
            except Exception as exc:
                self.after(0, lambda e=str(exc): (self._log(f"ERROR: {e}"), self.inst_btn.configure(state="normal", text="1-Click Install Whisper")))

        threading.Thread(target=_w, daemon=True).start()

    def _generate(self) -> None:
        fp = self.src_entry.get().strip()
        if not fp or not os.path.isfile(fp):
            messagebox.showwarning(APP_TITLE, "Pehle valid video ya audio file select karein."); return
        backend = check_whisper_backend()
        if not backend:
            messagebox.showinfo(APP_TITLE, "Whisper abhi install nahi hai.\nPehle '1-Click Install Whisper' dabayein (ya online YouTube video ke liye main window mein 'Subtitles (EN/UR)' tick karein)."); return
        model_size = self.model_var.get()
        tl_code = self.LANG_TARGETS.get(self.trans_var.get(), "orig")
        self.gen_btn.configure(state="disabled", text="Transcribing...")
        self._log(f"Loading Whisper '{model_size}' model via {backend}...")

        def _w() -> None:
            try:
                segs: list[tuple[float, float, str]] = []
                if backend == "faster-whisper":
                    from faster_whisper import WhisperModel  # type: ignore
                    model = WhisperModel(model_size, device="cpu", compute_type="int8")
                    raw_segs, info = model.transcribe(fp, task="translate" if tl_code == "en" else "transcribe")
                    self.after(0, lambda l=info.language: self._log(f"Detected language: {l}"))
                    for sg in raw_segs:
                        segs.append((float(sg.start), float(sg.end), sg.text.strip()))
                else:
                    import whisper  # type: ignore
                    model = whisper.load_model(model_size)
                    res = model.transcribe(fp, task="translate" if tl_code == "en" else "transcribe")
                    for sg in res.get("segments") or []:
                        segs.append((float(sg["start"]), float(sg["end"]), str(sg["text"]).strip()))

                need_online_tl = tl_code not in ("orig", "en")
                if need_online_tl:
                    self.after(0, lambda c=tl_code, n=len(segs): self._log(f"Translating {n} subtitle lines to '{c}'..."))
                lines_out = []
                for i, (st, en, txt) in enumerate(segs, 1):
                    out_txt = translate_text_lightweight(txt, tl_code) if need_online_tl else txt
                    lines_out.append(f"{i}\n{format_srt_timestamp(st)} --> {format_srt_timestamp(en)}\n{out_txt}\n")

                out_dir = os.path.join(self.app.save_dir, "Subtitles"); os.makedirs(out_dir, exist_ok=True)
                stem = os.path.splitext(os.path.basename(fp))[0]
                suffix = f".{tl_code}" if tl_code != "orig" else ""
                srt_path = make_unique_path(out_dir, f"{stem}{suffix}.srt")
                Path(srt_path).write_text("\n".join(lines_out), encoding="utf-8")
                self.app.after(0, lambda p=srt_path: self.app.log_history(f"AI SUBTITLES — Saved {os.path.basename(p)}"))
                def _done() -> None:
                    if not self.winfo_exists(): return
                    self.gen_btn.configure(state="normal", text="Generate .SRT Subtitles")
                    self._log(f"DONE! Saved {len(segs)} lines -> {srt_path}")
                    reveal_file_in_explorer(srt_path, out_dir)
                self.after(0, _done)
            except Exception as exc:
                err = str(exc)[:220]
                self.after(0, lambda: (self._log(f"ERROR: {err}"), self.gen_btn.configure(state="normal", text="Generate .SRT Subtitles")))

        threading.Thread(target=_w, daemon=True).start()


class SupportTicketWindow(ctk.CTkToplevel):
    """Built-in 'Request a Site / Priority Support' Ticket form for customers."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Request a Site / Priority Support")
        self.geometry("540x430")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="🎫 Request a Site / Priority Support Ticket", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w").pack(fill="x", padx=20, pady=(14, 2))
        ctk.CTkLabel(self, text="Kisi nayi website ka link ya error report bhejein — Device ID & version auto-attach ho jayega:", font=ctk.CTkFont(size=11), text_color=("gray40", "#9CA3AF"), anchor="w").pack(fill="x", padx=20, pady=(0, 10))

        self.cat_var = ctk.StringVar(value="Request New Website")
        ctk.CTkOptionMenu(self, variable=self.cat_var, values=["Request New Website", "Broken Video / Format Issue", "Priority Pro Support", "Feature Suggestion"]).pack(fill="x", padx=20, pady=(0, 8))
        self.site_e = ctk.CTkEntry(self, placeholder_text="Website / Sample Video URL (https://...)")
        self.site_e.pack(fill="x", padx=20, pady=(0, 8))
        ctk.CTkLabel(self, text="Details / Notes:", font=ctk.CTkFont(size=11, weight="bold"), anchor="w").pack(fill="x", padx=20, pady=(2, 2))
        self.msg_box = ctk.CTkTextbox(self, height=130, font=ctk.CTkFont(size=11))
        self.msg_box.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        br = ctk.CTkFrame(self, fg_color="transparent")
        br.pack(fill="x", padx=20, pady=(0, 14))
        ctk.CTkButton(br, text="Send via WhatsApp / TG", height=38, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=12, weight="bold"), command=self._send_ticket).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(br, text="Copy Ticket", width=110, height=38, fg_color="#334155", hover_color="#475569", command=self._copy_ticket).pack(side="left", padx=(0, 6))
        ctk.CTkButton(br, text="Save .TXT", width=90, height=38, fg_color="#1E3A8A", hover_color="#1D4ED8", command=self._save_ticket).pack(side="right")

    def _build_ticket_text(self) -> str:
        st = get_license_status()
        plan = "PRO (" + (st.get("plan_label") or "Lifetime") + ")" if is_pro_license(st) else (st.get("plan_label") or "Trial")
        priority = "PRIORITY PRO" if is_pro_license(st) else "STANDARD"
        return (
            f"=== CLIPDESK PRO SUPPORT TICKET ({priority}) ===\n"
            f"Category: {self.cat_var.get()}\n"
            f"Device ID: {get_device_id()}\n"
            f"Plan: {plan}\n"
            f"Engine: yt-dlp {get_ytdlp_version_str()} | v3.2 Pro\n"
            f"Sample URL: {self.site_e.get().strip() or 'N/A'}\n"
            f"Details:\n{self.msg_box.get('1.0', 'end').strip() or 'N/A'}\n"
        )

    def _copy_ticket(self) -> None:
        self.clipboard_clear(); self.clipboard_append(self._build_ticket_text()); self.update()
        messagebox.showinfo(APP_TITLE, "Support ticket copied to clipboard! WhatsApp ya Telegram par paste kar dein.")

    def _save_ticket(self) -> None:
        out_dir = os.path.join(self.app.save_dir, "Support_Tickets"); os.makedirs(out_dir, exist_ok=True)
        fp = make_unique_path(out_dir, f"ticket_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        Path(fp).write_text(self._build_ticket_text(), encoding="utf-8")
        reveal_file_in_explorer(fp, out_dir)

    def _send_ticket(self) -> None:
        txt = self._build_ticket_text()
        wa, tg = load_support_contact()
        if wa:
            webbrowser.open(f"https://wa.me/{wa}?text={quote(txt)}"); return
        if tg:
            self.clipboard_clear(); self.clipboard_append(txt); self.update()
            webbrowser.open(tg); return
        self._copy_ticket()


class ReferralWindow(ctk.CTkToplevel):
    """Customer Referral / Affiliate Code System — Earn +1 Month Free Pro Extension!"""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.ref_code = get_referral_code()
        self.did = get_device_id()
        self.title(f"{APP_TITLE} — Refer & Earn Free Pro")
        self.geometry("490x360")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="🎁 Refer a Friend — Get 1 Month FREE Pro!", font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), text_color="#4ADE80").pack(pady=(18, 6))
        ctk.CTkLabel(self, text="Apna unique Referral Code doston ke sath share karein.\nJab koi aapke code se ClipDesk Pro kharide, to aap ko +30 Days FREE Pro Bonus Key (R30) milegi!", font=ctk.CTkFont(size=11), text_color=("gray35", "#D1D5DB"), justify="center", wraplength=440).pack(padx=20, pady=(0, 14))

        card = ctk.CTkFrame(self, fg_color=("#eef2f6", "#111827"), border_width=2, border_color="#22C55E", corner_radius=12)
        card.pack(fill="x", padx=28, pady=(0, 14))
        ctk.CTkLabel(card, text="YOUR UNIQUE REFERRAL CODE", font=ctk.CTkFont(size=10, weight="bold"), text_color="#9CA3AF").pack(pady=(12, 2))
        ctk.CTkLabel(card, text=self.ref_code, font=ctk.CTkFont(family="Consolas", size=24, weight="bold"), text_color="#4ADE80").pack(pady=(0, 4))
        ctk.CTkLabel(card, text=f"Linked Device ID: {self.did}", font=ctk.CTkFont(family="Consolas", size=10), text_color="#38BDF8").pack(pady=(0, 12))

        br = ctk.CTkFrame(self, fg_color="transparent")
        br.pack(fill="x", padx=28, pady=(0, 8))
        br.grid_columnconfigure(0, weight=1); br.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(br, text="Copy Code", height=36, fg_color=IDM_GREEN, hover_color=IDM_GREEN_HOVER, font=ctk.CTkFont(size=12, weight="bold"), command=self._copy_code).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(br, text="Copy Share Msg", height=36, fg_color="#1D4ED8", hover_color="#1E40AF", font=ctk.CTkFont(size=12, weight="bold"), command=self._copy_msg).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ctk.CTkButton(self, text="Redeem +30-Day Referral Bonus Key (R30)", height=34, fg_color="#B45309", hover_color="#D97706", font=ctk.CTkFont(size=11, weight="bold"), command=lambda: (self.destroy(), app._open_manual_activation())).pack(fill="x", padx=28, pady=(4, 14))

    def _copy_code(self) -> None:
        self.clipboard_clear(); self.clipboard_append(self.ref_code); self.update()
        messagebox.showinfo(APP_TITLE, f"Referral code copied: {self.ref_code}")

    def _copy_msg(self) -> None:
        msg = f"Main ClipDesk Pro (4K/8K Video Downloader + Converter + AI Subtitles) use kar raha hoon!\nLicense lete waqt mera Referral Code use karein: {self.ref_code}"
        self.clipboard_clear(); self.clipboard_append(msg); self.update()
        messagebox.showinfo(APP_TITLE, "Share message copied! WhatsApp/FB par paste kar dein.")




class SettingsHubWindow(ctk.CTkToplevel):
    """Unified ClipDesk Pro v3.5 Settings, Tools & Account Hub."""

    def __init__(self, app: "VideoDownloaderApp") -> None:
        super().__init__(app)
        self.app = app
        self.title(f"{APP_TITLE} — Settings & Creator Tools")
        self.geometry("600x610")
        self.resizable(False, False)

        self.configure(fg_color="#0D131F")

        ctk.CTkLabel(
            self,
            text="⚙ Settings, Creator Tools & License",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#F8FAFC",
            anchor="w",
        ).pack(fill="x", padx=20, pady=(16, 4))

        # Download Engine & Speed Section
        eng = ctk.CTkFrame(self, fg_color="#141C2B", border_width=1, border_color="#233044", corner_radius=10)
        eng.pack(fill="x", padx=20, pady=(6, 10))
        eng.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(eng, text="DOWNLOAD ENGINE & PERFORMANCE", font=ctk.CTkFont(size=10, weight="bold"), text_color="#38BDF8").grid(row=0, column=0, columnspan=2, padx=14, pady=(10, 6), sticky="w")

        ctk.CTkLabel(eng, text="Parallel Streams:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=1, column=0, padx=14, pady=6, sticky="w")
        ctk.CTkOptionMenu(
            eng,
            variable=app.threads_var,
            values=["4x Fast", "8x Fast", "16x Max", "32x Ultra"],
            width=180,
            fg_color="#1E293B",
            button_color="#2563EB",
            command=lambda _v: app._update_stream_badge(),
        ).grid(row=1, column=1, padx=14, pady=6, sticky="e")

        ctk.CTkLabel(eng, text="Bandwidth Limit:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=2, column=0, padx=14, pady=6, sticky="w")
        self.bw_var = ctk.StringVar(value=app.get_speed_limit_label())
        ctk.CTkOptionMenu(
            eng,
            variable=self.bw_var,
            values=["Unlimited", "256 KB/s", "512 KB/s", "1 MB/s", "2 MB/s", "5 MB/s"],
            width=180,
            fg_color="#1E293B",
            button_color="#2563EB",
            command=lambda v: app.set_speed_limit_from_label(v),
        ).grid(row=2, column=1, padx=14, pady=6, sticky="e")

        toggles = ctk.CTkFrame(eng, fg_color="transparent")
        toggles.grid(row=3, column=0, columnspan=2, padx=14, pady=(4, 12), sticky="ew")
        ctk.CTkCheckBox(toggles, text="Smart Folders (Videos / Music / Shorts)", variable=app.smart_org_var, fg_color="#16A34A").pack(anchor="w", pady=3)
        ctk.CTkCheckBox(toggles, text="Save Standalone Thumbnail Image (.jpg/.webp)", variable=app.save_thumb_file_var, fg_color="#2563EB").pack(anchor="w", pady=3)
        ctk.CTkCheckBox(toggles, text="Show Open File / Folder Actions on Completion", variable=app.after_action_var, fg_color="#16A34A").pack(anchor="w", pady=3)

        # Extra Creator & Pro Tools Section
        tools = ctk.CTkFrame(self, fg_color="#141C2B", border_width=1, border_color="#233044", corner_radius=10)
        tools.pack(fill="x", padx=20, pady=(0, 10))
        tools.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(tools, text="CREATOR & PRO SUITE", font=ctk.CTkFont(size=10, weight="bold"), text_color="#FBBF24").grid(row=0, column=0, columnspan=2, padx=14, pady=(10, 6), sticky="w")

        grid_btns = [
            ("🍪 Browser Cookies (Private Videos)", app.open_cookies_window, "#1E293B", "#334155"),
            ("🔴 Live Stream DVR Recorder [PRO]", app.open_live_recorder_window, "#1E293B", "#334155"),
            ("🏷 YouTuber Tags & Metadata", app.open_metadata_window, "#1E293B", "#334155"),
            ("🗗 Open Progress Windows", app.show_all_progress_windows, "#1E293B", "#334155"),
            ("↑ Update Engine (yt-dlp)", app.open_updater_window, "#1E3A8A", "#1D4ED8"),
            ("🎫 Request Site / Support Ticket", app.open_support_ticket_window, "#1E293B", "#334155"),
            ("✂ Video Trimmer / Clip Cutter", app.open_clip_cutter_window, "#312E81", "#4338CA"),
            ("🤖 AI Auto-Subtitles (Whisper)", app.open_whisper_window, "#0F766E", "#115E59"),
        ]
        for idx, (lbl, cmd, col, hov) in enumerate(grid_btns):
            r = 1 + (idx // 2)
            c = idx % 2
            ctk.CTkButton(
                tools,
                text=lbl,
                height=34,
                corner_radius=7,
                fg_color=col,
                hover_color=hov,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda fn=cmd: (self.destroy(), fn()),
            ).grid(row=r, column=c, padx=(14 if c == 0 else 5, 5 if c == 0 else 14), pady=(0, 8), sticky="ew")

        # Edition Status Box
        lic = ctk.CTkFrame(self, fg_color="#141C2B", border_width=1, border_color="#233044", corner_radius=10)
        lic.pack(fill="x", padx=20, pady=(0, 12))
        ctk.CTkLabel(lic, text="ClipDesk Pro v3.5.5  |  Full Pro Edition Unlocked (32x Turbo Engine)", font=ctk.CTkFont(family="Consolas", size=11, weight="bold"), text_color="#4ADE80").pack(side="left", padx=14, pady=12)
        ctk.CTkButton(lic, text="Downloads Folder", width=128, height=28, fg_color="#2563EB", command=app.open_save_folder).pack(side="right", padx=(4, 14), pady=10)



class VideoDownloaderApp(ctk.CTk):
    def __init__(self, start_minimized: bool = False) -> None:
        super().__init__()
        self.configure(fg_color="#0D131F")
        try:
            _ico = _asset_path("clipdesk.ico")
            if _ico is not None:
                self.iconbitmap(str(_ico))
        except Exception:
            pass

        ctk.set_appearance_mode(APPEARANCE_MODE)
        ctk.set_default_color_theme("blue")

        self.title("ClipDesk Pro v3.5")
        self.geometry("1180x740")
        self.minsize(1020, 660)

        self.save_dir = DEFAULT_SAVE_DIR
        os.makedirs(self.save_dir, exist_ok=True)

        self.jobs_lock = threading.Lock()
        self.jobs: dict[str, dict] = {}
        self.job_order: list[str] = []
        self.cancel_events: dict[str, threading.Event] = {}
        self.progress_windows: dict[str, DownloadProgressWindow] = {}
        self.download_semaphore = threading.Semaphore(MAX_CONCURRENT_DOWNLOADS)
        self._window_counter = 0
        self.speed_limit_kbps = 0
        self.paused_jobs: set[str] = set()
        self.deleted_jobs: set[str] = set()
        self.job_tracked_files: dict[str, list[str]] = {}
        self.scheduled_items: list[dict] = []
        self._scheduled_triggered_any = False
        self.shutdown_after_schedule_var = ctk.BooleanVar(value=False)
        self._last_clip_text: str = ""
        self._seen_clip_urls: set[str] = set()
        self._clip_popup: ClipboardPopupWindow | None = None
        self._batch_win: BatchQueueWindow | None = None
        self._conv_win: FormatConverterWindow | None = None
        self._sched_win: SchedulerWindow | None = None
        self._upd_win: EngineUpdaterWindow | None = None
        self._cookie_win: CookiesConfigWindow | None = None
        self._clip_win: ClipCutterWindow | None = None
        self._live_win: LiveRecorderWindow | None = None
        self._meta_win: MetadataExtractorWindow | None = None
        self._whisper_win: WhisperSubtitleWindow | None = None
        self._ticket_win: SupportTicketWindow | None = None
        self._ref_win: ReferralWindow | None = None
        self._settings_win: SettingsHubWindow | None = None
        self.active_filter: str = "all"
        self._table_row_widgets: dict[str, dict] = {}
        self._table_rendered_order: list[str] = []
        self._cached_threads: int = DEFAULT_THREADS
        self._cached_after_action: bool = True
        self._cfg: dict[str, object] = {
            "threads": DEFAULT_THREADS,
            "after_action": True,
            "popup": True,
            "playlist": DEFAULT_ALLOW_PLAYLISTS,
            "smart_org": DEFAULT_SMART_ORGANIZE,
            "save_thumb_file": False,
            "thumb": DEFAULT_EMBED_THUMB,
            "subs": DEFAULT_SUBTITLES,
        }
        self._speed_history: list[float] = [0.0] * 26
        self._logo_ctk_img = None
        self.cookie_mode: str = "none"
        self.cookie_browser: str = "chrome"
        self.cookie_file: str = ""

        self.tray_icon = None
        self._tray_notified = False
        self._is_quitting = False

        self.ffmpeg_path = find_ffmpeg_binary()
        self.ffprobe_path = find_ffprobe_binary(self.ffmpeg_path)
        self.aria2_path = find_aria2_binary()
        self.bridge_server: ReusableHTTPServer | None = None

        self._build_ui()
        self._license_prompt_open = False
        self._tick_license_guard()

        if ENABLE_CHROME_BRIDGE:
            self.bridge_server = start_chrome_bridge(self)
            self._refresh_header_status()
            if self.bridge_server:
                self.log_history(f"CHROME READY — Real-time IDM bridge v2.4 active on port {BRIDGE_PORT}")
            else:
                self.log_history(f"NOTE — Port {BRIDGE_PORT} already in use (another instance running?)")

        if self.aria2_path and PREFER_ARIA2:
            self.log_history("TURBO SPEED — aria2c detected (16x-32x IDM acceleration active)")
        elif os.name == "nt" and PREFER_ARIA2:
            def _bg_aria2() -> None:
                got = auto_install_aria2_binary()
                if got and not self._is_quitting:
                    self.aria2_path = got
                    self.after(0, lambda: (self._refresh_header_status(), self.log_history("TURBO SPEED READY — aria2c 16x multi-stream engine activated!")))
            threading.Thread(target=_bg_aria2, daemon=True).start()
        if self.ffmpeg_path:
            fp_note = "FFprobe: Ready" if self.ffprobe_path else ("Mutagen: Ready" if HAS_MUTAGEN else "Thumbnail embed auto-skipped safely (no ffprobe)")
            self.log_history(f"FFMPEG READY — Merging & MP3 enabled ({fp_note})")
        else:
            self.log_history("FFMPEG MISSING — Re-run START_CLIPDESK.bat for 1080p/MP3")

        if HAS_TRAY:
            self._start_tray_icon()
            self.log_history("BACKGROUND MODE — Closing (X) hides to System Tray; up to 4 parallel downloads")

        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

        # Smooth 350ms UI refresh loop for main window summary bar
        self.after(350, self._tick_ui_summary)
        # Seed clipboard snapshot so existing copied URL doesn't trigger popup at launch
        try:
            self._last_clip_text = self.clipboard_get().strip()
        except Exception:
            self._last_clip_text = ""
        self.after(1200, self._tick_clipboard_monitor)
        self.after(1500, self._tick_scheduler)
        # Native Windows Drag & Drop (.url shortcuts, .txt batch lists, media files)
        self.after(400, self._enable_drag_and_drop)

        if start_minimized and HAS_TRAY:
            self.after(50, self.withdraw)

    def _start_tray_icon(self) -> None:
        if not HAS_TRAY or self.tray_icon is not None:
            return

        menu = pystray.Menu(
            pystray.MenuItem(f"Open {APP_TITLE}", lambda _icon, _item: self.show_window(), default=True),
            pystray.MenuItem("Show Progress Windows", lambda _icon, _item: self.after(0, self.show_all_progress_windows)),
            pystray.MenuItem("Open Downloads Folder", lambda _icon, _item: self.after(0, self.open_save_folder)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit Completely", lambda _icon, _item: self.after(0, self.quit_completely)),
        )
        self.tray_icon = pystray.Icon(
            "clipdesk_downloader",
            create_tray_icon_image(),
            f"{APP_TITLE} (IDM Mode Active)",
            menu,
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def show_window(self) -> None:
        """Restore main window from System Tray and bring to front."""
        def _restore() -> None:
            self.deiconify()
            self.state("normal")
            self.lift()
            self.attributes("-topmost", True)
            self.after(220, lambda: self.attributes("-topmost", False))
            self.focus_force()

        self.after(0, _restore)

    def focus_job_window(self, job_id: str) -> None:
        win = self.progress_windows.get(job_id)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.state("normal")
            win.lift()
            win.focus_force()
            return
        with self.jobs_lock:
            snap = dict(self.jobs.get(job_id) or {})
        if not snap:
            return
        win = DownloadProgressWindow(
            self,
            job_id=job_id,
            title=snap.get("title") or "Download",
            url=snap.get("url") or "",
            fmt_label=snap.get("format") or DEFAULT_FORMAT_LABEL,
            show_actions_on_complete=bool(snap.get("show_actions_on_complete", True)),
            offset_index=self._window_counter,
        )
        self._window_counter += 1
        self.progress_windows[job_id] = win
        win.update_from_job(snap)

    def show_all_progress_windows(self) -> None:
        for win in list(self.progress_windows.values()):
            if win.winfo_exists():
                win.deiconify()
                win.state("normal")
                win.lift()

    def _on_window_close(self) -> None:
        if self._is_quitting or not HAS_TRAY:
            self.quit_completely()
            return
        self.withdraw()
        if not self._tray_notified and self.tray_icon is not None:
            self._tray_notified = True
            try:
                self.tray_icon.notify(
                    "Running in background — downloads continue and Chrome button is always ready!",
                    APP_TITLE,
                )
            except Exception:
                pass

    def quit_completely(self) -> None:
        self._is_quitting = True
        with self.jobs_lock:
            for ev in self.cancel_events.values():
                ev.set()
        if self.bridge_server:
            try:
                self.bridge_server.shutdown()
            except Exception:
                pass
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
            self.tray_icon = None
        self.destroy()

    def _refresh_header_status(self) -> None:
        parts = []
        if self.ffmpeg_path:
            parts.append("FFmpeg: Ready" if self.ffprobe_path else "FFmpeg: Ready (Safe Mode)")
        else:
            parts.append("FFmpeg: Missing")
        if self.aria2_path and PREFER_ARIA2:
            parts.append("aria2c: ON")
        if self.bridge_server:
            parts.append(f"Chrome: {BRIDGE_PORT}")
        if HAS_TRAY:
            parts.append("Tray: ON")
        self.header_meta.configure(text="  ·  ".join(parts))

    def _load_brand_logo(self, size: int = 38):
        if Image is None:
            return None
        for fname in ("clipdesk_logo.png", "clipdesk.ico"):
            p = _asset_path(fname)
            if p is not None:
                try:
                    im = Image.open(str(p)).convert("RGBA").resize((size, size))
                    return ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))
                except Exception:
                    pass
        return None

    def _build_ui(self) -> None:
        # Root layout: 0=Header, 1=Toolbar, 2=URL Card, 3=Split(Sidebar + Table), 4=Footer
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # Hidden compatibility vars used by background features & Settings Hub
        self.smart_org_var = ctk.BooleanVar(value=DEFAULT_SMART_ORGANIZE)
        self.save_thumb_file_var = ctk.BooleanVar(value=False)
        self.after_action_var = ctk.BooleanVar(value=True)
        default_thread_label = (
            "32x Ultra" if DEFAULT_THREADS >= 32 else "16x Max" if DEFAULT_THREADS >= 16 else "8x Fast" if DEFAULT_THREADS >= 8 else "4x Fast" if DEFAULT_THREADS >= 4 else "1x Normal"
        )
        self.threads_var = ctk.StringVar(value=default_thread_label)
        self._bind_cfg_var("smart_org", self.smart_org_var, bool)
        self._bind_cfg_var("save_thumb_file", self.save_thumb_file_var, bool)
        self._bind_cfg_var("after_action", self.after_action_var, bool)
        self._bind_cfg_var("threads", self.threads_var, lambda s: max(1, min(32, int(str(s).split("x")[0].strip() or DEFAULT_THREADS))))

        # =====================================================================
        # ROW 0: TOP BRAND HEADER BAR
        # =====================================================================
        header = ctk.CTkFrame(self, fg_color="#0D131F", corner_radius=0, height=62)
        header.grid(row=0, column=0, padx=16, pady=(10, 4), sticky="ew")
        header.grid_columnconfigure(4, weight=1)

        self._logo_ctk_img = self._load_brand_logo(40)
        if self._logo_ctk_img is not None:
            ctk.CTkLabel(header, text="", image=self._logo_ctk_img).grid(row=0, column=0, rowspan=2, padx=(2, 10), pady=2)
        else:
            badge_cd = ctk.CTkFrame(header, width=40, height=40, corner_radius=9, fg_color="#1D4ED8")
            badge_cd.grid(row=0, column=0, rowspan=2, padx=(2, 10), pady=2)
            badge_cd.grid_propagate(False)
            ctk.CTkLabel(badge_cd, text="CD", font=ctk.CTkFont(size=16, weight="bold"), text_color="#FFFFFF").place(relx=0.5, rely=0.5, anchor="center")

        title_row = ctk.CTkFrame(header, fg_color="transparent")
        title_row.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(
            title_row,
            text="ClipDesk Pro",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#F8FAFC",
        ).pack(side="left")

        sub_row = ctk.CTkFrame(header, fg_color="transparent")
        sub_row.grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(
            sub_row,
            text="v3.5 — Creator & Media Downloader",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94A3B8",
        ).pack(side="left", padx=(0, 10))

        self.header_lic_pill = ctk.CTkButton(
            sub_row,
            text="● FULL PRO UNLOCKED",
            height=22,
            corner_radius=11,
            fg_color="#0F2D21",
            hover_color="#14532D",
            border_width=1,
            border_color="#16A34A",
            text_color="#4ADE80",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            command=self.open_settings_window,
        )
        self.header_lic_pill.pack(side="left", padx=(0, 6))

        self.header_pc_pill = ctk.CTkButton(
            sub_row,
            text="32x Turbo Engine",
            height=22,
            corner_radius=11,
            fg_color="#112240",
            hover_color="#1E3A8A",
            border_width=1,
            border_color="#2563EB",
            text_color="#60A5FA",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            command=self.open_settings_window,
        )
        self.header_pc_pill.pack(side="left")

        self.header_meta = ctk.CTkLabel(
            header,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#64748B",
        )
        self.header_meta.grid(row=0, column=4, rowspan=2, sticky="e", padx=4)
        self._refresh_header_status()

        # =====================================================================
        # ROW 1: COLORFUL PRO ACTION TOOLBAR
        # =====================================================================
        toolbar = ctk.CTkFrame(self, fg_color="#131B2B", border_width=1, border_color="#202D42", corner_radius=10)
        toolbar.grid(row=1, column=0, padx=16, pady=(2, 8), sticky="ew")

        tb_inner = ctk.CTkFrame(toolbar, fg_color="transparent")
        tb_inner.pack(fill="x", padx=10, pady=7)

        self._pro_tool_buttons: list[tuple[ctk.CTkButton, str]] = []

        def _tb_btn(txt: str, cmd, fg: str, hov: str, is_pro: bool = False):
            b = ctk.CTkButton(
                tb_inner,
                text=txt,
                height=32,
                corner_radius=7,
                fg_color=fg,
                hover_color=hov,
                text_color="#FFFFFF",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                command=cmd,
            )
            b.pack(side="left", padx=(0, 7))
            if is_pro:
                self._pro_tool_buttons.append((b, txt))
            return b

        _tb_btn("+ Add URL", self._focus_add_url, "#2563EB", "#1D4ED8")
        _tb_btn("Batch Queue", self.open_batch_window, "#0284C7", "#0369A1", is_pro=True)
        _tb_btn("▶ Resume All", self.resume_all_downloads, "#16A34A", "#15803D")
        _tb_btn("⏸ Pause All", self.pause_all_downloads, "#DC2626", "#B91C1C")
        _tb_btn("⇄ Video Converter", self.open_converter_window, "#7C3AED", "#6D28D9")
        _tb_btn("🕒 Scheduler", self.open_scheduler_window, "#D97706", "#B45309")
        _tb_btn("✂ Clip Cutter", self.open_clip_cutter_window, "#6366F1", "#4F46E5", is_pro=True)
        _tb_btn("▤ AI Subtitles", self.open_whisper_window, "#0F766E", "#115E59", is_pro=True)

        ctk.CTkButton(
            tb_inner,
            text="⚙ Settings",
            height=32,
            width=102,
            corner_radius=7,
            fg_color="#334155",
            hover_color="#475569",
            text_color="#F1F5F9",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.open_settings_window,
        ).pack(side="right")

        # =====================================================================
        # ROW 2: URL INPUT, QUALITY PILLS, SAVE FOLDER & CHECKBOXES CARD
        # =====================================================================
        url_card = ctk.CTkFrame(self, fg_color="#131B2B", border_width=1, border_color="#202D42", corner_radius=10)
        url_card.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")
        url_card.grid_columnconfigure(0, weight=1)

        # Row 2.0: Glowing URL bar + Paste & Analyze
        r_url = ctk.CTkFrame(url_card, fg_color="transparent")
        r_url.grid(row=0, column=0, padx=14, pady=(12, 8), sticky="ew")
        r_url.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(
            r_url,
            placeholder_text="Paste video / playlist / direct file URL (YouTube, TikTok, Instagram, Facebook, X)...",
            height=40,
            corner_radius=8,
            fg_color="#0B101B",
            border_width=2,
            border_color="#0EA5E9",
            text_color="#F8FAFC",
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.url_entry.bind("<Return>", lambda _e: self.start_download())

        self.detect_btn = ctk.CTkButton(
            r_url,
            text="Paste & Analyze",
            width=142,
            height=40,
            corner_radius=8,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.paste_and_analyze,
        )
        self.detect_btn.grid(row=0, column=1)

        # Row 2.1: Format Dropdown + Quick Quality Pills (720p / 1080p / 2K / 4K [Pro]) + Save Folder + Big Download CTA
        r_mid = ctk.CTkFrame(url_card, fg_color="transparent")
        r_mid.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="ew")
        r_mid.grid_columnconfigure(6, weight=1)

        self.format_var = ctk.StringVar(value=DEFAULT_FORMAT_LABEL)
        self.format_menu = ctk.CTkOptionMenu(
            r_mid,
            variable=self.format_var,
            values=list(FORMAT_MAP.keys()),
            width=210,
            height=36,
            corner_radius=7,
            fg_color="#1B2436",
            button_color="#26334A",
            button_hover_color="#334155",
            text_color="#E2E8F0",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_format_dropdown_change,
        )
        self.format_menu.grid(row=0, column=0, padx=(0, 10))

        # Quick Resolution Pills
        self._q_pills: dict[str, ctk.CTkButton] = {}
        pill_defs = [
            ("720p", "High Quality 720p (MP4)", "#1E293B", "#334155", "#CBD5E1"),
            ("1080p", "Full HD 1080p (MP4)", "#2563EB", "#1D4ED8", "#FFFFFF"),
            ("2K", "2K QHD 1440p 60fps [PRO]", "#1E293B", "#334155", "#CBD5E1"),
            ("4K [Pro]", "4K UHD 2160p 60fps HDR [PRO]", "#2B2212", "#423216", "#FBBF24"),
        ]
        for idx, (plabel, target_fmt, fg_c, hov_c, txt_c) in enumerate(pill_defs, start=1):
            pb = ctk.CTkButton(
                r_mid,
                text=plabel,
                width=52 if "4K" not in plabel else 74,
                height=34,
                corner_radius=7,
                fg_color=fg_c,
                hover_color=hov_c,
                border_width=1,
                border_color="#D97706" if "4K" in plabel else "#334155",
                text_color=txt_c,
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                command=lambda tf=target_fmt, pl=plabel: self._select_quality_pill(pl, tf),
            )
            pb.grid(row=0, column=idx, padx=(0, 5))
            self._q_pills[plabel] = pb

        # Folder Pill Selector
        folder_box = ctk.CTkFrame(r_mid, fg_color="#1B2436", border_width=1, border_color="#2D3B52", corner_radius=7, height=36)
        folder_box.grid(row=0, column=6, padx=(6, 10), sticky="ew")
        folder_box.grid_columnconfigure(0, weight=1)
        folder_box.grid_propagate(False)

        self.folder_label = ctk.CTkLabel(
            folder_box,
            text=f"📁 {self.save_dir}",
            anchor="w",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color="#CBD5E1",
        )
        self.folder_label.grid(row=0, column=0, padx=(10, 4), pady=4, sticky="ew")

        ctk.CTkButton(
            folder_box,
            text="▼",
            width=28,
            height=28,
            fg_color="transparent",
            hover_color="#26334A",
            text_color="#94A3B8",
            command=self.choose_folder,
        ).grid(row=0, column=1, padx=(0, 2))

        ctk.CTkButton(
            folder_box,
            text="📂",
            width=28,
            height=28,
            fg_color="transparent",
            hover_color="#26334A",
            text_color="#38BDF8",
            command=self.open_save_folder,
        ).grid(row=0, column=2, padx=(0, 4))

        # Primary Download CTA Button
        self.download_btn = ctk.CTkButton(
            r_mid,
            text="⬇ Download Video / Audio",
            width=205,
            height=40,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            text_color="#FFFFFF",
            command=self.start_download,
        )
        self.download_btn.grid(row=0, column=7, sticky="e")

        # Row 2.2: 5 Sleek Checkboxes Row
        r_chk = ctk.CTkFrame(url_card, fg_color="transparent")
        r_chk.grid(row=2, column=0, padx=14, pady=(0, 12), sticky="ew")

        self.clipboard_monitor_var = ctk.BooleanVar(value=DEFAULT_CLIPBOARD_MONITOR)
        ctk.CTkCheckBox(
            r_chk, text="Clipboard Auto-Monitor", variable=self.clipboard_monitor_var,
            checkbox_width=17, checkbox_height=17, fg_color="#2563EB", font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(side="left", padx=(0, 16))

        self.playlist_var = ctk.BooleanVar(value=DEFAULT_ALLOW_PLAYLISTS)
        ctk.CTkCheckBox(
            r_chk, text="Allow Playlists", variable=self.playlist_var,
            checkbox_width=17, checkbox_height=17, fg_color="#16A34A", font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(side="left", padx=(0, 16))

        self.popup_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            r_chk, text="IDM-Style Parallel Download Windows", variable=self.popup_var,
            checkbox_width=17, checkbox_height=17, fg_color="#0284C7", font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(side="left", padx=(0, 16))

        self.thumb_var = ctk.BooleanVar(value=DEFAULT_EMBED_THUMB)
        ctk.CTkCheckBox(
            r_chk, text="Embed Thumbnail", variable=self.thumb_var,
            checkbox_width=17, checkbox_height=17, fg_color="#16A34A", font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(side="left", padx=(0, 16))

        self.subs_var = ctk.BooleanVar(value=DEFAULT_SUBTITLES)
        ctk.CTkCheckBox(
            r_chk, text="Save Subtitles (.srt)", variable=self.subs_var,
            checkbox_width=17, checkbox_height=17, fg_color="#7C3AED", font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(side="left")
        self._bind_cfg_var("playlist", self.playlist_var, bool)
        self._bind_cfg_var("popup", self.popup_var, bool)
        self._bind_cfg_var("thumb", self.thumb_var, bool)
        self._bind_cfg_var("subs", self.subs_var, bool)

        # =====================================================================
        # ROW 3: MAIN SPLIT BODY (LEFT NAV SIDEBAR + RIGHT DOWNLOADS TABLE)
        # =====================================================================
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=3, column=0, padx=16, pady=(0, 8), sticky="nsew")
        body.grid_columnconfigure(0, weight=0, minsize=212)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # --- Left Navigation Sidebar ---
        self.sidebar = ctk.CTkFrame(body, width=212, fg_color="#131B2B", border_width=1, border_color="#202D42", corner_radius=10)
        self.sidebar.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(7, weight=1)

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._nav_badges: dict[str, ctk.CTkLabel] = {}
        nav_items = [
            ("all", "⬇  All Downloads", "#334155", "#E2E8F0"),
            ("downloading", "⬇  Downloading", "#1E3A8A", "#93C5FD"),
            ("completed", "✓  Completed", "#14532D", "#86EFAC"),
            ("paused", "⏸  Paused", "#78350F", "#FCD34D"),
            ("queued", "🕒 Queues & Scheduler", "", ""),
            ("videos", "🎞 Finished Videos", "", ""),
            ("audio", "🎵 Audio Extracted", "", ""),
        ]
        for r_i, (key, lbl, badge_bg, badge_fg) in enumerate(nav_items):
            row_f = ctk.CTkFrame(self.sidebar, fg_color="#1B263B" if key == "all" else "transparent", corner_radius=7)
            row_f.grid(row=r_i, column=0, padx=8, pady=(8 if r_i == 0 else 2, 2), sticky="ew")
            row_f.grid_columnconfigure(0, weight=1)
            btn = ctk.CTkButton(
                row_f,
                text=lbl,
                anchor="w",
                height=32,
                fg_color="transparent",
                hover_color="#1E293B",
                text_color="#F8FAFC" if key == "all" else "#94A3B8",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold" if key == "all" else "normal"),
                command=lambda k=key: self.set_filter_category(k),
            )
            btn.grid(row=0, column=0, sticky="ew")
            self._nav_buttons[key] = btn

            if badge_bg:
                bdg = ctk.CTkLabel(
                    row_f,
                    text="0",
                    width=26,
                    height=18,
                    corner_radius=9,
                    fg_color=badge_bg,
                    text_color=badge_fg,
                    font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
                )
                bdg.grid(row=0, column=1, padx=(0, 8))
                self._nav_badges[key] = bdg

        # Bottom-Left Mini Speed Graph & License Card
        speed_card = ctk.CTkFrame(self.sidebar, fg_color="#0F1623", border_width=1, border_color="#202D42", corner_radius=8)
        speed_card.grid(row=8, column=0, padx=10, pady=(4, 10), sticky="sew")
        speed_card.grid_columnconfigure(0, weight=1)

        sp_top = ctk.CTkFrame(speed_card, fg_color="transparent")
        sp_top.pack(fill="x", padx=10, pady=(8, 2))
        self.streams_label = ctk.CTkLabel(
            sp_top,
            text=f"{self._get_thread_count()}x IDM Turbo Streams",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color="#CBD5E1",
        )
        self.streams_label.pack(side="left")
        ctk.CTkButton(
            sp_top, text="⇄", width=22, height=18, fg_color="transparent", hover_color="#1E293B",
            text_color="#38BDF8", font=ctk.CTkFont(size=11, weight="bold"), command=self.open_settings_window,
        ).pack(side="right")

        self.speed_canvas = tk.Canvas(speed_card, height=44, bg="#0B101B", highlightthickness=0)
        self.speed_canvas.pack(fill="x", padx=10, pady=4)

        self.bw_limit_btn = ctk.CTkButton(
            speed_card,
            text="Bandwidth Limit: OFF",
            height=22,
            anchor="w",
            fg_color="transparent",
            hover_color="#1E293B",
            text_color="#94A3B8",
            font=ctk.CTkFont(family="Segoe UI", size=10),
            command=self._cycle_bandwidth_limit,
        )
        self.bw_limit_btn.pack(fill="x", padx=6, pady=(0, 4))

        self.sidebar_trial_lbl = ctk.CTkLabel(
            speed_card,
            text="Lifetime Pro Active",
            anchor="w",
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            text_color="#4ADE80",
        )
        self.sidebar_trial_lbl.pack(fill="x", padx=10, pady=(0, 8))

        # --- Right Main Downloads Table Card ---
        table_card = ctk.CTkFrame(body, fg_color="#131B2B", border_width=1, border_color="#202D42", corner_radius=10)
        table_card.grid(row=0, column=1, sticky="nsew")
        table_card.grid_columnconfigure(0, weight=1)
        table_card.grid_rowconfigure(1, weight=1)

        # Table Column Headers + Clear Cancelled CTA
        th = ctk.CTkFrame(table_card, fg_color="#182235", corner_radius=0, height=34)
        th.grid(row=0, column=0, padx=2, pady=(2, 0), sticky="ew")
        th.grid_columnconfigure(0, weight=4, minsize=210)
        th.grid_columnconfigure(1, weight=1, minsize=70)
        th.grid_columnconfigure(2, weight=3, minsize=185)
        th.grid_columnconfigure(3, weight=1, minsize=58)
        th.grid_columnconfigure(4, weight=2, minsize=255)

        for col_i, col_txt in enumerate(("Downloads", "Size", "Progress", "ETA", "Status / Actions")):
            ctk.CTkLabel(
                th,
                text=col_txt,
                anchor="w",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color="#94A3B8",
            ).grid(row=0, column=col_i, padx=(14 if col_i == 0 else 8, 8), pady=7, sticky="w")

        ctk.CTkButton(
            th,
            text="🗑 Clear Cancelled",
            height=24,
            width=118,
            corner_radius=6,
            fg_color="#3F1D24",
            hover_color="#DC2626",
            text_color="#FCA5A5",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            command=self.delete_cancelled_jobs_permanently,
        ).grid(row=0, column=4, padx=(0, 12), pady=5, sticky="e")

        self.table_scroll = ctk.CTkScrollableFrame(table_card, fg_color="transparent", corner_radius=0)
        self.table_scroll.grid(row=1, column=0, padx=4, pady=4, sticky="nsew")
        self.table_scroll.grid_columnconfigure(0, weight=1)

        self.empty_table_label = ctk.CTkLabel(
            self.table_scroll,
            text="No downloads in this view yet.\nPaste a URL above (or copy any video link) and click 'Download Video / Audio' — each download appears live here!",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#64748B",
            justify="center",
        )
        self.empty_table_label.grid(row=0, column=0, pady=68, padx=24)

        # Compatibility references kept so background log calls stay safe
        self.history_box = ctk.CTkTextbox(self, height=1, width=1)
        self.cancel_btn = ctk.CTkButton(self, text="Cancel")
        self.queue_badge = ctk.CTkLabel(self, text="")
        self.progress_bar = ctk.CTkProgressBar(self)
        self.metrics_label = ctk.CTkLabel(self, text="")

        # =====================================================================
        # ROW 4: BOTTOM STATUS FOOTER BAR
        # =====================================================================
        footer = ctk.CTkFrame(self, fg_color="#0A0F1A", corner_radius=0, height=34)
        footer.grid(row=4, column=0, padx=0, pady=0, sticky="ew")
        footer.grid_columnconfigure(1, weight=1)

        self.footer_dot = ctk.CTkLabel(footer, text="●", font=ctk.CTkFont(size=12), text_color="#22C55E")
        self.footer_dot.grid(row=0, column=0, padx=(16, 4), pady=6)

        self.status_label = ctk.CTkLabel(
            footer,
            text="Ready — each download opens its own IDM-style progress window",
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94A3B8",
        )
        self.status_label.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.footer_stats_label = ctk.CTkLabel(
            footer,
            text="Total Speed: 0 KB/s  |  Active: 0  |  Completed: 0",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color="#CBD5E1",
        )
        self.footer_stats_label.grid(row=0, column=2, padx=(0, 8))

        self.footer_lic_label = ctk.CTkButton(
            footer,
            text="Full Pro Edition",
            height=22,
            fg_color="transparent",
            hover_color="#1E293B",
            text_color="#4ADE80",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            command=self.open_settings_window,
        )
        self.footer_lic_label.grid(row=0, column=3, padx=(0, 6))

        self.copy_did_btn = ctk.CTkButton(
            footer,
            text="Open Downloads",
            height=22,
            fg_color="transparent",
            hover_color="#1E293B",
            text_color="#38BDF8",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            command=self.open_save_folder,
        )
        self.copy_did_btn.grid(row=0, column=4, padx=(0, 14))

    def _focus_add_url(self) -> None:
        self.url_entry.focus_set()
        if not self.url_entry.get().strip():
            self.paste_clipboard()

    def paste_and_analyze(self) -> None:
        try:
            clip = self.clipboard_get().strip()
        except Exception:
            clip = ""
        if is_valid_http_url(clip) and not self.url_entry.get().strip():
            self.url_entry.delete(0, tk.END)
            self.url_entry.insert(0, clip)
        if is_valid_http_url(self.url_entry.get().strip()):
            self.detect_url_resolutions()
        else:
            self.paste_clipboard()

    def _on_format_dropdown_change(self, chosen: str) -> None:
        low = (chosen or "").lower()
        for pl, key in (("720p", "720p"), ("1080p", "1080p"), ("1440p", "2K"), ("2k", "2K"), ("2160p", "4K [Pro]"), ("4k", "4K [Pro]"), ("4320p", "4K [Pro]")):
            if pl in low:
                self._highlight_quality_pill(key)
                break

    def _highlight_quality_pill(self, active_label: str) -> None:
        for lbl, btn in getattr(self, "_q_pills", {}).items():
            if lbl == active_label:
                btn.configure(fg_color="#2563EB", text_color="#FFFFFF", border_color="#3B82F6")
            elif "4K" in lbl:
                btn.configure(fg_color="#2B2212", text_color="#FBBF24", border_color="#D97706")
            else:
                btn.configure(fg_color="#1E293B", text_color="#CBD5E1", border_color="#334155")

    def _select_quality_pill(self, pill_label: str, target_fmt: str) -> None:
        if ("2K" in pill_label or "4K" in pill_label) and not is_pro_license():
            show_upgrade_pro_modal(self, f"{pill_label} Ultra-HD 60fps Download")
            return
        self.format_var.set(target_fmt)
        self._highlight_quality_pill(pill_label)

    def _cycle_bandwidth_limit(self) -> None:
        cycle = [0, 512, 1024, 2048, 5120]
        cur = self.speed_limit_kbps
        nxt = cycle[(cycle.index(cur) + 1) % len(cycle)] if cur in cycle else 0
        self.speed_limit_kbps = nxt
        lbl = "OFF" if nxt == 0 else self.get_speed_limit_label()
        self.bw_limit_btn.configure(text=f"Bandwidth Limit: {lbl}")
        self.log_history(f"SPEED LIMIT — {lbl}")

    def _update_stream_badge(self) -> None:
        if hasattr(self, "streams_label"):
            cnt = self._get_thread_count()
            self.streams_label.configure(text=f"{cnt}x IDM Turbo Streams")

    def open_settings_window(self) -> None:
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.lift(); self._settings_win.focus_force(); return
        self._settings_win = SettingsHubWindow(self)

    def pause_all_downloads(self) -> None:
        snaps = self.get_jobs_snapshot()
        cnt = 0
        for j in snaps:
            if j["status"] in ("queued", "connecting", "downloading"):
                self.toggle_pause_job(j["id"])
                cnt += 1
        if cnt:
            self.status_label.configure(text=f"Paused {cnt} active download(s).")

    def resume_all_downloads(self) -> None:
        snaps = self.get_jobs_snapshot()
        cnt = 0
        for j in snaps:
            if j["status"] == "paused":
                self.retry_job(j["id"])
                cnt += 1
        if cnt:
            self.status_label.configure(text=f"Resumed {cnt} paused download(s).")

    def quick_convert_job_mp3(self, job_id: str) -> None:
        with self.jobs_lock:
            fp = (self.jobs.get(job_id) or {}).get("file_path") or ""
        if fp and os.path.isfile(fp):
            self.open_converter_window(initial_files=[fp])
        else:
            self.open_converter_window()

    def set_filter_category(self, key: str) -> None:
        if key == "queued":
            self.active_filter = "all"
            if self.scheduled_items:
                self.open_scheduler_window()
        else:
            self.active_filter = key
        for k, btn in self._nav_buttons.items():
            parent = btn.master
            is_act = (k == self.active_filter)
            parent.configure(fg_color="#1B263B" if is_act else "transparent")
            btn.configure(
                text_color="#F8FAFC" if is_act else "#94A3B8",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold" if is_act else "normal"),
            )
        self._refresh_table_rows(self.get_jobs_snapshot(), force_rebuild=True)

    def _job_matches_filter(self, j: dict) -> bool:
        f = self.active_filter
        st = j.get("status", "")
        fp = (j.get("file_path") or "").lower()
        fmt = (j.get("format") or "").lower()
        if f == "downloading":
            return st in ("queued", "connecting", "downloading", "merging")
        if f == "completed":
            return st == "completed"
        if f == "paused":
            return st in ("paused", "cancelled", "error")
        if f == "videos":
            return st == "completed" and (not fp.endswith((".mp3", ".m4a", ".wav", ".opus"))) and ("mp3" not in fmt)
        if f == "audio":
            return st == "completed" and (fp.endswith((".mp3", ".m4a", ".wav", ".opus")) or "mp3" in fmt)
        return True

    def _refresh_table_rows(self, snaps: list[dict], force_rebuild: bool = False) -> None:
        filtered = [j for j in snaps if self._job_matches_filter(j)]
        ids_order = [j["id"] for j in filtered]

        if not filtered:
            for w_dict in list(self._table_row_widgets.values()):
                try:
                    w_dict["row"].destroy()
                except Exception:
                    pass
            self._table_row_widgets.clear()
            self._table_rendered_order = []
            self.empty_table_label.grid(row=0, column=0, pady=68, padx=24)
            return

        self.empty_table_label.grid_forget()

        if force_rebuild or ids_order != self._table_rendered_order:
            for w_dict in list(self._table_row_widgets.values()):
                try:
                    w_dict["row"].destroy()
                except Exception:
                    pass
            self._table_row_widgets.clear()
            self._table_rendered_order = ids_order

            for r_idx, j in enumerate(filtered):
                jid = j["id"]
                bg = "#172133" if r_idx % 2 == 0 else "#131C2B"
                row = ctk.CTkFrame(self.table_scroll, fg_color=bg, corner_radius=7, height=52)
                row.grid(row=r_idx, column=0, pady=3, padx=2, sticky="ew")
                row.grid_columnconfigure(0, weight=4, minsize=210)
                row.grid_columnconfigure(1, weight=1, minsize=70)
                row.grid_columnconfigure(2, weight=3, minsize=185)
                row.grid_columnconfigure(3, weight=1, minsize=58)
                row.grid_columnconfigure(4, weight=2, minsize=255)

                title_lbl = ctk.CTkLabel(
                    row, text=j["title"][:44], anchor="w",
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#F1F5F9",
                )
                title_lbl.grid(row=0, column=0, padx=(12, 8), pady=12, sticky="ew")

                size_lbl = ctk.CTkLabel(
                    row, text="--", anchor="w",
                    font=ctk.CTkFont(family="Consolas", size=11), text_color="#CBD5E1",
                )
                size_lbl.grid(row=0, column=1, padx=6, sticky="w")

                prog_box = ctk.CTkFrame(row, fg_color="transparent")
                prog_box.grid(row=0, column=2, padx=6, sticky="ew")
                prog_box.grid_columnconfigure(0, weight=1)
                pbar = ctk.CTkProgressBar(prog_box, height=11, corner_radius=4, fg_color="#233044", progress_color="#38BDF8")
                pbar.grid(row=0, column=0, sticky="ew", pady=(2, 2))
                pbar_sub = ctk.CTkLabel(
                    prog_box, text="0%", anchor="w",
                    font=ctk.CTkFont(family="Consolas", size=10), text_color="#94A3B8",
                )
                pbar_sub.grid(row=1, column=0, sticky="w")

                eta_lbl = ctk.CTkLabel(
                    row, text="--", anchor="w",
                    font=ctk.CTkFont(family="Consolas", size=11), text_color="#94A3B8",
                )
                eta_lbl.grid(row=0, column=3, padx=6, sticky="w")

                act_box = ctk.CTkFrame(row, fg_color="transparent")
                act_box.grid(row=0, column=4, padx=(6, 10), sticky="e")

                status_pill = ctk.CTkButton(
                    act_box, text="Queued", height=26, corner_radius=6, width=116,
                    fg_color="#1E3A8A", hover_color="#2563EB", text_color="#DBEAFE",
                    font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
                    command=lambda _id=jid: self.toggle_pause_job(_id),
                )
                status_pill.pack(side="left", padx=(0, 5))

                extra_btn = ctk.CTkButton(
                    act_box, text="⏸", height=26, corner_radius=6, width=34,
                    fg_color="#26334A", hover_color="#334155", text_color="#F8FAFC",
                    font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
                    command=lambda _id=jid: self.toggle_pause_job(_id),
                )
                extra_btn.pack(side="left", padx=(0, 4))

                folder_btn = ctk.CTkButton(
                    act_box, text="📁", height=26, corner_radius=6, width=28,
                    fg_color="#26334A", hover_color="#334155", text_color="#CBD5E1",
                    font=ctk.CTkFont(size=11),
                    command=lambda _id=jid: self.reveal_job_file(_id),
                )
                folder_btn.pack(side="left", padx=(0, 4))

                del_btn = ctk.CTkButton(
                    act_box, text="🗑", height=26, corner_radius=6, width=28,
                    fg_color="#3F1D24", hover_color="#DC2626", text_color="#FCA5A5",
                    font=ctk.CTkFont(size=11, weight="bold"),
                    command=lambda _id=jid: self.delete_job_permanently(_id),
                )
                del_btn.pack(side="left")

                for _w in (row, title_lbl, size_lbl, eta_lbl, pbar_sub):
                    _w.bind("<Button-3>", lambda e, _id=jid: self._show_job_context_menu(e, _id))
                    _w.bind("<Double-Button-1>", lambda _e, _id=jid: self.focus_job_window(_id))

                self._table_row_widgets[jid] = {
                    "row": row,
                    "title": title_lbl,
                    "size": size_lbl,
                    "pbar": pbar,
                    "sub": pbar_sub,
                    "eta": eta_lbl,
                    "pill": status_pill,
                    "extra": extra_btn,
                    "folder": folder_btn,
                    "delete": del_btn,
                    "last_sig": None,
                }

        for j in filtered:
            jid = j["id"]
            wd = self._table_row_widgets.get(jid)
            if not wd:
                continue
            st = j.get("status", "queued")
            pct = float(j.get("progress") or 0.0)
            tot = int(j.get("total_bytes") or 0)
            spd = float(j.get("speed_bps") or 0.0)
            eta = j.get("eta_seconds")
            title_s = (j.get("title") or "Untitled")[:44]
            sig = (st, round(pct, 1), tot, round(spd, 0), eta, title_s)
            if sig == wd["last_sig"]:
                continue
            wd["last_sig"] = sig

            wd["title"].configure(text=title_s)
            wd["size"].configure(text=format_bytes(tot) if tot > 0 else "--")
            wd["pbar"].set(min(1.0, max(0.0, pct / 100.0)))

            if st == "completed":
                wd["pbar"].configure(progress_color="#22C55E")
                wd["sub"].configure(text="100% Completed", text_color="#86EFAC")
                wd["eta"].configure(text="--")
                wd["pill"].configure(
                    text="✓ Finished", width=82, fg_color="#166534", hover_color="#15803D",
                    text_color="#DCFCE7", command=lambda _id=jid: self.open_job_file(_id),
                )
                is_audio = (j.get("file_path") or "").lower().endswith((".mp3", ".m4a", ".wav")) or ("mp3" in (j.get("format") or "").lower())
                if is_audio:
                    wd["extra"].configure(
                        text="▶", width=32, fg_color="#26334A", hover_color="#334155",
                        command=lambda _id=jid: self.open_job_file(_id),
                    )
                else:
                    wd["extra"].configure(
                        text="Convert to MP3", width=98, fg_color="#7C3AED", hover_color="#6D28D9",
                        command=lambda _id=jid: self.quick_convert_job_mp3(_id),
                    )
                wd["folder"].configure(command=lambda _id=jid: self.reveal_job_file(_id))
            elif st == "paused":
                wd["pbar"].configure(progress_color="#F59E0B")
                wd["sub"].configure(text=f"{int(pct)}% — Paused", text_color="#FCD34D")
                wd["eta"].configure(text="--")
                wd["pill"].configure(
                    text="Paused", width=86, fg_color="#78350F", hover_color="#92400E",
                    text_color="#FDE68A", command=lambda _id=jid: self.retry_job(_id),
                )
                wd["extra"].configure(
                    text="▶ Resume", width=74, fg_color="#26334A", hover_color="#16A34A",
                    command=lambda _id=jid: self.retry_job(_id),
                )
            elif st in ("error", "cancelled"):
                wd["pbar"].configure(progress_color="#EF4444")
                wd["sub"].configure(text=f"{st.title()} — {(j.get('error') or '')[:26]}", text_color="#FCA5A5")
                wd["eta"].configure(text="--")
                wd["pill"].configure(
                    text="Error" if st == "error" else "Cancelled", width=86, fg_color="#7F1D1D", hover_color="#991B1B",
                    text_color="#FECACA", command=lambda _id=jid: self.retry_job(_id),
                )
                wd["extra"].configure(
                    text="↻ Retry", width=70, fg_color="#26334A", hover_color="#2563EB",
                    command=lambda _id=jid: self.retry_job(_id),
                )
            else:
                wd["pbar"].configure(progress_color="#38BDF8")
                spd_txt = format_speed(spd) if spd > 0 else st.title()
                wd["sub"].configure(text=f"{int(pct)}% — {spd_txt}", text_color="#93C5FD")
                wd["eta"].configure(text=format_eta(eta) if eta else "--")
                th_lbl = j.get("engine") or "Downloading"
                pill_txt = f"Downloading ({th_lbl})" if st == "downloading" else st.title()
                wd["pill"].configure(
                    text=pill_txt[:24], width=136, fg_color="#1E3A8A", hover_color="#1D4ED8",
                    text_color="#DBEAFE", command=lambda _id=jid: self.focus_job_window(_id),
                )
                wd["extra"].configure(
                    text="⏸", width=34, fg_color="#26334A", hover_color="#DC2626",
                    command=lambda _id=jid: self.toggle_pause_job(_id),
                )

    def _draw_sparkline(self, total_speed_bps: float) -> None:
        if not hasattr(self, "speed_canvas") or not self.speed_canvas.winfo_exists():
            return
        self._speed_history.append(max(0.0, total_speed_bps))
        if len(self._speed_history) > 26:
            self._speed_history = self._speed_history[-26:]
        c = self.speed_canvas
        c.delete("all")
        w = max(140, c.winfo_width())
        h = max(36, c.winfo_height())
        peak = max(1024.0 * 512.0, max(self._speed_history))
        pts = []
        n = len(self._speed_history)
        for i, val in enumerate(self._speed_history):
            x = int(i * (w - 4) / max(1, n - 1)) + 2
            y = int(h - 6 - ((val / peak) * (h - 14)))
            pts.append((x, y))
        if len(pts) >= 2:
            flat = [coord for xy in pts for coord in xy]
            c.create_line(*flat, fill="#10B981", width=2, smooth=True)
            poly = [pts[0][0], h - 2] + flat + [pts[-1][0], h - 2]
            c.create_polygon(*poly, fill="#0D3B32", outline="")
            c.create_line(*flat, fill="#34D399", width=2, smooth=True)

    def log_history(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        try:
            if hasattr(self, "history_box") and self.history_box.winfo_exists():
                self.history_box.configure(state="normal")
                self.history_box.insert("end", f"[{timestamp}] {message}\n")
                self.history_box.see("end")
                self.history_box.configure(state="disabled")
        except Exception:
            pass

    def get_jobs_snapshot(self) -> list[dict]:
        with self.jobs_lock:
            out = []
            for jid in reversed(self.job_order[-20:]):
                job = self.jobs.get(jid)
                if job:
                    out.append(dict(job))
            return out

    def _update_job(self, job_id: str, **fields) -> dict | None:
        with self.jobs_lock:
            job = self.jobs.get(job_id)
            if not job:
                return None
            job.update(fields)
            total = max(0, int(job.get("total_bytes") or 0))
            done = max(0, int(job.get("downloaded_bytes") or 0))
            job["remaining_bytes"] = max(0, total - done) if total > 0 else 0
            snap = dict(job)

        if not self._is_quitting:
            def _push() -> None:
                win = self.progress_windows.get(job_id)
                if win and win.winfo_exists():
                    win.update_from_job(snap)

            self.after(0, _push)
        return snap

    def _tick_ui_summary(self) -> None:
        if self._is_quitting:
            return
        with self.jobs_lock:
            all_snaps = [dict(self.jobs[jid]) for jid in reversed(self.job_order) if jid in self.jobs]

        active = [j for j in all_snaps if j["status"] in ("queued", "connecting", "downloading", "merging")]
        completed = [j for j in all_snaps if j["status"] == "completed"]
        paused = [j for j in all_snaps if j["status"] in ("paused", "cancelled", "error")]

        if hasattr(self, "_nav_badges"):
            self._nav_badges["all"].configure(text=str(len(all_snaps)))
            self._nav_badges["downloading"].configure(text=str(len(active)))
            self._nav_badges["completed"].configure(text=str(len(completed)))
            self._nav_badges["paused"].configure(text=str(len(paused)))

        total_speed = sum(float(j.get("speed_bps") or 0) for j in active)
        self._draw_sparkline(total_speed)
        self._refresh_table_rows(all_snaps)

        if hasattr(self, "footer_stats_label"):
            self.footer_stats_label.configure(
                text=f"Total Speed: {format_speed(total_speed)}  |  Active: {len(active)}  |  Completed: {len(completed)}"
            )

        if active:
            if len(active) == 1:
                self.status_label.configure(text=f"Downloading: {active[0]['title'][:58]}")
            else:
                self.status_label.configure(text=f"Downloading {len(active)} files simultaneously...")
        self.after(350, self._tick_ui_summary)

    def paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get().strip()
            if text:
                self.url_entry.delete(0, tk.END)
                self.url_entry.insert(0, text)
        except tk.TclError:
            pass

    def choose_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.save_dir)
        if selected:
            self.save_dir = selected
            self.folder_label.configure(text=f"📁 {self.save_dir}")

    def open_save_folder(self) -> None:
        os.makedirs(self.save_dir, exist_ok=True)
        if os.name == "nt":
            os.startfile(self.save_dir)

    def _bind_cfg_var(self, key: str, var, transform=None) -> None:
        def _sync(*_args) -> None:
            try:
                val = var.get()
                if transform:
                    val = transform(val)
                self._cfg[key] = val
                if key == "threads":
                    self._cached_threads = int(val)
                elif key == "after_action":
                    self._cached_after_action = bool(val)
            except Exception:
                pass

        _sync()
        try:
            var.trace_add("write", _sync)
        except Exception:
            pass

    def _get_thread_count(self) -> int:
        if threading.current_thread() is not threading.main_thread():
            return int(self._cfg.get("threads", self._cached_threads))
        try:
            raw = self.threads_var.get().split("x")[0].strip()
            val = max(1, min(32, int(raw)))
            self._cfg["threads"] = val
            self._cached_threads = val
            return val
        except Exception:
            return int(self._cfg.get("threads", self._cached_threads))

    def detect_url_resolutions(self) -> None:
        url = self.url_entry.get().strip()
        if not is_valid_http_url(url):
            messagebox.showwarning(APP_TITLE, "Please paste a valid http/https video link first.")
            return
        self.detect_btn.configure(state="disabled", text="Detecting...")
        self.status_label.configure(text="Analyzing page for available video resolutions...")

        def _worker() -> None:
            res = probe_video_formats(url, self.ffmpeg_path)

            def _apply() -> None:
                self.detect_btn.configure(state="normal", text="Detect Quality")
                if not res.get("ok"):
                    err = res.get("error") or "Could not detect resolutions"
                    self.status_label.configure(text=f"Detect note: {err}")
                    self.log_history(f"DETECT — {err}")
                    return
                labels = [r["label"] for r in res.get("resolutions") or []]
                if labels:
                    self.format_menu.configure(values=labels)
                    self.format_var.set(labels[0])
                orig = res.get("original_height")
                plat = res.get("platform") or "Web"
                title = res.get("title") or "Video"
                orig_txt = f"{orig}p original" if orig else "direct/best"
                self.status_label.configure(text=f"Detected [{plat}]: {title[:48]} ({orig_txt})")
                self.log_history(f"DETECT [{plat}] — {len(labels)} options ({orig_txt}) — {title[:60]}")

            if not self._is_quitting:
                self.after(0, _apply)

        threading.Thread(target=_worker, daemon=True).start()

    def open_job_file(self, job_id: str) -> bool:
        with self.jobs_lock:
            fp = (self.jobs.get(job_id) or {}).get("file_path") or ""
        if fp and os.path.exists(fp):
            return open_file_native(fp)
        self.after(0, self.open_save_folder)
        return False

    def reveal_job_file(self, job_id: str) -> bool:
        with self.jobs_lock:
            fp = (self.jobs.get(job_id) or {}).get("file_path") or ""
        return reveal_file_in_explorer(fp, self.save_dir)

    def set_job_after_action(self, job_id: str, show_actions: bool) -> bool:
        with self.jobs_lock:
            if job_id not in self.jobs:
                return False
            self.jobs[job_id]["show_actions_on_complete"] = bool(show_actions)
            snap = dict(self.jobs[job_id])
        win = self.progress_windows.get(job_id)
        if win and win.winfo_exists():
            self.after(0, lambda w=win, s=snap: w.update_from_job(s))
        return True

    def _spawn_download_job(
        self,
        url: str,
        fmt_label: str,
        source: str,
        title_hint: str = "",
        show_actions: bool | None = None,
        is_direct_file: bool = False,
        filename_hint: str = "",
        referer: str = "",
    ) -> str:
        job_id = uuid.uuid4().hex[:10]
        threads = self._get_thread_count()
        initial_title = (
            filename_hint.strip()
            or title_hint.strip()
            or url.replace("https://", "").replace("http://", "")[:68]
        )
        direct_mode = bool(is_direct_file or is_direct_download_url(url))
        display_fmt = "Direct File" if direct_mode else fmt_label
        is_yt_job = ("youtube.com" in url.lower()) or ("youtu.be" in url.lower())
        engine_label = (
            f"{min(32, threads)}x HTTP"
            if direct_mode
            else (f"aria2c {threads}x" if (self.aria2_path and PREFER_ARIA2 and not is_yt_job) else f"{threads}x parallel")
        )
        want_actions = bool(self._cfg.get("after_action", True)) if show_actions is None else bool(show_actions)

        cancel_ev = threading.Event()
        record = {
            "id": job_id,
            "url": url,
            "title": initial_title,
            "format": display_fmt,
            "source": source,
            "status": "queued",
            "progress": 0.0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "remaining_bytes": 0,
            "speed_bps": 0.0,
            "eta_seconds": None,
            "engine": engine_label,
            "resumable": True,
            "file_path": "",
            "warning": "",
            "error": "",
            "show_actions_on_complete": want_actions,
            "created_at": datetime.now().strftime("%H:%M:%S"),
        }

        with self.jobs_lock:
            self.jobs[job_id] = record
            self.job_order.append(job_id)
            self.cancel_events[job_id] = cancel_ev
            if len(self.job_order) > 50:
                old_id = self.job_order.pop(0)
                if self.jobs.get(old_id, {}).get("status") not in ("queued", "connecting", "downloading", "merging"):
                    self.jobs.pop(old_id, None)
                    self.cancel_events.pop(old_id, None)

        def _open_ui() -> None:
            self.log_history(f"START [{source}] ({display_fmt}) — {initial_title}")
            if self.popup_var.get():
                win = DownloadProgressWindow(
                    self,
                    job_id=job_id,
                    title=initial_title,
                    url=url,
                    fmt_label=display_fmt,
                    show_actions_on_complete=want_actions,
                    offset_index=self._window_counter,
                )
                self._window_counter += 1
                self.progress_windows[job_id] = win

        self.after(0, _open_ui)

        worker = threading.Thread(
            target=self._run_job_thread,
            args=(job_id, url, fmt_label, threads, cancel_ev, direct_mode, filename_hint, referer),
            daemon=True,
        )
        worker.start()
        return job_id

    def enqueue_from_chrome(
        self, url: str, fmt_label: str, title_hint: str = "", show_actions: bool = True
    ) -> str:
        return self._spawn_download_job(
            url, fmt_label, "Chrome", title_hint, show_actions=show_actions
        )

    def enqueue_direct_file_from_chrome(
        self, url: str, filename_hint: str = "", referer: str = "", show_actions: bool = True
    ) -> str:
        return self._spawn_download_job(
            url,
            "Direct File",
            "Chrome File",
            filename_hint,
            show_actions=show_actions,
            is_direct_file=True,
            filename_hint=filename_hint,
            referer=referer,
        )

    def get_speed_limit_label(self) -> str:
        mapping = {0: "Unlimited", 256: "256 KB/s", 512: "512 KB/s", 1024: "1 MB/s", 2048: "2 MB/s", 5120: "5 MB/s"}
        return mapping.get(self.speed_limit_kbps, "Unlimited")

    def set_speed_limit_from_label(self, label: str) -> None:
        rev = {"Unlimited": 0, "256 KB/s": 256, "512 KB/s": 512, "1 MB/s": 1024, "2 MB/s": 2048, "5 MB/s": 5120}
        self.speed_limit_kbps = rev.get(label, 0)
        self.log_history(f"SPEED LIMIT — set to {label}")

    def toggle_pause_job(self, job_id: str) -> None:
        with self.jobs_lock:
            job = self.jobs.get(job_id)
            ev = self.cancel_events.get(job_id)
        if not job:
            return
        if job["status"] in ("queued", "connecting", "downloading"):
            self.paused_jobs.add(job_id)
            if ev:
                ev.set()
            self._update_job(job_id, status="paused", speed_bps=0.0, eta_seconds=None)
            self.log_history(f"PAUSED — {job.get('title', job_id)} (partial file preserved for resume)")
        elif job["status"] in ("paused", "error", "cancelled"):
            self.retry_job(job_id)

    def retry_job(self, job_id: str) -> None:
        with self.jobs_lock:
            old = self.jobs.get(job_id)
        if not old:
            return
        self.paused_jobs.discard(job_id)
        url = old["url"]
        fmt_label = old["format"]
        self.log_history(f"RESUME/RETRY — {old.get('title', url)}")
        self._spawn_download_job(
            url,
            fmt_label,
            old.get("source", "Retry"),
            old.get("title", ""),
            show_actions=bool(old.get("show_actions_on_complete", True)),
            is_direct_file=(fmt_label == "Direct File"),
        )

    def start_download(self) -> None:
        url = self.url_entry.get().strip()
        if not is_valid_http_url(url):
            messagebox.showwarning(APP_TITLE, "Please paste a valid http/https video or file URL first.")
            return

        fmt_label = self.format_var.get()
        resolved_label, fmt_cfg = resolve_format_cfg(fmt_label)
        if fmt_cfg["audio"] and not self.ffmpeg_path:
            messagebox.showinfo(
                APP_TITLE,
                "FFmpeg is needed to convert audio to MP3.\n"
                "Re-run START_CLIPDESK.bat first, then restart.",
            )
            return

        _, _chk_cfg = resolve_format_cfg(fmt_label)
        if not is_pro_license():
            if _chk_cfg.get("pro") or int(_chk_cfg.get("height") or 0) > 1080:
                show_upgrade_pro_modal(self, "4K / 8K & 60fps HDR Download")
                return
            if self.playlist_var.get() and ("list=" in url.lower() or "/playlist" in url.lower()):
                show_upgrade_pro_modal(self, "Full Playlist & Channel Download")
                return
        self.url_entry.delete(0, tk.END)
        self._spawn_download_job(url, resolved_label, "App", "")

    def cancel_job(self, job_id: str) -> bool:
        with self.jobs_lock:
            ev = self.cancel_events.get(job_id)
            job = self.jobs.get(job_id)
        if not ev or not job:
            return False
        self.paused_jobs.discard(job_id)
        ev.set()
        if job["status"] in ("queued", "connecting", "paused"):
            self._update_job(job_id, status="cancelled", speed_bps=0.0, eta_seconds=None)
        return True

    def _register_job_file(self, job_id: str, path: str) -> None:
        if not path:
            return
        with self.jobs_lock:
            lst = self.job_tracked_files.setdefault(job_id, [])
            if path not in lst:
                lst.append(path)

    def _erase_job_files_on_disk(self, paths: list[str], save_dir: str, title_hint: str) -> None:
        """Delete finished file, .part, .aria2, .ytdl & fragment files with brief retry for Windows locks."""
        candidates: set[str] = set()
        for p in paths:
            if not p:
                continue
            candidates.add(p)
            for ext in (".part", ".aria2", ".ytdl", ".temp"):
                candidates.add(p + ext)
            base_no_ext = os.path.splitext(p)[0]
            for ext in (".part", ".aria2", ".ytdl", ".temp", ".webp", ".jpg", ".png"):
                candidates.add(base_no_ext + ext)

        # Catch fragment sidecars like "Title.mp4.part-Frag1"
        dirs_to_scan = {os.path.dirname(p) for p in paths if p and os.path.dirname(p)}
        if save_dir:
            dirs_to_scan.add(save_dir)
        prefixes = {os.path.basename(p) for p in paths if p}
        for d in dirs_to_scan:
            if not os.path.isdir(d):
                continue
            try:
                for entry in os.scandir(d):
                    if not entry.is_file():
                        continue
                    nm = entry.name
                    if any(nm.startswith(pref) and any(s in nm for s in (".part", ".aria2", ".ytdl", ".temp")) for pref in prefixes):
                        candidates.add(entry.path)
            except Exception:
                pass

        remaining = [p for p in candidates if p and os.path.exists(p)]
        for _attempt in range(10):
            if not remaining:
                break
            still_locked = []
            for fp in remaining:
                try:
                    if os.path.exists(fp):
                        os.remove(fp)
                except Exception:
                    if os.path.exists(fp):
                        still_locked.append(fp)
            remaining = still_locked
            if remaining:
                time.sleep(0.25)

    def delete_job_permanently(self, job_id: str) -> bool:
        """Stop (if active), permanently delete file & .part data from disk, close window, and remove row."""
        with self.jobs_lock:
            job = self.jobs.get(job_id)
            ev = self.cancel_events.pop(job_id, None)
            tracked = list(self.job_tracked_files.pop(job_id, []))
            if not job and not ev:
                return False
            self.deleted_jobs.add(job_id)
            self.paused_jobs.discard(job_id)
            self.jobs.pop(job_id, None)
            if job_id in self.job_order:
                self.job_order.remove(job_id)

        if ev:
            ev.set()

        fp = (job or {}).get("file_path") or ""
        if fp:
            tracked.append(fp)
        title = (job or {}).get("title") or job_id

        win = self.progress_windows.pop(job_id, None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass

        def _do_erase() -> None:
            self._erase_job_files_on_disk(tracked, self.save_dir, title)

        threading.Thread(target=_do_erase, daemon=True).start()
        self.log_history(f"PERMANENTLY DELETED — {title}")
        self.status_label.configure(text=f"Permanently deleted: {title[:56]}")
        with self.jobs_lock:
            snaps = [dict(self.jobs[j]) for j in reversed(self.job_order) if j in self.jobs]
        self._refresh_table_rows(snaps, force_rebuild=True)
        return True

    def delete_cancelled_jobs_permanently(self) -> int:
        with self.jobs_lock:
            targets = [
                jid for jid in list(self.job_order)
                if (self.jobs.get(jid) or {}).get("status") in ("cancelled", "error")
            ]
        for jid in targets:
            self.delete_job_permanently(jid)
        if targets:
            self.status_label.configure(text=f"Permanently deleted {len(targets)} cancelled/failed download(s).")
        else:
            self.status_label.configure(text="No cancelled/failed downloads to delete.")
        return len(targets)

    def _show_job_context_menu(self, event, job_id: str) -> None:
        menu = tk.Menu(self, tearoff=0, bg="#162032", fg="#F8FAFC", activebackground="#2563EB", activeforeground="#FFFFFF")
        with self.jobs_lock:
            st = (self.jobs.get(job_id) or {}).get("status", "")
        menu.add_command(label="Open Progress Window", command=lambda: self.focus_job_window(job_id))
        if st in ("queued", "connecting", "downloading"):
            menu.add_command(label="Pause Download", command=lambda: self.toggle_pause_job(job_id))
            menu.add_command(label="Cancel Download", command=lambda: self.cancel_job(job_id))
        elif st in ("paused", "cancelled", "error"):
            menu.add_command(label="Resume / Retry", command=lambda: self.retry_job(job_id))
        elif st == "completed":
            menu.add_command(label="Open File", command=lambda: self.open_job_file(job_id))
            menu.add_command(label="Open Folder", command=lambda: self.reveal_job_file(job_id))
        menu.add_separator()
        menu.add_command(label="🗑 Permanently Delete (Remove + Erase File)", command=lambda: self.delete_job_permanently(job_id))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def cancel_all_downloads(self) -> None:
        with self.jobs_lock:
            ids = list(self.cancel_events.keys())
        for jid in ids:
            self.cancel_job(jid)
        self.status_label.configure(text="Cancelling active downloads...")

    def _build_ydl_opts(
        self,
        job_id: str,
        fmt_cfg: dict,
        threads: int,
        cancel_ev: threading.Event,
        tracked_files: list[str],
        use_sort: bool = True,
        player_clients: list[str] | None = None,
        allow_aria2: bool = True,
        allow_embed_thumb: bool = True,
        use_ytdlp_mp3_pp: bool = True,
        target_dir: str | None = None,
    ) -> dict:
        has_ff = bool(self.ffmpeg_path)
        has_probe = bool(self.ffprobe_path)
        # CRITICAL FIX: EmbedThumbnail requires ffprobe+ffmpeg (or mutagen).
        # imageio-ffmpeg ONLY ships ffmpeg.exe (no ffprobe.exe), which caused the
        # 99.5% "Unable to embed using ffprobe & ffmpeg" crash!
        can_embed = bool(allow_embed_thumb and self._cfg.get("thumb", True) and has_ff and (has_probe or HAS_MUTAGEN))

        postprocessors = []
        if fmt_cfg["audio"] and has_ff and use_ytdlp_mp3_pp and has_probe:
            postprocessors.append(
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": fmt_cfg["bitrate"] or "192",
                }
            )
        if can_embed:
            postprocessors.append({"key": "EmbedThumbnail"})

        if fmt_cfg["audio"]:
            fmt_selector = "bestaudio/best"
        elif has_ff:
            fmt_selector = "bv*+ba/b/best"
        else:
            fmt_selector = "b/best"

        last_push = [0.0]

        def hook(data: dict) -> None:
            if cancel_ev.is_set() or self._is_quitting:
                raise DownloadCancelled("Cancelled by user")

            status = data.get("status")
            fname = data.get("filename") or ""
            if fname and fname not in tracked_files:
                tracked_files.append(fname)
                self._register_job_file(job_id, fname)

            if status == "downloading":
                now = time.monotonic()
                if now - last_push[0] < 0.18:
                    return
                last_push[0] = now

                downloaded = int(data.get("downloaded_bytes") or 0)
                total = int(data.get("total_bytes") or data.get("total_bytes_estimate") or 0)
                speed = float(data.get("speed") or 0.0)
                eta = data.get("eta")
                pct = (downloaded / total * 100.0) if total > 0 else 0.0
                if eta is None and total > 0 and speed > 0:
                    eta = max(0.0, (total - downloaded) / speed)
                info_dict = data.get("info_dict") or {}
                title_update = info_dict.get("title") or os.path.basename(fname)

                fields = {
                    "status": "downloading",
                    "progress": round(min(99.9, max(0.0, pct)), 2),
                    "downloaded_bytes": downloaded,
                    "total_bytes": total,
                    "speed_bps": speed,
                    "eta_seconds": float(eta) if eta is not None else None,
                }
                if title_update:
                    fields["title"] = str(title_update)[:120]
                self._update_job(job_id, **fields)

            elif status == "finished":
                total = int(data.get("total_bytes") or data.get("downloaded_bytes") or 0)
                if fname and os.path.exists(fname):
                    tracked_files.append(fname)
                self._update_job(
                    job_id,
                    status="merging",
                    progress=99.5,
                    downloaded_bytes=total,
                    total_bytes=total,
                    speed_bps=0.0,
                    eta_seconds=1.0,
                )

        def pp_hook(data: dict) -> None:
            fp = (data.get("info_dict") or {}).get("filepath") or ""
            if fp and os.path.exists(fp):
                tracked_files.append(fp)

        opts: dict = {
            "format": fmt_selector,
            "outtmpl": os.path.join(target_dir or self.save_dir, "%(title).150s.%(ext)s"),
            "noplaylist": not bool(self._cfg.get("playlist", False)),
            "concurrent_fragment_downloads": max(24, threads),
            "http_chunk_size": 4 * 1024 * 1024,   # 4 MB segmented chunks bypass single-stream CDN throttling
            "throttledratelimit": 128 * 1024,     # Auto-switch/retry if CDN throttles below 128 KB/s
            "source_address": "0.0.0.0",          # Force IPv4 (eliminates 15-21s Windows IPv6 stall)
            "geo_bypass": True,
            "buffersize": 2 * 1024 * 1024,        # 2 MB high-throughput socket buffer
            "socket_timeout": 10,
            "retries": 8,
            "fragment_retries": 10,
            "file_access_retries": 5,
            "continuedl": True,                   # Auto-resume large files
            "nopart": False,
            "noprogress": True,                   # Zero console overhead
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
            "postprocessors": postprocessors,
            "writethumbnail": bool(can_embed or self._cfg.get("save_thumb_file", False)),
            "writesubtitles": bool(self._cfg.get("subs", False) and not fmt_cfg["audio"]),
            "writeautomaticsub": bool(self._cfg.get("subs", False) and not fmt_cfg["audio"]),
            "subtitleslangs": ["en.*", "ur.*"],
            "quiet": True,
            "no_warnings": True,
            "windowsfilenames": True,
        }

        if use_sort and fmt_cfg.get("sort"):
            opts["format_sort"] = list(fmt_cfg["sort"])

        if has_ff and self.ffmpeg_path:
            opts["ffmpeg_location"] = self.ffmpeg_path
            if not fmt_cfg["audio"]:
                opts["merge_output_format"] = fmt_cfg.get("merge_ext", "mp4")
        self._apply_cookie_opts(opts)

        if player_clients:
            opts["extractor_args"] = {"youtube": {"player_client": player_clients}}

        if self.speed_limit_kbps > 0:
            opts["ratelimit"] = int(self.speed_limit_kbps * 1024)

        if allow_aria2 and PREFER_ARIA2 and self.aria2_path and self.speed_limit_kbps == 0:
            x_conns = str(min(16, max(16, threads)))
            s_conns = str(max(16, min(32, threads)))
            opts["external_downloader"] = {"http": self.aria2_path, "https": self.aria2_path}
            opts["external_downloader_args"] = {
                "aria2c": [
                    f"-x{x_conns}",
                    f"-s{s_conns}",
                    f"--max-connection-per-server={x_conns}",
                    "-k1M",
                    "--min-split-size=1M",
                    "--stream-piece-selector=geom",
                    "--optimize-concurrent-downloads=true",
                    "--disk-cache=64M",
                    "--disable-ipv6=true",
                    "--connect-timeout=6",
                    "--dns-timeout=4",
                    "--continue=true",
                    "--file-allocation=none",
                    "--retry-wait=1",
                    "--max-tries=10",
                    "--summary-interval=0",
                ]
            }

        return opts

    def _find_saved_media_file(self, tracked_files: list[str], started_ts: float, search_dir: str | None = None) -> str:
        """Locate the finished media file safely without deleting valid downloads."""
        media_exts = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".mp3", ".m4a", ".opus", ".ogg", ".wav", ".flv"}
        # 1. Check tracked paths in reverse order (final merged file is appended last)
        for p in reversed(tracked_files):
            if p and os.path.exists(p) and os.path.getsize(p) > 0:
                if os.path.splitext(p)[1].lower() in media_exts:
                    return p
            if p:
                base = os.path.splitext(p)[0]
                for ext in (".mp4", ".mp3", ".mkv", ".webm", ".m4a"):
                    cand = base + ext
                    if os.path.exists(cand) and os.path.getsize(cand) > 0:
                        return cand
        # 2. Fallback: newest media file created in save_dir since this job started
        newest_path = ""
        newest_mtime = started_ts - 2.0
        try:
            for entry in os.scandir(search_dir or self.save_dir):
                if not entry.is_file():
                    continue
                if os.path.splitext(entry.name)[1].lower() not in media_exts:
                    continue
                st = entry.stat()
                if st.st_size > 0 and st.st_mtime >= newest_mtime:
                    newest_mtime = st.st_mtime
                    newest_path = entry.path
        except Exception:
            pass
        return newest_path

    def _run_job_thread(
        self,
        job_id: str,
        url: str,
        fmt_label: str,
        threads: int,
        cancel_ev: threading.Event,
        direct_mode: bool = False,
        filename_hint: str = "",
        referer: str = "",
    ) -> None:
        _, fmt_cfg = resolve_format_cfg(fmt_label)
        smart_on = bool(self._cfg.get("smart_org", False))
        target_dir = resolve_smart_save_dir(
            self.save_dir, url, fmt_cfg, direct_mode, bool(self._cfg.get("playlist", False)), smart_on
        )
        started_ts = time.time()

        with self.download_semaphore:
            if cancel_ev.is_set() or self._is_quitting:
                if job_id not in self.paused_jobs:
                    self._update_job(job_id, status="cancelled", speed_bps=0.0, eta_seconds=None)
                return

            self._update_job(job_id, status="connecting", progress=0.0)

            final_title = ""
            final_path = ""
            soft_warning = ""
            tracked_files: list[str] = []

            try:
                if direct_mode:
                    def _on_direct_prog(done: int, total: int, speed: float, eta, resumable: bool, conns: int) -> None:
                        pct = (done / total * 100.0) if total > 0 else 0.0
                        self._update_job(
                            job_id,
                            status="downloading",
                            progress=round(min(99.9, max(0.0, pct)), 2),
                            downloaded_bytes=done,
                            total_bytes=total,
                            speed_bps=speed,
                            eta_seconds=eta,
                            resumable=resumable,
                            engine=f"{conns}x HTTP",
                        )

                    saved_path, actual_size, resumable = download_direct_file_fast(
                        url=url,
                        save_dir=target_dir,
                        filename_hint=filename_hint,
                        threads=threads,
                        cancel_ev=cancel_ev,
                        on_progress=_on_direct_prog,
                        referer=referer,
                        on_part_path=lambda p: self._register_job_file(job_id, p),
                    )
                    final_path = saved_path
                    final_title = os.path.basename(saved_path)
                    self._update_job(
                        job_id,
                        total_bytes=actual_size,
                        downloaded_bytes=actual_size,
                        resumable=resumable,
                    )
                else:
                    is_yt = ("youtube.com" in url.lower()) or ("youtu.be" in url.lower())
                    use_aria_first = bool(self.aria2_path and PREFER_ARIA2 and not is_yt)
                    strategies = [
                        ("default", True, None, False, True),
                        ("android_vr", True, ["android_vr", "tv"], False, False),
                        ("ios_web", False, ["ios", "web"], False, False),
                        ("relaxed", False, None, False, False),
                    ]
                    if not is_yt:
                        strategies = [
                            ("default", True, None, use_aria_first, True),
                            ("no_embed", True, None, False, False),
                            ("relaxed", False, None, False, False),
                        ]

                    last_err: Exception | None = None
                    for idx, (label, use_sort, clients, allow_aria2, allow_embed) in enumerate(strategies):
                        if cancel_ev.is_set() or self._is_quitting:
                            raise DownloadCancelled("Cancelled by user")
                        try:
                            engine_tag = f"aria2c {threads}x" if allow_aria2 else f"{threads}x parallel"
                            if idx > 0:
                                self._update_job(job_id, status="connecting", engine=f"{engine_tag} ({label})")
                            else:
                                self._update_job(job_id, engine=engine_tag)

                            ydl_opts = self._build_ydl_opts(
                                job_id=job_id,
                                fmt_cfg=fmt_cfg,
                                threads=threads,
                                cancel_ev=cancel_ev,
                                tracked_files=tracked_files,
                                use_sort=use_sort,
                                player_clients=clients,
                                allow_aria2=allow_aria2,
                                allow_embed_thumb=allow_embed,
                                use_ytdlp_mp3_pp=bool(self.ffprobe_path),
                                target_dir=target_dir,
                            )
                            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                                info = ydl.extract_info(url, download=True)
                                if info:
                                    final_title = str(info.get("title") or final_title)
                                    req_dl = info.get("requested_downloads") or []
                                    for rd in req_dl:
                                        fp = rd.get("filepath")
                                        if fp:
                                            tracked_files.append(fp)
                                    fsize = int(info.get("filesize") or info.get("filesize_approx") or 0)
                                    if fsize > 0:
                                        self._update_job(job_id, total_bytes=fsize, downloaded_bytes=fsize)
                            last_err = None
                            break
                        except DownloadCancelled:
                            raise
                        except Exception as err:
                            last_err = err
                            msg = str(err).lower()
                            is_pp_err = any(
                                tok in msg
                                for tok in (
                                    "postprocessing",
                                    "ffprobe",
                                    "unable to embed",
                                    "embedthumbnail",
                                    "mutagen",
                                    "atomicparsley",
                                )
                            )
                            if is_pp_err:
                                # NEVER delete or fail an already-downloaded video!
                                existing = self._find_saved_media_file(tracked_files, started_ts)
                                if existing:
                                    final_path = existing
                                    soft_warning = "Saved (embed skipped)"
                                    last_err = None
                                    break
                                continue

                            retryable = any(
                                token in msg
                                for token in (
                                    "requested format is not available",
                                    "only images are available",
                                    "aria2c",
                                    "http error 403",
                                    "signature extraction",
                                    "sabr",
                                )
                            )
                            if not retryable:
                                raise

                    if last_err is not None:
                        raise last_err

                    if not final_path:
                        final_path = self._find_saved_media_file(tracked_files, started_ts, target_dir)

                    # Direct FFmpeg MP3 conversion when ffprobe is missing (guaranteed no ffprobe crash!)
                    if fmt_cfg["audio"] and self.ffmpeg_path and final_path and not final_path.lower().endswith(".mp3"):
                        self._update_job(job_id, status="merging", progress=99.6)
                        converted = convert_audio_to_mp3_direct(
                            self.ffmpeg_path, final_path, fmt_cfg["bitrate"] or "192"
                        )
                        if converted:
                            final_path = converted
                        else:
                            soft_warning = "Saved original audio"

                    # Clean up stray thumbnail sidecar unless user asked to keep thumbnail image
                    if final_path and not bool(self._cfg.get("save_thumb_file", False)):
                        base_no_ext = os.path.splitext(final_path)[0]
                        for thumb_ext in (".webp", ".jpg", ".png"):
                            t_file = base_no_ext + thumb_ext
                            if os.path.exists(t_file) and t_file != final_path:
                                try:
                                    os.remove(t_file)
                                except Exception:
                                    pass

                if job_id in self.deleted_jobs:
                    self._erase_job_files_on_disk(tracked_files + ([final_path] if final_path else []), target_dir, final_title)
                    return

                with self.jobs_lock:
                    cur = self.jobs.get(job_id, {})
                    t_bytes = (
                        os.path.getsize(final_path)
                        if (final_path and os.path.exists(final_path))
                        else int(cur.get("total_bytes") or cur.get("downloaded_bytes") or 0)
                    )
                    done_title = final_title or cur.get("title") or url

                self._update_job(
                    job_id,
                    title=done_title[:120],
                    status="completed",
                    progress=100.0,
                    downloaded_bytes=t_bytes,
                    total_bytes=t_bytes,
                    remaining_bytes=0,
                    speed_bps=0.0,
                    eta_seconds=0.0,
                    file_path=final_path,
                    warning=soft_warning,
                )

                def _on_done_main() -> None:
                    self.progress_bar.set(1.0)
                    note = f" ({soft_warning})" if soft_warning else ""
                    self.status_label.configure(text=f"Done: {done_title[:62]}{note}")
                    self.metrics_label.configure(text=f"Saved: {final_path or self.save_dir}")
                    self.log_history(f"DONE ({fmt_label}){note} — {done_title}")
                    if self.tray_icon is not None and not self.winfo_viewable():
                        try:
                            self.tray_icon.notify(f"Done: {done_title[:60]}", f"{APP_TITLE} — Complete")
                        except Exception:
                            pass

                if not self._is_quitting:
                    self.after(0, _on_done_main)

            except DownloadCancelled:
                if job_id in self.deleted_jobs:
                    if not direct_mode:
                        self._erase_job_files_on_disk(tracked_files, target_dir, final_title)
                    return
                if job_id in self.paused_jobs:
                    self._update_job(job_id, status="paused", speed_bps=0.0, eta_seconds=None)
                else:
                    self._update_job(job_id, status="cancelled", speed_bps=0.0, eta_seconds=None)
                    if not self._is_quitting:
                        self.after(0, lambda: self.log_history(f"CANCELLED — {url[:70]}"))

            except Exception as err:
                if job_id in self.deleted_jobs or cancel_ev.is_set():
                    self._erase_job_files_on_disk(tracked_files, target_dir, final_title)
                    if cancel_ev.is_set() and job_id not in self.deleted_jobs:
                        if job_id in self.paused_jobs:
                            self._update_job(job_id, status="paused", speed_bps=0.0, eta_seconds=None)
                        else:
                            self._update_job(job_id, status="cancelled", speed_bps=0.0, eta_seconds=None)
                    return
                raw_low = str(err).lower()
                is_net_drop = any(
                    tok in raw_low
                    for tok in (
                        "timed out", "timeout", "connection reset", "connection aborted",
                        "incomplete read", "temporary failure", "name resolution",
                        "getaddrinfo", "network is unreachable", "broken pipe",
                        "unexpected eof", "remotedisconnected", "winerror 10054", "winerror 10060",
                    )
                )
                with self.jobs_lock:
                    cur_retries = int((self.jobs.get(job_id) or {}).get("auto_retries", 0))
                if is_net_drop and cur_retries < 3 and not cancel_ev.is_set() and not self._is_quitting and job_id not in self.paused_jobs:
                    wait_sec = 5 * (2 ** cur_retries)
                    next_try = cur_retries + 1
                    self._update_job(job_id, status="connecting", auto_retries=next_try, speed_bps=0.0, warning=f"Auto-retry {next_try}/3 in {wait_sec}s")
                    if not self._is_quitting:
                        self.after(0, lambda nt=next_try, ws=wait_sec: self.log_history(f"AUTO-RETRY {nt}/3 — Network drop, resuming in {ws}s..."))
                    for _ in range(wait_sec * 4):
                        if cancel_ev.is_set() or self._is_quitting or job_id in self.paused_jobs:
                            return
                        time.sleep(0.25)
                    threading.Thread(
                        target=self._run_job_thread,
                        args=(job_id, url, fmt_label, threads, cancel_ev, direct_mode, filename_hint, referer),
                        daemon=True,
                    ).start()
                    return
                err_msg = classify_error_message(str(err))
                self._update_job(job_id, status="error", error=err_msg, speed_bps=0.0, eta_seconds=None)
                if not self._is_quitting:
                    self.after(
                        0,
                        lambda m=err_msg: (
                            self.status_label.configure(text=f"Error: {m}"),
                            self.log_history(f"ERROR — {m}"),
                        ),
                    )



    def _refresh_pro_badges(self, is_pro: bool) -> None:
        if not hasattr(self, "_pro_tool_buttons"):
            return
        for btn, base_lbl in self._pro_tool_buttons:
            try:
                if btn.winfo_exists():
                    btn.configure(text=base_lbl if is_pro else f"🔒 {base_lbl}")
            except Exception:
                pass

    def _apply_cookie_opts(self, opts: dict) -> None:
        if self.cookie_mode == "browser" and self.cookie_browser:
            opts["cookiesfrombrowser"] = (self.cookie_browser,)
        elif self.cookie_mode == "file" and self.cookie_file and os.path.isfile(self.cookie_file):
            opts["cookiefile"] = self.cookie_file

    def open_cookies_window(self) -> None:
        if self._cookie_win is not None and self._cookie_win.winfo_exists():
            self._cookie_win.lift(); self._cookie_win.focus_force(); return
        self._cookie_win = CookiesConfigWindow(self)

    def open_clip_cutter_window(self) -> None:
        if not is_pro_license():
            show_upgrade_pro_modal(self, "Video Trimmer / Clip Cutter")
            return
        if self._clip_win is not None and self._clip_win.winfo_exists():
            self._clip_win.lift(); self._clip_win.focus_force(); return
        self._clip_win = ClipCutterWindow(self)

    def open_live_recorder_window(self) -> None:
        if not is_pro_license():
            show_upgrade_pro_modal(self, "Live Stream DVR Recorder")
            return
        if self._live_win is not None and self._live_win.winfo_exists():
            self._live_win.lift(); self._live_win.focus_force(); return
        self._live_win = LiveRecorderWindow(self)

    def open_metadata_window(self) -> None:
        if self._meta_win is not None and self._meta_win.winfo_exists():
            self._meta_win.lift(); self._meta_win.focus_force(); return
        self._meta_win = MetadataExtractorWindow(self)

    def open_whisper_window(self) -> None:
        if not is_pro_license():
            show_upgrade_pro_modal(self, "AI Auto-Subtitles & Translation (Whisper)")
            return
        if self._whisper_win is not None and self._whisper_win.winfo_exists():
            self._whisper_win.lift(); self._whisper_win.focus_force(); return
        self._whisper_win = WhisperSubtitleWindow(self)

    def open_support_ticket_window(self) -> None:
        if self._ticket_win is not None and self._ticket_win.winfo_exists():
            self._ticket_win.lift(); self._ticket_win.focus_force(); return
        self._ticket_win = SupportTicketWindow(self)

    def open_referral_window(self) -> None:
        if self._ref_win is not None and self._ref_win.winfo_exists():
            self._ref_win.lift(); self._ref_win.focus_force(); return
        self._ref_win = ReferralWindow(self)

    def open_batch_window(self, initial_urls: list[str] | None = None) -> None:
        if not is_pro_license():
            show_upgrade_pro_modal(self, "Batch / Playlist & Channel Queue")
            return
        if self._batch_win is not None and self._batch_win.winfo_exists():
            if initial_urls:
                self._batch_win.append_urls(initial_urls)
            self._batch_win.lift()
            self._batch_win.focus_force()
            return
        self._batch_win = BatchQueueWindow(self, initial_urls=initial_urls)

    def open_converter_window(self, initial_files: list[str] | None = None) -> None:
        if self._conv_win is not None and self._conv_win.winfo_exists():
            if initial_files:
                self._conv_win.add_paths(initial_files)
            self._conv_win.lift()
            self._conv_win.focus_force()
            return
        self._conv_win = FormatConverterWindow(self, initial_files=initial_files)

    def open_scheduler_window(self, prefill_urls: list[str] | None = None, prefill_fmt: str = DEFAULT_FORMAT_LABEL) -> None:
        if self._sched_win is not None and self._sched_win.winfo_exists():
            if prefill_urls:
                self._sched_win.prefill(prefill_urls, prefill_fmt)
            self._sched_win.refresh_queue()
            self._sched_win.lift()
            self._sched_win.focus_force()
            return
        self._sched_win = SchedulerWindow(self, prefill_urls=prefill_urls, prefill_fmt=prefill_fmt)

    def open_updater_window(self) -> None:
        if self._upd_win is not None and self._upd_win.winfo_exists():
            self._upd_win.lift()
            self._upd_win.focus_force()
            return
        self._upd_win = EngineUpdaterWindow(self)

    def _open_renew_support(self) -> None:
        did = get_device_id()
        st = get_license_status()
        plan = "Lifetime" if st.get("lifetime") else (st.get("plan_label") or "Trial")
        msg = f"Salam! I want to renew/buy a ClipDesk v3.2 License Key.\nDevice ID: {did}\nCurrent Plan: {plan}"
        wa, tg = load_support_contact()
        if wa:
            webbrowser.open(f"https://wa.me/{wa}?text={quote(msg)}")
            return
        if tg:
            webbrowser.open(tg)
            return
        # Copy Device ID & guide user to paste or contact seller
        try:
            self.clipboard_clear()
            self.clipboard_append(f"Device ID: {did}")
            self.update()
        except Exception:
            pass
        messagebox.showinfo(
            f"{APP_TITLE} — Renew / Buy License",
            f"Aapka Device ID copy ho gaya hai:\n\n  {did}\n\n"
            "Ye ID apne seller ko WhatsApp ya Telegram par bhej kar nayi key hasil karein.\n"
            "(Admin tip: support_config.txt mein WHATSAPP=92300... set karein taake ye button seedha chat open kare.)",
        )

    def _enable_drag_and_drop(self) -> None:
        if install_windows_drop_handler(self, self._handle_dropped_files):
            self.log_history("DRAG & DROP READY — Drop browser .url links, .txt batch lists, or video/audio files")

    def _handle_dropped_files(self, paths: list[str]) -> None:
        urls: list[str] = []
        media_files: list[str] = []
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext in (".url", ".webloc"):
                u = parse_internet_shortcut(p)
                if u:
                    urls.append(u)
            elif ext == ".txt":
                try:
                    urls.extend(extract_urls_from_text(Path(p).read_text(encoding="utf-8", errors="ignore")))
                except Exception:
                    pass
            elif ext in CONVERTER_MEDIA_EXTS:
                media_files.append(p)

        if len(urls) == 1:
            u = urls[0]
            try:
                self.url_entry.delete(0, "end")
                self.url_entry.insert(0, u)
            except Exception:
                pass
            fmt = self.format_var.get() if hasattr(self, "format_var") else DEFAULT_FORMAT_LABEL
            self._spawn_download_job(url=u, fmt_label=fmt, source="dragdrop")
            self.log_history(f"DRAG & DROP — Started {u[:70]}")
        elif len(urls) > 1:
            self.open_batch_window(initial_urls=urls)
            self.log_history(f"DRAG & DROP — Loaded {len(urls)} links into Batch Queue")

        if media_files:
            self.open_converter_window(initial_files=media_files)
            self.log_history(f"DRAG & DROP — Loaded {len(media_files)} file(s) into Format Converter")

    def _tick_clipboard_monitor(self) -> None:
        if self._is_quitting:
            return
        try:
            if hasattr(self, "clipboard_monitor_var") and self.clipboard_monitor_var.get():
                txt = self.clipboard_get().strip()
                if txt and txt != self._last_clip_text:
                    self._last_clip_text = txt
                    if txt not in self._seen_clip_urls and is_supported_media_url(txt):
                        self._seen_clip_urls.add(txt)
                        if len(self._seen_clip_urls) > 200:
                            self._seen_clip_urls = set(list(self._seen_clip_urls)[-100:])
                        # Close previous toast if still showing
                        try:
                            if self._clip_popup is not None and self._clip_popup.winfo_exists():
                                self._clip_popup.destroy()
                        except Exception:
                            pass
                        plat = detect_platform_name(txt)
                        self._clip_popup = ClipboardPopupWindow(self, txt, plat)
        except Exception:
            pass
        self.after(900, self._tick_clipboard_monitor)

    def _tick_scheduler(self) -> None:
        if self._is_quitting:
            return
        now = time.time()
        due = [it for it in self.scheduled_items if it["run_at"] <= now]
        if due:
            self.scheduled_items = [it for it in self.scheduled_items if it["run_at"] > now]
            self._scheduled_triggered_any = True
            for it in due:
                self._spawn_download_job(url=it["url"], fmt_label=it["fmt"], source="scheduler")
            self.log_history(f"SCHEDULER — Auto-started {len(due)} scheduled download(s)!")
        if self._sched_win is not None and self._sched_win.winfo_exists():
            self._sched_win.refresh_queue()

        # Optional PC auto-shutdown once all scheduled downloads finish
        if self._scheduled_triggered_any and not self.scheduled_items and self.shutdown_after_schedule_var.get():
            with self.jobs_lock:
                active = sum(1 for j in self.jobs.values() if j.get("status") in ("queued", "connecting", "downloading", "merging"))
            if active == 0:
                self._scheduled_triggered_any = False
                self.shutdown_after_schedule_var.set(False)
                self.log_history("SCHEDULER — All scheduled downloads finished! Shutting down PC in 60s (run 'shutdown /a' to abort).")
                if os.name == "nt":
                    try:
                        subprocess.Popen(["shutdown", "/s", "/t", "60", "/c", "ClipDesk scheduled downloads finished. Run 'shutdown /a' to cancel."])
                    except Exception:
                        pass
        self.after(1000, self._tick_scheduler)

    def _copy_sidebar_device_id(self) -> None:
        try:
            did = get_device_id()
            self.clipboard_clear()
            self.clipboard_append(did)
            self.update()
            self.copy_did_btn.configure(text="Copied!")
            self.after(1500, lambda: self.copy_did_btn.configure(text=f"Device: {did}") if self.copy_did_btn.winfo_exists() else None)
        except Exception:
            pass

    def _open_manual_activation(self) -> None:
        self.open_settings_window()

    def _apply_lifetime_ui(self) -> None:
        self.title("ClipDesk Pro v3.5.5")
        if hasattr(self, "header_lic_pill"):
            self.header_lic_pill.configure(
                text="● FULL PRO UNLOCKED",
                fg_color="#0F2D21", hover_color="#14532D", border_color="#16A34A", text_color="#4ADE80",
            )
        if hasattr(self, "header_pc_pill"):
            self.header_pc_pill.configure(text="32x Turbo Engine")
        if hasattr(self, "sidebar_trial_lbl"):
            self.sidebar_trial_lbl.configure(text="✓ Full Pro Edition", text_color="#4ADE80")
        if hasattr(self, "footer_lic_label"):
            self.footer_lic_label.configure(
                text="Full Pro Edition",
                text_color="#4ADE80",
            )
        self._update_stream_badge()
        self._refresh_pro_badges(True)

    def _tick_license_guard(self) -> None:
        if self._is_quitting:
            return
        self._apply_lifetime_ui()


if __name__ == "__main__":
    try:
        minimized_flag = "--minimized" in sys.argv
        if ENABLE_CHROME_BRIDGE and not minimized_flag:
            if try_wake_existing_instance():
                sys.exit(0)
        # License key step removed: launch directly with Full Pro unlocked
        app = VideoDownloaderApp(start_minimized=minimized_flag)
        app.mainloop()
    except Exception:
        import traceback

        log_path = Path(__file__).resolve().parent / "clipdesk_error.log"
        err_text = traceback.format_exc()
        try:
            log_path.write_text(err_text, encoding="utf-8")
        except Exception:
            pass
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                APP_TITLE,
                f"Startup error (saved to clipdesk_error.log):\n\n{err_text[-600:]}",
            )
        except Exception:
            pass
        raise
