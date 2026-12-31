#!/usr/bin/env python3
"""Inkwell — Squid's tablet dashboard server (stdlib only)."""

import argparse
import base64
import ctypes
import copy
import gzip
import hashlib
import hmac
import html as html_lib
import json
import math
import os
import platform
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.17.5"
ROOT = Path(__file__).resolve().parent
PUBLIC = (ROOT / "public").resolve()
DENVER = {"city": "Denver", "lat": 39.739, "lon": -104.985}
MEDIA_ACTIONS = {"playpause", "next", "prev", "seek"}
ART_DIR = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "Inkwell" / "art"
MEDIA_HELPER_PATH = ROOT / "connector" / "media-helper.ps1"

GOOGLE_API_BASE = os.environ.get("INKWELL_GOOGLE_API_BASE", "https://www.googleapis.com").rstrip("/")
GOOGLE_OAUTH_BASE = os.environ.get("INKWELL_GOOGLE_OAUTH_BASE", "https://oauth2.googleapis.com").rstrip("/")
GOOGLE_AUTH_BASE = os.environ.get("INKWELL_GOOGLE_AUTH_BASE", "https://accounts.google.com").rstrip("/")

DEFAULT_GOOGLE = {
    "clientId": "",
    "clientSecret": "",
    "refreshToken": "",
    "accessToken": "",
    "tokenExpires": 0,
    "account": "",
    "calendarId": "primary",
    "notify": {"events": True, "mail": True, "leadMin": 15, "quietStart": 23, "quietEnd": 7},
    "pollCalendarSec": 300,
    "pollMailSec": 120,
}

DEFAULT_CONFIG = {
    "port": 8787,
    "unit": "F",
    "showSeconds": True,
    "mascot": {"enabled": True, "size": 160, "speech": True},
    "dashboardUrl": "",
    "weather": {"name": "Denver, CO", "lat": 39.739, "lon": -104.985, "unit": "F"},
    "chat": {
        "enabled": True,
        "profile": "default",
        "session": "inkwell-tablet",
        "pin": "",
        "timeoutSec": 240,
        "maxMessageChars": 2000,
    },
    "google": copy.deepcopy(DEFAULT_GOOGLE),
}

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
NO_STORE_EXT = {".html", ".js", ".css"}
# Static text types compressed on the fly when the client accepts gzip.
GZIP_EXT = {".html", ".css", ".js", ".webmanifest", ".svg"}


# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------
CONFIG_PATH = ROOT / "config.json"
EVENTS_PATH = ROOT / "events.json"
TIMERS_PATH = ROOT / "timers.json"


def load_config():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    p = CONFIG_PATH
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                mascot = dict(cfg["mascot"])
                if isinstance(raw.get("mascot"), dict):
                    mascot.update(raw["mascot"])
                chat = dict(cfg["chat"])
                if isinstance(raw.get("chat"), dict):
                    chat.update(raw["chat"])
                weather = dict(cfg["weather"])
                if isinstance(raw.get("weather"), dict):
                    weather.update(raw["weather"])
                google = copy.deepcopy(DEFAULT_GOOGLE)
                if isinstance(raw.get("google"), dict):
                    for gk, gv in raw["google"].items():
                        if gk == "notify" and isinstance(gv, dict):
                            google["notify"].update(gv)
                        else:
                            google[gk] = gv
                cfg.update(raw)
                cfg["mascot"] = mascot
                cfg["chat"] = chat
                cfg["google"] = google
                if isinstance(weather.get("city"), str) and weather["city"] and not weather.get("name"):
                    weather["name"] = weather["city"]
                # mirror top-level unit into weather.unit on read
                if not isinstance(weather.get("unit"), str) or not weather.get("unit"):
                    weather["unit"] = str(cfg.get("unit") or "F")
                cfg["weather"] = weather
        except Exception as e:
            print(f"[config] ignoring bad config.json: {e}", flush=True)
    return cfg


def write_config_atomic(cfg):
    """Write config.json via temp file + atomic replace."""
    tmp = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    data = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        try:
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            pass
    os.replace(tmp, CONFIG_PATH)


def read_raw_config():
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except Exception:
        pass
    return None


def gen_pin():
    return f"{secrets.randbelow(1000000):06d}"


def bootstrap_first_run():
    """Ensure config.json / events.json exist; generate a chat PIN when missing."""
    global CONFIG
    created = False
    if not CONFIG_PATH.exists():
        base = copy.deepcopy(DEFAULT_CONFIG)
        dp = ROOT / "config.default.json"
        if dp.exists():
            try:
                d = json.loads(dp.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    for k in ("mascot", "chat", "weather"):
                        if isinstance(d.get(k), dict):
                            base[k].update(d[k])
                    for k, v in d.items():
                        if k not in ("mascot", "chat", "weather"):
                            base[k] = v
            except Exception as e:
                print(f"[config] ignoring bad config.default.json: {e}", flush=True)
        write_config_atomic(base)
        created = True
        print(f"[inkwell] created config.json from defaults ({CONFIG_PATH})", flush=True)

    raw = read_raw_config()
    if raw is None:
        raw = copy.deepcopy(DEFAULT_CONFIG)
        write_config_atomic(raw)
    chat = raw.get("chat") if isinstance(raw.get("chat"), dict) else {}
    if chat.get("enabled", True) and not str(chat.get("pin") or "").strip():
        chat["pin"] = gen_pin()
        raw["chat"] = chat
        write_config_atomic(raw)
        print(f"[inkwell] chat PIN: {chat['pin']} (also in config.json)", flush=True)

    if not EVENTS_PATH.exists():
        try:
            EVENTS_PATH.write_text("[]\n", encoding="utf-8")
        except Exception:
            pass

    CONFIG = load_config()


CONFIG = load_config()
PORT = int(CONFIG.get("port", 8787))
MODE = "local"


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def now_ms():
    return int(time.time() * 1000)


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # UDP: no packets sent
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


class Cache:
    """Thread-safe TTL cache holding (value, fetched_at)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.value = None
        self.fetched = 0.0

    def get(self, max_age):
        with self.lock:
            if self.value is not None and (time.time() - self.fetched) <= max_age:
                return self.value, time.time() - self.fetched
            return None, None

    def set(self, value):
        with self.lock:
            self.value = value
            self.fetched = time.time()

    def age(self):
        with self.lock:
            return time.time() - self.fetched if self.value is not None else None


WEATHER_CACHE = Cache()
WEATHER_LOCK = threading.Lock()
LOCAL_STATE_CACHE = Cache()


# ----------------------------------------------------------------------------
# Windows perf helpers: network bytes/s, GPU engine counters, ping
# ----------------------------------------------------------------------------
class _MIB_IFROW(ctypes.Structure):
    _fields_ = [
        ("wszName", ctypes.c_wchar * 256),
        ("dwIndex", ctypes.c_uint32),
        ("dwType", ctypes.c_uint32),
        ("dwMtu", ctypes.c_uint32),
        ("dwSpeed", ctypes.c_uint32),
        ("dwPhysAddrLen", ctypes.c_uint32),
        ("bPhysAddr", ctypes.c_ubyte * 8),
        ("dwAdminStatus", ctypes.c_uint32),
        ("dwOperStatus", ctypes.c_uint32),
        ("dwLastChange", ctypes.c_uint32),
        ("dwInOctets", ctypes.c_uint32),
        ("dwInUcastPkts", ctypes.c_uint32),
        ("dwInNUcastPkts", ctypes.c_uint32),
        ("dwInDiscards", ctypes.c_uint32),
        ("dwInErrors", ctypes.c_uint32),
        ("dwInUnknownProtos", ctypes.c_uint32),
        ("dwOutOctets", ctypes.c_uint32),
        ("dwOutUcastPkts", ctypes.c_uint32),
        ("dwOutNUcastPkts", ctypes.c_uint32),
        ("dwOutDiscards", ctypes.c_uint32),
        ("dwOutErrors", ctypes.c_uint32),
        ("dwOutQLen", ctypes.c_uint32),
        ("dwDescrLen", ctypes.c_uint32),
        ("bDescr", ctypes.c_ubyte * 256),
    ]


class _NetSampler:
    """System network bytes/s from iphlpapi GetIfTable (stdlib ctypes, 1 s delta)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.prev = None
        self.prev_t = 0.0
        self.last = (None, None)

    def _counters(self):
        if not sys.platform.startswith("win"):
            return None
        try:
            iphlp = ctypes.WinDLL("iphlpapi")
            size = ctypes.c_uint32(0)
            rc = iphlp.GetIfTable(None, ctypes.byref(size), False)
            if size.value <= 4:
                return None
            cap = size.value + 64
            buf = ctypes.create_string_buffer(cap)
            sz2 = ctypes.c_uint32(cap)
            if iphlp.GetIfTable(buf, ctypes.byref(sz2), False) != 0:
                return None
            raw = buf.raw
            n = int.from_bytes(raw[:4], "little")
            row_size = ctypes.sizeof(_MIB_IFROW)
            rx = 0
            tx = 0
            for i in range(min(n, 512)):
                off = 4 + i * row_size
                if off + row_size > len(raw):
                    break
                row = _MIB_IFROW.from_buffer_copy(raw[off:off + row_size])
                # up or dormant (physical NICs often report Dormant when media is up)
                if row.dwOperStatus not in (1, 5):
                    continue
                if row.dwType == 24:
                    continue  # IF_TYPE_SOFTWARE_LOOPBACK
                try:
                    dlen = int(row.dwDescrLen)
                    descr = bytes(row.bDescr[:max(0, min(256, dlen))]).decode("ascii", "ignore").lower()
                except Exception:
                    descr = ""
                # skip NDIS filter miniports that mirror the physical NIC counters
                if "wfp" in descr or "packet scheduler" in descr or "qos" in descr:
                    continue
                rx += row.dwInOctets
                tx += row.dwOutOctets
            return rx & 0xFFFFFFFF, tx & 0xFFFFFFFF
        except Exception:
            return None

    def sample(self):
        """Return (down_bps, up_bps) or last known (None, None). Call ~1/s."""
        cur = self._counters()
        now = time.time()
        with self.lock:
            if cur is None:
                return self.last
            if self.prev is None or now <= self.prev_t:
                self.prev = cur
                self.prev_t = now
                return self.last
            dt = max(0.05, now - self.prev_t)
            rx = (cur[0] - self.prev[0]) & 0xFFFFFFFF
            tx = (cur[1] - self.prev[1]) & 0xFFFFFFFF
            self.prev = cur
            self.prev_t = now
            # interface set changed (or counter wrap oddity): drop this sample
            if rx > 1.25e9 * dt or tx > 1.25e9 * dt:
                return self.last
            self.last = (int(rx / dt), int(tx / dt))
            return self.last


class _PDH_FMT_COUNTERVALUE(ctypes.Structure):
    _fields_ = [("CStatus", ctypes.c_uint32), ("doubleValue", ctypes.c_double)]


class _PDH_FMT_COUNTERVALUE_ITEM_W(ctypes.Structure):
    _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _PDH_FMT_COUNTERVALUE)]


class _GpuEngineCounter:
    """\\GPU Engine(*)\\Utilization Percentage via in-process PDH (ctypes).

    Truthful GPU utilization: per-adapter sum per engine type, busiest-engine
    rule per adapter, capped at 100 (matches Task Manager's GPU column).
    """

    COUNTER = r"\GPU Engine(*)\Utilization Percentage"
    PDH_FMT_DOUBLE = 0x00000200

    def __init__(self):
        self.lock = threading.Lock()
        self.pdh = None
        self.query = None
        self.counter = None
        self.ready = False
        self.failed = False

    def _open(self):
        if self.ready or self.failed:
            return self.ready
        try:
            if not sys.platform.startswith("win"):
                self.failed = True
                return False
            import ctypes.wintypes as wt
            pdh = ctypes.WinDLL("pdh")
            pdh.PdhOpenQueryW.argtypes = [wt.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            pdh.PdhOpenQueryW.restype = wt.LONG
            pdh.PdhAddEnglishCounterW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            pdh.PdhAddEnglishCounterW.restype = wt.LONG
            pdh.PdhCollectQueryData.argtypes = [ctypes.c_void_p]
            pdh.PdhCollectQueryData.restype = wt.LONG
            pdh.PdhGetFormattedCounterArrayW.argtypes = [
                ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD), ctypes.c_void_p
            ]
            pdh.PdhGetFormattedCounterArrayW.restype = wt.LONG
            pdh.PdhCloseQuery.argtypes = [ctypes.c_void_p]
            pdh.PdhCloseQuery.restype = wt.LONG
            q = ctypes.c_void_p()
            if pdh.PdhOpenQueryW(None, None, ctypes.byref(q)) != 0:
                raise OSError("PdhOpenQueryW failed")
            c = ctypes.c_void_p()
            if pdh.PdhAddEnglishCounterW(q, self.COUNTER, None, ctypes.byref(c)) != 0:
                pdh.PdhCloseQuery(q)
                raise OSError("PdhAddEnglishCounterW failed")
            self.pdh = pdh
            self.query = q
            self.counter = c
            pdh.PdhCollectQueryData(q)  # prime the counter
            self.ready = True
            return True
        except Exception:
            self.failed = True
            self.ready = False
            return False

    def sample(self):
        """Collect and return {'best': float|None, 'adapters': {luid: util}} or None."""
        with self.lock:
            if not self._open():
                return None
            try:
                import ctypes.wintypes as wt
                pdh = self.pdh
                if pdh.PdhCollectQueryData(self.query) != 0:
                    return None
                size = wt.DWORD(0)
                count = wt.DWORD(0)
                rc = pdh.PdhGetFormattedCounterArrayW(
                    self.counter, self.PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), None
                )
                if (rc & 0xFFFFFFFF) != 0x800007D2 or not size.value:
                    return None
                buf = ctypes.create_string_buffer(size.value)
                rc = pdh.PdhGetFormattedCounterArrayW(
                    self.counter, self.PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buf
                )
                if rc != 0:
                    return None
                items = ctypes.cast(buf, ctypes.POINTER(_PDH_FMT_COUNTERVALUE_ITEM_W))
                engines = {}
                for i in range(count.value):
                    name = items[i].szName or ""
                    val = items[i].FmtValue.doubleValue
                    if val != val or val <= 0:
                        continue
                    toks = name.split("_")
                    luid = "?"
                    et = "?"
                    for j in range(len(toks) - 1):
                        if toks[j] == "luid" and j + 2 < len(toks):
                            luid = toks[j + 1] + "_" + toks[j + 2]
                        elif toks[j] == "engtype":
                            et = toks[j + 1]
                    key = (luid, et)
                    engines[key] = engines.get(key, 0.0) + val
                if not engines:
                    return {"best": None, "adapters": {}}
                adapters = {}
                for (luid, _et), v in engines.items():
                    if v > adapters.get(luid, 0.0):
                        adapters[luid] = v
                best = min(100.0, max(adapters.values())) if adapters else None
                return {
                    "best": round(best, 1) if best is not None else None,
                    "adapters": {k: round(min(100.0, v), 1) for k, v in adapters.items()},
                }
            except Exception:
                return None


class _PingSampler:
    """ICMP echo to 1.1.1.1 via iphlpapi IcmpSendEcho, sampled every 2 s."""

    HOST = "1.1.1.1"
    ADDR = 0x01010101  # network-order 1.1.1.1 as little-endian DWORD

    def __init__(self):
        self.lock = threading.Lock()
        self.ms = None
        self.history = []
        self.sent = 0
        self.lost = 0

    def _echo(self, timeout_ms=1000):
        if not sys.platform.startswith("win"):
            return None
        try:
            iphlp = ctypes.WinDLL("iphlpapi")
            iphlp.IcmpCreateFile.restype = ctypes.c_void_p
            iphlp.IcmpCloseHandle.argtypes = [ctypes.c_void_p]
            h = iphlp.IcmpCreateFile()
            if not h or h == ctypes.c_void_p(-1).value:
                return None
            try:
                payload = b"inkwell-ping-0123456789abcdef!!"
                reply = ctypes.create_string_buffer(256)
                t0 = time.perf_counter()
                n = iphlp.IcmpSendEcho(
                    ctypes.c_void_p(h), ctypes.c_uint32(self.ADDR), payload, ctypes.c_uint16(len(payload)),
                    None, reply, ctypes.c_uint32(len(reply)), ctypes.c_uint32(timeout_ms),
                )
                if n and n > 0:
                    # ICMP_ECHO_REPLY: Address(4) Status(4) RoundTripTime(4) ...
                    status = int.from_bytes(reply.raw[4:8], "little")
                    rtt = int.from_bytes(reply.raw[8:12], "little")
                    if status == 0:
                        return max(1, rtt if rtt > 0 else int((time.perf_counter() - t0) * 1000))
                return None
            finally:
                try:
                    iphlp.IcmpCloseHandle(ctypes.c_void_p(h))
                except Exception:
                    pass
        except Exception:
            return None

    def _run(self):
        while True:
            ms = self._echo()
            with self.lock:
                self.sent += 1
                if ms is None:
                    self.lost += 1
                else:
                    self.ms = ms
                    self.history.append(ms)
                    if len(self.history) > 10:
                        self.history.pop(0)
            time.sleep(2.0)

    def start(self):
        threading.Thread(target=self._run, name="ping-sampler", daemon=True).start()

    def snapshot(self):
        with self.lock:
            if not self.sent:
                return None
            window = self.history[-10:]
            avg = round(sum(window) / len(window), 1) if window else None
            n = max(1, min(self.sent, 10))
            ok_n = min(len(self.history), n)
            loss = round(100.0 * max(0, n - ok_n) / n) if n else 0
            return {
                "host": self.HOST,
                "ms": self.ms,
                "avgMs": avg,
                "lossPct": int(loss),
            }


NET_SAMPLER = _NetSampler()
GPU_COUNTER = _GpuEngineCounter()
PING_SAMPLER = _PingSampler()
NVIDIA_CACHE = Cache()
NVIDIA_LOCK = threading.Lock()


class MediaHelper:
    """Resident connector/media-helper.ps1 child: Windows media + system volume.

    Speaks JSON lines on stdout/stdin. Restarts on death (max ~1/s). When dead
    or missing the server degrades to media:null and audio.canControl:false.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.wlock = threading.Lock()
        self.proc = None
        self.alive = False
        self.state = {
            "media": None,
            "volume": 0,
            "muted": False,
            "canControl": False,
        }
        self.seq = 0
        self._thread = None
        self._started = False

    def _find_powershell(self):
        cands = []
        exe = shutil.which("powershell.exe") or shutil.which("powershell")
        if exe:
            cands.append(exe)
        sysroot = os.environ.get("SystemRoot") or r"C:\Windows"
        cands.append(os.path.join(sysroot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"))
        for c in cands:
            try:
                if c and os.path.isfile(c):
                    return c
            except Exception:
                pass
        return None

    def start(self):
        if self._started:
            return
        self._started = True
        self._thread = threading.Thread(target=self._run, name="media-helper", daemon=True)
        self._thread.start()

    def _set_dead(self):
        with self.lock:
            self.alive = False
            self.proc = None
            self.state = {"media": None, "volume": 0, "muted": False, "canControl": False}
            self.seq += 1

    def _apply_line(self, line):
        try:
            data = json.loads(line)
        except Exception:
            return
        if not isinstance(data, dict):
            return
        media = data.get("media")
        m = None
        if isinstance(media, dict):
            art_hash = media.get("artHash")
            try:
                pos = int(media.get("posMs") or 0)
            except Exception:
                pos = 0
            try:
                dur = int(media.get("durMs") or 0)
            except Exception:
                dur = 0
            m = {
                "title": str(media.get("title") or ""),
                "artist": str(media.get("artist") or ""),
                "album": str(media.get("album") or ""),
                "playing": bool(media.get("playing")),
                "posMs": max(0, pos),
                "durMs": max(0, dur),
                "artId": str(art_hash) if art_hash else None,
                "canSeek": bool(media.get("canSeek")),
            }
        vol = data.get("volume")
        try:
            vol = int(vol) if isinstance(vol, (int, float)) else 0
        except Exception:
            vol = 0
        with self.lock:
            self.state = {
                "media": m,
                "volume": max(0, min(100, vol)),
                "muted": bool(data.get("muted")),
                "canControl": bool(data.get("canControl")),
            }
            self.seq += 1

    def _run(self):
        while True:
            proc = None
            try:
                if not MEDIA_HELPER_PATH.is_file():
                    self._set_dead()
                    time.sleep(3.0)
                    continue
                exe = self._find_powershell()
                if not exe:
                    self._set_dead()
                    time.sleep(3.0)
                    continue
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                proc = subprocess.Popen(
                    [exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(MEDIA_HELPER_PATH)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    creationflags=flags,
                    bufsize=0,
                )
                with self.lock:
                    self.proc = proc
                    self.alive = True
                for raw in iter(proc.stdout.readline, b""):
                    line = raw.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    self._apply_line(line)
            except Exception:
                pass
            finally:
                if proc is not None:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                self._set_dead()
            time.sleep(1.0)

    def snapshot(self):
        with self.lock:
            if not self.alive:
                return {"media": None, "audio": {"volume": 0, "muted": False, "canControl": False}}
            st = self.state
            media = dict(st["media"]) if isinstance(st["media"], dict) else None
            return {
                "media": media,
                "audio": {
                    "volume": st["volume"],
                    "muted": st["muted"],
                    "canControl": bool(st["canControl"]),
                },
            }

    def control_state(self):
        with self.lock:
            if not self.alive:
                return None
            return dict(self.state)

    def send(self, cmd, wait=False, timeout=1.5, expect=None):
        """Write one JSON command line to helper stdin. Returns True or state dict (wait) or None."""
        with self.lock:
            proc = self.proc if self.alive else None
            start_seq = self.seq
        if proc is None or proc.stdin is None:
            return None
        try:
            payload = (json.dumps(cmd, separators=(",", ":")) + "\n").encode("utf-8")
            with self.wlock:
                proc.stdin.write(payload)
                proc.stdin.flush()
        except Exception:
            return None
        if not wait:
            return True
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.lock:
                if not self.alive:
                    return None
                if self.seq > start_seq and (expect is None or expect(self.state)):
                    return dict(self.state)
            time.sleep(0.03)
        with self.lock:
            return dict(self.state) if self.alive else None


MEDIA_HELPER = MediaHelper()


def start_background_helpers():
    MEDIA_HELPER.start()
    PING_SAMPLER.start()
    thread = threading.Thread(target=local_collector, name="local-collector", daemon=True)
    thread.start()


# ----------------------------------------------------------------------------
# local, stdlib-only collector
# ----------------------------------------------------------------------------
def friendly_host():
    try:
        name = platform.node() or socket.gethostname() or "localhost"
    except Exception:
        name = "localhost"
    return str(name).split(".")[0] or "localhost"


def _os_tag():
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "darwin"
    return "linux"


def _win_cpu_times():
    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]

    idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
    k32 = ctypes.windll.kernel32
    ok = k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    if not ok:
        raise OSError("GetSystemTimes failed")

    def val(ft):
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

    return val(idle), val(kernel), val(user)


def _linux_cpu_times():
    with open("/proc/stat", "r", encoding="utf-8", errors="replace") as f:
        parts = f.readline().split()
    nums = [int(x) for x in parts[1:9]] if len(parts) > 1 else [0] * 8
    while len(nums) < 8:
        nums.append(0)
    idle = nums[3] + nums[4]
    return idle, sum(nums) - idle, 0  # (idle, busy, 0)


def _cpu_times():
    if sys.platform.startswith("win"):
        return _win_cpu_times()
    if sys.platform == "darwin":
        return None
    try:
        return _linux_cpu_times()
    except Exception:
        return None


def _cpu_pct(prev, cur):
    if prev is None or cur is None:
        return None
    if sys.platform.startswith("win"):
        p_idle, p_kernel, p_user = prev
        c_idle, c_kernel, c_user = cur
        d_idle = c_idle - p_idle
        d_total = (c_kernel - p_kernel) + (c_user - p_user)
        if d_total <= 0:
            return None
        return round(max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0)), 1)
    p_idle, p_busy, _ = prev
    c_idle, c_busy, _ = cur
    d_idle = c_idle - p_idle
    d_total = d_idle + (c_busy - p_busy)
    if d_total <= 0:
        return None
    return round(max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0)), 1)


def _win_ram():
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
        raise OSError("GlobalMemoryStatusEx failed")
    total = st.ullTotalPhys / (1024.0 ** 3)
    used = (st.ullTotalPhys - st.ullAvailPhys) / (1024.0 ** 3)
    return round(used, 1), round(total, 1)


def _linux_ram():
    info = {}
    with open("/proc/meminfo", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if ":" in line:
                k, v = line.split(":", 1)
                bits = v.strip().split()
                if bits:
                    try:
                        info[k.strip()] = int(bits[0]) * 1024
                    except Exception:
                        pass
    total = info.get("MemTotal")
    avail = info.get("MemAvailable")
    if avail is None:
        avail = (info.get("MemFree") or 0) + (info.get("Buffers") or 0) + (info.get("Cached") or 0)
    if not total:
        return None, None
    return round((total - avail) / (1024.0 ** 3), 1), round(total / (1024.0 ** 3), 1)


def _ram():
    try:
        if sys.platform.startswith("win"):
            return _win_ram()
        if sys.platform == "darwin":
            return None, None
        return _linux_ram()
    except Exception:
        return None, None


def _uptime_sec():
    try:
        if sys.platform.startswith("win"):
            k32 = ctypes.windll.kernel32
            k32.GetTickCount64.restype = ctypes.c_ulonglong
            return round(k32.GetTickCount64() / 1000.0, 1)
        if sys.platform == "darwin":
            return None
        with open("/proc/uptime", "r", encoding="utf-8", errors="replace") as f:
            return round(float(f.read().split()[0]), 1)
    except Exception:
        return None


_cpu_name_cache = {"v": None}


def _cpu_name():
    if _cpu_name_cache["v"] is not None:
        return _cpu_name_cache["v"]
    name = None
    try:
        if sys.platform.startswith("win"):
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            ) as key:
                val, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if isinstance(val, str):
                    name = " ".join(val.split())
        elif sys.platform == "darwin":
            name = platform.processor() or None
        else:
            try:
                with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if line.lower().startswith("model name"):
                            name = line.split(":", 1)[1].strip()
                            break
            except Exception:
                pass
            if not name:
                name = platform.processor() or None
    except Exception:
        name = name or None
    _cpu_name_cache["v"] = name
    return name


def _disks():
    out = []
    try:
        if sys.platform.startswith("win"):
            sysdrive = (os.environ.get("SystemDrive") or "C:").rstrip("\\").upper()
            for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                root = f"{letter}:\\"
                if not os.path.exists(root):
                    continue
                try:
                    du = shutil.disk_usage(root)
                except Exception:
                    continue
                out.append({
                    "name": f"{letter}:",
                    "usedGb": round(du.used / (1024.0 ** 3), 1),
                    "totalGb": round(du.total / (1024.0 ** 3), 1),
                    "isSystem": f"{letter}:" == sysdrive,
                })
        else:
            for root, label in (("/", "/"),):
                try:
                    du = shutil.disk_usage(root)
                except Exception:
                    continue
                out.append({
                    "name": label,
                    "usedGb": round(du.used / (1024.0 ** 3), 1),
                    "totalGb": round(du.total / (1024.0 ** 3), 1),
                    "isSystem": True,
                })
    except Exception:
        pass
    return out


def _empty_gpu():
    return {
        "name": None,
        "util": None,
        "temp": None,
        "vramUsed": None,
        "vramTotal": None,
        "power": None,
        "powerLimit": None,
        "fan": None,
        "clock": None,
        "vendor": None,
        "source": None,
    }


def _nvidia_smi_fields():
    """One nvidia-smi --query-gpu call (NO utilization.gpu field: it lies on Windows).

    Called by the collector thread only, cached <= 2 s. Returns dict or None.
    """
    exe = shutil.which("nvidia-smi")
    if not exe and sys.platform.startswith("win"):
        cand = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "nvidia-smi.exe"
        if cand.is_file():
            exe = str(cand)
    if not exe:
        return None
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        r = subprocess.run(
            [
                exe,
                "--query-gpu=name,temperature.gpu,memory.used,memory.total,power.draw,power.limit,fan.speed,clocks.current.graphics",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=4,
            creationflags=flags,
        )
    except Exception:
        return None
    if r.returncode != 0:
        return None
    lines = (r.stdout or "").strip().splitlines()
    if not lines:
        return None
    parts = [p.strip() for p in lines[0].split(",")]

    def num(i):
        if i >= len(parts):
            return None
        try:
            v = float(parts[i])
            return v if v == v else None
        except Exception:
            return None

    name = parts[0] if parts and parts[0] and parts[0].lower() != "[n/a]" else None
    mem_used = num(2)
    mem_total = num(3)
    g = _empty_gpu()
    g["name"] = name
    g["temp"] = num(1)
    g["vramUsed"] = round(mem_used / 1024.0, 2) if mem_used is not None else None
    g["vramTotal"] = round(mem_total / 1024.0, 2) if mem_total is not None else None
    g["power"] = num(4)
    g["powerLimit"] = num(5)
    g["fan"] = num(6)
    g["clock"] = num(7)
    if name:
        g["vendor"] = "nvidia"
        g["source"] = "nvidia-smi+windows"
    return g


def _nvidia_smi_gpu():
    """Cached nvidia-smi fields (<= 2 s). Never reads utilization.gpu."""
    val, age = NVIDIA_CACHE.get(2.0)
    if val is not None:
        return dict(val) if isinstance(val, dict) else None
    with NVIDIA_LOCK:
        val, age = NVIDIA_CACHE.get(2.0)
        if val is not None:
            return dict(val) if isinstance(val, dict) else None
        try:
            val = _nvidia_smi_fields()
        except Exception:
            val = None
        NVIDIA_CACHE.set(val)
        return dict(val) if isinstance(val, dict) else None


def collect_gpu():
    """Return (primary_gpu, gpus_list). util comes ONLY from Windows GPU Engine counters."""
    best = None
    adapters = {}
    try:
        res = GPU_COUNTER.sample()
        if isinstance(res, dict):
            best = res.get("best")
            adapters = res.get("adapters") or {}
    except Exception:
        best = None
        adapters = {}
    smi = None
    try:
        smi = _nvidia_smi_gpu()
    except Exception:
        smi = None
    if smi:
        g = _empty_gpu()
        g.update(smi)
        g["util"] = best
        if not g.get("vendor"):
            g["vendor"] = "nvidia"
        g["source"] = "nvidia-smi+windows"
        return g, [g]
    if adapters:
        gpus = []
        for _luid, val in sorted(adapters.items(), key=lambda kv: -kv[1]):
            g = _empty_gpu()
            g["util"] = val
            g["source"] = "windows"
            gpus.append(g)
        return gpus[0], gpus
    g = _empty_gpu()
    if best is not None:
        g["util"] = best
        g["source"] = "windows"
    return g, [g]


def build_local_state(prev_cpu, include_gpu=True):
    """Return (state_dict, new_prev_cpu). Never raises."""
    cur = None
    try:
        cur = _cpu_times()
    except Exception:
        cur = None
    cpu = None
    if cur is not None and prev_cpu is not None:
        cpu = _cpu_pct(prev_cpu, cur)
    if cpu is None and prev_cpu is not None:
        cpu = 0.0
    new_prev = cur if cur is not None else prev_cpu
    ram_used, ram_total = _ram()
    if include_gpu:
        try:
            gpu, gpus = collect_gpu()
        except Exception:
            gpu, gpus = _empty_gpu(), [_empty_gpu()]
    else:
        gpu, gpus = _empty_gpu(), [_empty_gpu()]
    net_down, net_up = NET_SAMPLER.sample()
    try:
        media_snap = MEDIA_HELPER.snapshot()
    except Exception:
        media_snap = {"media": None, "audio": {"volume": 0, "muted": False, "canControl": False}}
    try:
        ping = PING_SAMPLER.snapshot()
    except Exception:
        ping = None
    state = {
        "ts": now_ms(),
        "host": friendly_host(),
        "os": _os_tag(),
        "mode": "local",
        "pc": {
            "cpu": cpu,
            "cpuTemp": None,
            "cpuName": _cpu_name(),
            "ramUsedGb": ram_used,
            "ramTotalGb": ram_total,
            "gpu": gpu,
            "gpus": gpus,
            "netDownBps": net_down,
            "netUpBps": net_up,
            "disks": _disks(),
            "uptimeSec": _uptime_sec(),
            "cpuCores": os.cpu_count(),
        },
        "media": media_snap["media"],
        "audio": media_snap["audio"],
        "ping": ping,
    }
    return state, new_prev


def local_collector():
    prev = None
    first = True
    while True:
        try:
            snap, new_prev = build_local_state(prev, include_gpu=True)
            prev = new_prev
            LOCAL_STATE_CACHE.set(snap)
            time.sleep(0.25 if first else 1.0)
            first = False
        except Exception:
            time.sleep(1.0)


def handle_state():
    val, _ = LOCAL_STATE_CACHE.get(3600)
    if val is None:
        try:
            val, _ = build_local_state(None, include_gpu=False)
            LOCAL_STATE_CACHE.set(val)
        except Exception:
            val = {
                "ts": now_ms(),
                "host": friendly_host(),
                "os": _os_tag(),
                "mode": "local",
                "pc": {
                    "cpu": None,
                    "cpuTemp": None,
                    "cpuName": None,
                    "ramUsedGb": None,
                    "ramTotalGb": None,
                    "gpu": _empty_gpu(),
                    "gpus": [_empty_gpu()],
                    "netDownBps": None,
                    "netUpBps": None,
                    "disks": [],
                    "uptimeSec": None,
                },
                "media": None,
                "audio": {"volume": 0, "muted": False, "canControl": False},
                "ping": None,
            }
    out = dict(val)
    out["ok"] = True
    ts = val.get("ts")
    out["ageMs"] = max(0, now_ms() - ts) if isinstance(ts, (int, float)) else int((LOCAL_STATE_CACHE.age() or 0) * 1000)
    return out


# ----------------------------------------------------------------------------
# /api/work — Hermes fleet, read locally from hermes state.db (read-only)
# ----------------------------------------------------------------------------
WORK_CACHE = Cache()
WORK_LOCK = threading.Lock()
HERMES_ACTIVE_SEC = 120.0
HERMES_RECENT_SEC = 3600.0


def _hermes_root():
    local = os.environ.get("LOCALAPPDATA") or os.path.expandvars(r"%LOCALAPPDATA%")
    return Path(local) / "hermes"


def _hermes_profile_dbs():
    root = _hermes_root()
    out = []
    try:
        if (root / "state.db").is_file():
            out.append(("default", root / "state.db"))
        pdir = root / "profiles"
        if pdir.is_dir():
            for d in sorted(pdir.iterdir()):
                try:
                    if d.is_dir() and (d / "state.db").is_file():
                        out.append((d.name, d / "state.db"))
                except Exception:
                    continue
    except Exception:
        return out
    return out


def _sqlite_ro(db):
    return sqlite3.connect("file:" + Path(db).as_posix() + "?mode=ro", uri=True, timeout=2.0)


def _ms_from_sec(v):
    if not isinstance(v, (int, float)) or v != v:
        return None
    try:
        if v <= 0:
            return None
        if v < 1e12:
            return int(round(v * 1000))
        return int(round(v))
    except Exception:
        return None


def _project_from_cwd(cwd, fallback):
    if isinstance(cwd, str) and cwd.strip():
        p = cwd.strip().rstrip("\\/")
        name = p.replace("/", "\\").split("\\")[-1]
        if name:
            return name
    return fallback or "hermes"


def build_work_payload():
    now = time.time()
    dbs = _hermes_profile_dbs()
    if not dbs:
        return {"ok": True, "sessions": [], "hermes": {"online": False, "agents": []}}
    agents = []
    sessions = []
    any_db = False
    for prof, db in dbs:
        try:
            con = _sqlite_ro(db)
        except Exception:
            continue
        try:
            any_db = True
            row = con.execute(
                "select count(*), "
                "sum(coalesce(input_tokens,0)+coalesce(output_tokens,0)), "
                "sum(coalesce(actual_cost_usd, estimated_cost_usd, 0)), "
                "max(last_activity_at) "
                "from sessions where coalesce(archived,0)=0 and coalesce(hidden,0)=0"
            ).fetchone()
            count = int(row[0] or 0) if row else 0
            tokens = int(row[1] or 0) if row and row[1] is not None else 0
            cost = float(row[2] or 0) if row and row[2] is not None else 0.0
            last_act = row[3] if row else None
            model = None
            try:
                mrow = con.execute(
                    "select model from sessions where coalesce(archived,0)=0 and coalesce(hidden,0)=0 "
                    "and model is not null and model != '' group by model order by count(*) desc limit 1"
                ).fetchone()
                if mrow:
                    model = mrow[0]
            except Exception:
                model = None
            last_ms = _ms_from_sec(last_act)
            busy = bool(last_act and (now - float(last_act)) <= HERMES_ACTIVE_SEC)
            agents.append({
                "name": prof,
                "status": "busy" if busy else "offline",
                "tokens": tokens,
                "cost": round(cost, 4),
                "sessions": count,
                "lastActive": last_ms,
                "model": model,
            })
            # recent/live sessions for this profile
            try:
                cutoff = now - HERMES_RECENT_SEC
                srows = con.execute(
                    "select id, source, title, display_name, model, started_at, last_activity_at, "
                    "input_tokens, output_tokens, cache_read_tokens, reasoning_tokens, cwd, message_count "
                    "from sessions where coalesce(archived,0)=0 and coalesce(hidden,0)=0 "
                    "and last_activity_at is not null and last_activity_at >= ? "
                    "order by last_activity_at desc limit 20",
                    (cutoff,),
                ).fetchall()
            except Exception:
                srows = []
            for sr in srows:
                (sid, source, title, display_name, smodel, started_at, last_activity_at,
                 in_tok, out_tok, cache_tok, reason_tok, cwd, _msgc) = sr
                sid_s = str(sid or "")
                raw_id = sid_s[6:] if sid_s.startswith("local-") else sid_s
                project = _project_from_cwd(cwd, prof)
                suffix = raw_id[-6:] if len(raw_id) >= 6 else raw_id
                nm = (project.lower() + "-" + suffix) if suffix else project.lower()
                in_t = int(in_tok or 0)
                out_t = int(out_tok or 0)
                la_ms = _ms_from_sec(last_activity_at)
                st_ms = _ms_from_sec(started_at)
                is_busy = bool(last_activity_at and (now - float(last_activity_at)) <= HERMES_ACTIVE_SEC)
                ttl = title if isinstance(title, str) and title.strip() else None
                if not ttl and isinstance(display_name, str) and display_name.strip():
                    ttl = display_name.strip()
                sessions.append({
                    "id": "hermes:" + sid_s,
                    "tool": "hermes",
                    "name": nm,
                    "project": project,
                    "status": "busy" if is_busy else "idle",
                    "waitingFor": None,
                    "since": la_ms,
                    "startedAt": st_ms,
                    "pid": None,
                    "model": smodel,
                    "effort": None,
                    "totalTokens": in_t + out_t,
                    "inputTokens": in_t,
                    "outputTokens": out_t,
                    "cachedInputTokens": int(cache_tok or 0),
                    "reasoningTokens": int(reason_tok or 0),
                    "lastInputTokens": None,
                    "contextWindow": None,
                    "turnStartedAt": None,
                    "outcome": None,
                    "lastTool": None,
                    "title": ttl,
                    "heartbeat": la_ms,
                    "recent": True,
                    "codexCompletedAt": None,
                    "untitledName": None,
                    "activity": None,
                    "activityId": None,
                    "credits": None,
                    "contextPercent": None,
                })
        except Exception:
            continue
        finally:
            try:
                con.close()
            except Exception:
                pass
    if not any_db:
        return {"ok": True, "sessions": [], "hermes": {"online": False, "agents": []}}
    agents.sort(key=lambda a: (-(a.get("lastActive") or 0)))
    sessions.sort(key=lambda s: (0 if s.get("status") == "busy" else 1, -(s.get("heartbeat") or 0)))
    return {
        "ok": True,
        "sessions": sessions[:30],
        "hermes": {"online": True, "titles": True, "agents": agents},
    }


def handle_work():
    val, _ = WORK_CACHE.get(2.0)
    if isinstance(val, dict):
        out = dict(val)
        out["ok"] = True
        return out
    try:
        with WORK_LOCK:
            val, _ = WORK_CACHE.get(2.0)
            if not isinstance(val, dict):
                val = build_work_payload()
                WORK_CACHE.set(val)
            out = dict(val)
            out["ok"] = True
            return out
    except Exception:
        return {"ok": True, "sessions": [], "hermes": {"online": False, "agents": []}}


# ----------------------------------------------------------------------------
# /api/tasks (read-only sqlite)
# ----------------------------------------------------------------------------
KANBAN_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _kanban_dir():
    return Path(os.path.expandvars(r"%LOCALAPPDATA%\hermes\kanban"))


def _kanban_legacy_db():
    return Path(os.path.expandvars(r"%LOCALAPPDATA%\hermes\kanban.db"))


def _kanban_active():
    """Active board slug from kanban/current, or None when unset/invalid."""
    try:
        raw = (_kanban_dir() / "current").read_text(encoding="utf-8").strip()
        return raw if KANBAN_SLUG_RE.match(raw) else None
    except Exception:
        return None


def _kanban_db_for(board=None):
    """Resolve a board slug to its sqlite DB path (may not exist). None if invalid."""
    try:
        if board is None:
            envdb = os.environ.get("INKWELL_KANBAN_DB")
            if envdb:
                p = Path(envdb)
                if p.exists():
                    return p
            board = _kanban_active() or "default"
        if not isinstance(board, str) or not KANBAN_SLUG_RE.match(board):
            return None
        if board == "default":
            return _kanban_legacy_db()
        return _kanban_dir() / "boards" / board / "kanban.db"
    except Exception:
        return None


def _kanban_slug_of(db):
    """Best-effort slug label for a resolved DB path."""
    try:
        p = Path(db).resolve()
        if p == _kanban_legacy_db().resolve():
            return "default"
        bdir = (_kanban_dir() / "boards").resolve()
        if p.name.lower() == "kanban.db" and p.parent.parent == bdir:
            s = p.parent.name
            if KANBAN_SLUG_RE.match(s):
                return s
    except Exception:
        pass
    return _kanban_active() or "default"


def handle_boards():
    try:
        active = _kanban_active() or "default"
        boards = []
        seen = set()

        def add(slug, name=None):
            if slug in seen or not KANBAN_SLUG_RE.match(slug):
                return
            nm = name.strip() if isinstance(name, str) and name.strip() else slug.replace("-", " ").title()
            boards.append({"slug": slug, "name": nm})
            seen.add(slug)

        legacy = _kanban_legacy_db()
        if legacy.exists():
            add("default", "Default")
        bdir = _kanban_dir() / "boards"
        if bdir.is_dir():
            for child in sorted(bdir.iterdir()):
                try:
                    if not child.is_dir():
                        continue
                    slug = child.name
                    if not KANBAN_SLUG_RE.match(slug) or slug in seen:
                        continue
                    meta = {}
                    bj = child / "board.json"
                    if bj.exists():
                        try:
                            parsed = json.loads(bj.read_text(encoding="utf-8"))
                            if isinstance(parsed, dict):
                                meta = parsed
                        except Exception:
                            meta = {}
                    if meta.get("archived") is True:
                        continue
                    if slug != active and not (child / "kanban.db").exists():
                        continue
                    add(slug, meta.get("name"))
                except Exception:
                    continue
        if active not in seen:
            bpath = bdir / active / "kanban.db"
            bjson = bdir / active / "board.json"
            if active == "default" or bpath.exists() or bjson.exists():
                name = None
                try:
                    if bjson.exists():
                        parsed = json.loads(bjson.read_text(encoding="utf-8"))
                        if isinstance(parsed, dict):
                            name = parsed.get("name")
                except Exception:
                    name = None
                add(active, name or ("Default" if active == "default" else None))
        boards.sort(key=lambda b: (0 if b["slug"] == active else 1, (b.get("name") or b["slug"]).lower()))
        return {"ok": True, "active": active, "boards": boards}
    except Exception:
        return {"ok": False, "boards": []}


def handle_tasks(board=None):
    counts = {"running": 0, "ready": 0, "blocked": 0, "todo": 0}
    if isinstance(board, str):
        board = board.strip()
        if not board:
            board = None
    if board is not None and (not isinstance(board, str) or not KANBAN_SLUG_RE.match(board)):
        return {"tasks": [], "counts": counts, "board": str(board), "error": "unknown board"}
    if board is not None:
        slug = board
        db = _kanban_db_for(slug)
        if db is None or not db.exists():
            return {"tasks": [], "counts": counts, "board": slug, "error": "unknown board"}
    else:
        db = _kanban_db_for(None)
        if db is None:
            return {"tasks": [], "counts": counts, "board": _kanban_active() or "default", "error": "no_board"}
        slug = _kanban_slug_of(db)
        if not db.exists():
            return {"tasks": [], "counts": counts, "board": slug, "error": "kanban db not found"}
    con = None
    try:
        uri = "file:" + db.as_posix() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=2.0)
        cur = con.execute(
            "SELECT id,title,status,assignee,priority,created_at FROM tasks "
            "WHERE status NOT IN ('done','archived') ORDER BY created_at DESC LIMIT 30"
        )
        tasks = []
        for tid, title, status, assignee, priority, created_at in cur.fetchall():
            if isinstance(created_at, (int, float)) and 0 < created_at < 1e12:
                created_at = int(created_at * 1000)  # normalise epoch seconds -> ms
            tasks.append({
                "id": tid,
                "title": title,
                "status": status,
                "assignee": assignee,
                "priority": priority,
                "created_at": created_at,
            })
            if status in counts:
                counts[status] += 1
            elif status in ("review", "scheduled", "triage"):
                counts[status] = counts.get(status, 0) + 1
        return {"tasks": tasks, "counts": counts, "board": slug}
    except Exception as e:
        return {"tasks": [], "counts": counts, "board": slug, "error": str(e)}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


# ----------------------------------------------------------------------------
# /api/weather
# ----------------------------------------------------------------------------
def weather_location():
    w = CONFIG.get("weather") if isinstance(CONFIG.get("weather"), dict) else {}
    name = w.get("name") or w.get("city")
    if not isinstance(name, str) or not name:
        name = DENVER["city"]
    lat = w.get("lat")
    lon = w.get("lon")
    if not isinstance(lat, (int, float)) or isinstance(lat, bool):
        lat = DENVER["lat"]
    if not isinstance(lon, (int, float)) or isinstance(lon, bool):
        lon = DENVER["lon"]
    unit = w.get("unit") or CONFIG.get("unit") or "F"
    if not isinstance(unit, str) or not unit:
        unit = "F"
    return name, lat, lon, unit


def _moon_jde(k, kind="new"):
    """Truncated Meeus 'Phases of the Moon' (Astronomical Algorithms ch. 49).

    kind: "new" (k + 0), "first" (k + 0.25), "full" (k + 0.5), "last" (k + 0.75).
    Quarter kinds add the quarter correction series plus/minus W.
    """
    T = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * T ** 2
           - 0.000000150 * T ** 3 + 0.00000000073 * T ** 4)
    E = 1 - 0.002516 * T - 0.0000074 * T ** 2
    M = math.radians(2.5534 + 29.10535670 * k - 0.0000014 * T ** 2 - 0.00000011 * T ** 3)
    Mp = math.radians(201.5643 + 385.81693528 * k + 0.0107582 * T ** 2
                      + 0.00001238 * T ** 3 - 0.000000058 * T ** 4)
    F = math.radians(160.7108 + 390.67050284 * k - 0.0016118 * T ** 2
                     - 0.00000227 * T ** 3 + 0.000000011 * T ** 4)
    Om = math.radians(124.7746 - 1.56375588 * k + 0.0020672 * T ** 2 + 0.00000215 * T ** 3)
    s = math.sin
    if kind == "full":
        corr = (-0.40614 * s(Mp) + 0.17302 * E * s(M) + 0.01614 * s(2 * Mp)
                + 0.01043 * s(2 * F) + 0.00734 * E * s(Mp - M) - 0.00515 * E * s(Mp + M)
                + 0.00209 * E * E * s(2 * M) - 0.00111 * s(Mp - 2 * F) - 0.00057 * s(Mp + 2 * F)
                + 0.00056 * E * s(2 * Mp + M) - 0.00042 * s(3 * Mp) + 0.00042 * E * s(M + 2 * F)
                + 0.00038 * E * s(M - 2 * F) - 0.00024 * E * s(2 * Mp - M) - 0.00017 * s(Om))
    elif kind == "new":
        corr = (-0.40720 * s(Mp) + 0.17241 * E * s(M) + 0.01608 * s(2 * Mp)
                + 0.01039 * s(2 * F) + 0.00739 * E * s(Mp - M) - 0.00514 * E * s(Mp + M)
                + 0.00208 * E * E * s(2 * M) - 0.00111 * s(Mp - 2 * F) - 0.00057 * s(Mp + 2 * F)
                + 0.00056 * E * s(2 * Mp + M) - 0.00042 * s(3 * Mp) + 0.00042 * E * s(M + 2 * F)
                + 0.00038 * E * s(M - 2 * F) - 0.00024 * E * s(2 * Mp - M) - 0.00017 * s(Om)
                - 0.00007 * s(Mp + 2 * M))
    else:  # "first" or "last" quarter
        corr = (-0.62801 * s(Mp) + 0.17172 * E * s(M) - 0.01183 * E * s(Mp + M)
                + 0.00862 * s(2 * Mp) + 0.00804 * s(2 * F) + 0.00454 * E * s(Mp - M)
                + 0.00204 * E * E * s(2 * M) - 0.00180 * s(Mp - 2 * F) - 0.00070 * s(Mp + 2 * F)
                - 0.00040 * s(3 * Mp) - 0.00034 * E * s(2 * Mp - M) + 0.00032 * E * s(M + 2 * F)
                + 0.00032 * E * s(M - 2 * F) - 0.00028 * E * E * s(Mp + 2 * M)
                + 0.00027 * E * s(2 * Mp + M) - 0.00017 * s(Om) - 0.00005 * s(Mp - M - 2 * F)
                + 0.00004 * s(2 * Mp + 2 * F) - 0.00004 * s(Mp + M + 2 * F)
                + 0.00003 * s(Mp - M + 2 * F) + 0.00003 * s(3 * Mp + M)
                + 0.00003 * s(4 * Mp) - 0.00002 * s(Mp - 3 * F)
                - 0.00002 * s(Mp + F - 2 * M) + 0.00002 * s(2 * Mp - F)
                + 0.00002 * s(2 * Mp + F + 2 * F) - 0.00002 * s(2 * Mp - F - 2 * F))
        W = (0.00306 - 0.00038 * E * math.cos(M) + 0.00026 * math.cos(Mp)
             - 0.00002 * math.cos(Mp - M) + 0.00002 * math.cos(Mp + M)
             + 0.00002 * math.cos(2 * F))
        corr += W if kind == "first" else -W
    return jde + corr - 69.0 / 86400.0  # TT -> UTC (~69 s)


def _jde_ms(jde):
    return int(round((jde - 2440587.5) * 86400000.0))


def _moon_name_slug(phase):
    if phase < 0.034 or phase >= 0.966:
        return "New Moon", "new"
    if phase < 0.216:
        return "Waxing Crescent", "waxing-crescent"
    if phase < 0.284:
        return "First Quarter", "first-quarter"
    if phase < 0.466:
        return "Waxing Gibbous", "waxing-gibbous"
    if phase < 0.534:
        return "Full Moon", "full"
    if phase < 0.716:
        return "Waning Gibbous", "waning-gibbous"
    if phase < 0.784:
        return "Last Quarter", "last-quarter"
    return "Waning Crescent", "waning-crescent"


def _moon_k_for_new(t_ms):
    """Largest integer k whose new-moon instant is <= t_ms."""
    jde_t = t_ms / 86400000.0 + 2440587.5
    year = datetime.fromtimestamp(t_ms / 1000.0).year
    k = int((year - 2000) * 12.3685)
    for _ in range(200):
        if _moon_jde(k, "new") <= jde_t:
            break
        k -= 1
    for _ in range(200):
        if _moon_jde(k + 1, "new") > jde_t:
            break
        k += 1
    return k


def _moon_events(k):
    """(new, first quarter, full, last quarter, next new) in ms epoch for lunation k."""
    return (
        _jde_ms(_moon_jde(k, "new")),
        _jde_ms(_moon_jde(k + 0.25, "first")),
        _jde_ms(_moon_jde(k + 0.5, "full")),
        _jde_ms(_moon_jde(k + 0.75, "last")),
        _jde_ms(_moon_jde(k + 1, "new")),
    )


def _moon_at(t_ms):
    """Moon state at instant t_ms: piece-wise linear elongation between phase events."""
    k = _moon_k_for_new(t_ms)
    n0, fq, full, lq, n1 = _moon_events(k)
    marks = ((n0, 0.0), (fq, 90.0), (full, 180.0), (lq, 270.0), (n1, 360.0))
    elong = 360.0
    if t_ms <= n0:
        elong = 0.0
    else:
        for (ta, ea), (tb, eb) in zip(marks, marks[1:]):
            if t_ms <= tb:
                span = tb - ta
                elong = ea if span <= 0 else ea + (eb - ea) * (t_ms - ta) / span
                break
    elong = max(0.0, min(360.0, elong))
    phase = elong / 360.0
    illum = int(round((1 - math.cos(math.radians(elong))) / 2 * 100))
    name, slug = _moon_name_slug(phase)
    next_full = full if full > t_ms else _jde_ms(_moon_jde(k + 1.5, "full"))
    return {
        "phase": phase,
        "illum": illum,
        "name": name,
        "slug": slug,
        "waxing": elong < 180.0,
        "ageDays": max(0, t_ms - n0) / 86400000.0,
        "nextFull": next_full,
        "nextNew": n1,
    }


def moon_info(now=None):
    now = int(now if now is not None else now_ms())
    cur = _moon_at(now)
    days = []
    for i in range(5):
        t = now + i * 86400000
        st = cur if i == 0 else _moon_at(t)
        days.append({
            "date": datetime.fromtimestamp(t / 1000.0).strftime("%Y-%m-%d"),
            "phase": round(st["phase"], 3),
            "illum": st["illum"],
            "slug": st["slug"],
        })
    return {
        "phase": round(cur["phase"], 3),
        "ageDays": round(cur["ageDays"], 1),
        "illum": cur["illum"],
        "name": cur["name"],
        "slug": cur["slug"],
        "waxing": cur["waxing"],
        "nextFull": {
            "at": cur["nextFull"],
            "inDays": round((cur["nextFull"] - now) / 86400000.0, 1),
        },
        "nextNew": {
            "at": cur["nextNew"],
            "inDays": round((cur["nextNew"] - now) / 86400000.0, 1),
        },
        "days": days,
    }


def fetch_weather():
    city, lat, lon, unit = weather_location()
    is_metric = unit.upper() == "C"
    qs = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset",
        "hourly": "temperature_2m,weather_code,precipitation_probability",
        "timezone": "auto",
        "temperature_unit": "celsius" if is_metric else "fahrenheit",
        "wind_speed_unit": "kmh" if is_metric else "mph",
        "forecast_days": 5,
    })
    url = "https://api.open-meteo.com/v1/forecast?" + qs
    req = urllib.request.Request(url, headers={"User-Agent": f"Inkwell/{VERSION} (tablet dashboard)"})
    with urllib.request.urlopen(req, timeout=8) as r:
        raw = json.loads(r.read().decode("utf-8", "replace"))
    cur = raw.get("current") or {}
    daily = raw.get("daily") or {}
    hourly = raw.get("hourly") or {}
    days = []
    for i, d in enumerate((daily.get("time") or [])[:5]):
        days.append({
            "date": d,
            "max": (daily.get("temperature_2m_max") or [None] * 5)[i],
            "min": (daily.get("temperature_2m_min") or [None] * 5)[i],
            "code": (daily.get("weather_code") or [None] * 5)[i],
        })
    hrs = []
    htime = hourly.get("time") or []
    htemp = hourly.get("temperature_2m") or []
    hcode = hourly.get("weather_code") or []
    hprec = hourly.get("precipitation_probability") or []
    for i in range(min(24, len(htime))):
        hrs.append({
            "time": htime[i],
            "temp": htemp[i] if i < len(htemp) else None,
            "code": hcode[i] if i < len(hcode) else None,
            "precip": hprec[i] if i < len(hprec) else None,
        })
    out = {
        "ok": True,
        "city": city,
        "unit": "C" if is_metric else "F",
        "now": {
            "temp": cur.get("temperature_2m"),
            "feels": cur.get("apparent_temperature"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind": cur.get("wind_speed_10m"),
            "code": cur.get("weather_code"),
            "isDay": cur.get("is_day", 1),
        },
        "days": days,
        "hourly": hrs,
        "sunrise": (daily.get("sunrise") or [None])[0],
        "sunset": (daily.get("sunset") or [None])[0],
        "updated": now_ms(),
    }
    try:
        out["moon"] = moon_info()
    except Exception:
        pass
    return out


def clear_weather_cache():
    with WEATHER_LOCK:
        WEATHER_CACHE.value = None
        WEATHER_CACHE.fetched = 0.0


def handle_weather():
    val, _ = WEATHER_CACHE.get(600)
    if val is not None:
        return val
    with WEATHER_LOCK:
        val, _ = WEATHER_CACHE.get(600)
        if val is not None:
            return val
        try:
            val = fetch_weather()
            WEATHER_CACHE.set(val)
            return val
        except Exception as e:
            err_code = "timeout" if "timed out" in str(e).lower() else "network"
            stale = WEATHER_CACHE.value
            if stale is not None:
                out = dict(stale)
                out["stale"] = True
                out["error"] = err_code
                return out
            return {"ok": False, "error": err_code}


def geocode_place(name):
    """Open-Meteo geocode; returns dict or raises RuntimeError('upstream')."""
    qs = urllib.parse.urlencode({"name": name, "count": 1, "language": "en", "format": "json"})
    url = "https://geocoding-api.open-meteo.com/v1/search?" + qs
    req = urllib.request.Request(url, headers={"User-Agent": f"Inkwell/{VERSION} (tablet dashboard)"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        raise RuntimeError("upstream")
    results = raw.get("results") if isinstance(raw, dict) else None
    if not isinstance(results, list) or not results:
        return None
    r0 = results[0] if isinstance(results[0], dict) else {}
    place = r0.get("name")
    lat = r0.get("latitude")
    lon = r0.get("longitude")
    if not isinstance(place, str) or not place.strip():
        return None
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None
    admin1 = r0.get("admin1") if isinstance(r0.get("admin1"), str) else ""
    cc = r0.get("country_code") if isinstance(r0.get("country_code"), str) else ""
    label = place.strip()
    region = admin1.strip()
    if region and region.lower() != label.lower():
        label = f"{label}, {region}"
    elif cc:
        label = f"{label}, {cc.upper()}"
    return {"name": label, "lat": float(lat), "lon": float(lon)}


def handle_weather_location(name):
    global CONFIG
    if not isinstance(name, str):
        return {"ok": False, "error": "bad_name"}, 400
    name = name.strip()
    if not name or len(name) > 120:
        return {"ok": False, "error": "bad_name"}, 400
    try:
        hit = geocode_place(name)
    except RuntimeError:
        return {"ok": False, "error": "upstream"}, 502
    if not hit:
        return {"ok": False, "error": "not_found"}, 404
    raw = read_raw_config()
    if raw is None:
        raw = copy.deepcopy(CONFIG)
    w = raw.get("weather") if isinstance(raw.get("weather"), dict) else {}
    w["name"] = hit["name"]
    w["lat"] = hit["lat"]
    w["lon"] = hit["lon"]
    if not isinstance(w.get("unit"), str) or not w.get("unit"):
        w["unit"] = str(raw.get("unit") or CONFIG.get("unit") or "F")
    raw["weather"] = w
    try:
        write_config_atomic(raw)
    except Exception:
        return {"ok": False, "error": "write_failed"}, 500
    CONFIG = load_config()
    clear_weather_cache()
    return {"ok": True, "name": hit["name"], "lat": hit["lat"], "lon": hit["lon"]}, 200


# ----------------------------------------------------------------------------
# Google Calendar + Gmail (read-only OAuth, stdlib urllib)
# ----------------------------------------------------------------------------
GOOGLE_LOCK = threading.RLock()          # token refresh + pending oauth states
GOOGLE_CAL_LOCK = threading.Lock()
GOOGLE_MAIL_LOCK = threading.Lock()
GOOGLE_STATE_LOCK = threading.RLock()
GOOGLE_RING_LOCK = threading.Lock()
GOOGLE_EVAL_LOCK = threading.Lock()
GOOGLE_CAL_CACHE = Cache()
GOOGLE_MAIL_CACHE = Cache()
GOOGLE_ERROR = ""
GOOGLE_NEEDS_RECONNECT = False
GOOGLE_PENDING = {}
GOOGLE_RING = []                         # last 20 emitted announcements
GOOGLE_STATE = None                      # loaded from google-state.json
GOOGLE_STATE_PATH = ROOT / "google-state.json"
_LAST_EVAL = 0.0
TAG_RE = re.compile(r"<[^>]+>")
GOOGLE_SCOPES = (
    "openid email "
    "https://www.googleapis.com/auth/calendar.readonly "
    "https://www.googleapis.com/auth/gmail.readonly"
)


class GoogleError(Exception):
    pass


def _now():
    """Clock seam for announcement rules (tests may monkeypatch this)."""
    return time.time()


def _int_or(val, default, lo, hi):
    try:
        if isinstance(val, bool):
            raise ValueError
        n = int(val)
    except Exception:
        return default
    return max(lo, min(hi, n))


def _google_config():
    g = CONFIG.get("google")
    out = copy.deepcopy(DEFAULT_GOOGLE)
    if isinstance(g, dict):
        for k, v in g.items():
            if k == "notify" and isinstance(v, dict):
                out["notify"].update(v)
            else:
                out[k] = v
    return out


def _google_clear_cache(c):
    with c.lock:
        c.value = None
        c.fetched = 0.0


def _google_set_error(msg, needs_reconnect=False):
    global GOOGLE_ERROR, GOOGLE_NEEDS_RECONNECT
    GOOGLE_ERROR = str(msg or "")[:200]
    if needs_reconnect:
        GOOGLE_NEEDS_RECONNECT = True


def _google_clear_error():
    global GOOGLE_ERROR, GOOGLE_NEEDS_RECONNECT
    GOOGLE_ERROR = ""
    GOOGLE_NEEDS_RECONNECT = False


def _google_write_cfg(mutator):
    """Merge-defaults google section, mutate, save atomically, reload CONFIG."""
    global CONFIG
    raw = read_raw_config()
    if raw is None:
        raw = copy.deepcopy(CONFIG)
    g = raw.get("google") if isinstance(raw.get("google"), dict) else {}
    merged = copy.deepcopy(DEFAULT_GOOGLE)
    for k, v in g.items():
        if k == "notify" and isinstance(v, dict):
            merged["notify"].update(v)
        else:
            merged[k] = v
    mutator(merged)
    raw["google"] = merged
    write_config_atomic(raw)
    CONFIG = load_config()


# ---- google-state.json (emitted keys, unread baseline, announced mail) ----
def _google_state_load():
    global GOOGLE_STATE
    if GOOGLE_STATE is not None:
        return GOOGLE_STATE
    st = {"emitted": {}, "unreadBaseline": None, "mailAnnounced": {}}
    try:
        if GOOGLE_STATE_PATH.exists():
            raw = json.loads(GOOGLE_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if isinstance(raw.get("emitted"), dict):
                    st["emitted"] = {k: v for k, v in raw["emitted"].items() if isinstance(k, str)}
                if isinstance(raw.get("mailAnnounced"), dict):
                    st["mailAnnounced"] = {k: v for k, v in raw["mailAnnounced"].items() if isinstance(k, str)}
                if isinstance(raw.get("unreadBaseline"), list):
                    st["unreadBaseline"] = [x for x in raw["unreadBaseline"] if isinstance(x, str)]
    except Exception:
        pass
    GOOGLE_STATE = st
    return st


def _google_state_save():
    st = GOOGLE_STATE
    if st is None:
        return
    try:
        tmp = GOOGLE_STATE_PATH.with_name(GOOGLE_STATE_PATH.name + ".tmp")
        tmp.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, GOOGLE_STATE_PATH)
    except Exception:
        pass


def _google_state_reset_locked():
    global GOOGLE_STATE
    GOOGLE_STATE = {"emitted": {}, "unreadBaseline": None, "mailAnnounced": {}}
    _google_state_save()


def _google_ring_clear():
    with GOOGLE_RING_LOCK:
        GOOGLE_RING.clear()


# ---- HTTP helpers ----
def _google_post_form(url, fields, timeout=12):
    data = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            try:
                return r.status, json.loads(body.decode("utf-8", "replace"))
            except Exception:
                return r.status, None
    except urllib.error.HTTPError as e:
        raw = b""
        try:
            raw = e.read()
        except Exception:
            pass
        try:
            parsed = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            parsed = None
        return e.code, parsed
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise GoogleError("timeout")
        raise GoogleError("network error")
    except (socket.timeout, TimeoutError):
        raise GoogleError("timeout")
    except Exception:
        raise GoogleError("network error")


def _google_token(force=False):
    """Return a valid access token, refreshing via refresh_token when needed."""
    with GOOGLE_LOCK:
        g = _google_config()
        tok = str(g.get("accessToken") or "")
        try:
            exp = float(g.get("tokenExpires") or 0)
        except Exception:
            exp = 0.0
        if not force and tok and exp > time.time() + 60:
            return tok
        rt = str(g.get("refreshToken") or "")
        if not rt:
            raise GoogleError("not_connected")
        cid = str(g.get("clientId") or "").strip()
        sec = str(g.get("clientSecret") or "").strip()
        if not cid or not sec:
            raise GoogleError("not_configured")
        status, data = _google_post_form(GOOGLE_OAUTH_BASE + "/token", {
            "client_id": cid,
            "client_secret": sec,
            "refresh_token": rt,
            "grant_type": "refresh_token",
        })
        if status != 200 or not isinstance(data, dict) or not data.get("access_token"):
            err = str(data.get("error") or "") if isinstance(data, dict) else ""
            if err == "invalid_grant":
                _google_set_error("invalid_grant — reconnect Google", needs_reconnect=True)
                raise GoogleError("invalid_grant")
            if status:
                _google_set_error(f"HTTP {status}")
                raise GoogleError(f"HTTP {status}")
            _google_set_error("token refresh failed")
            raise GoogleError("token refresh failed")
        now = time.time()
        try:
            expires_in = float(data.get("expires_in") or 3600)
        except Exception:
            expires_in = 3600.0
        new_access = str(data.get("access_token") or "")
        new_exp = int(now + expires_in - 60)
        new_refresh = str(data.get("refresh_token") or "")

        def apply(gg):
            gg["accessToken"] = new_access
            gg["tokenExpires"] = new_exp
            if new_refresh:
                gg["refreshToken"] = new_refresh

        _google_write_cfg(apply)
        _google_clear_error()
        return new_access


def _google_api_get(path, retry=True):
    tok = _google_token()
    url = GOOGLE_API_BASE + path
    for attempt in range(2):
        req = urllib.request.Request(
            url, headers={"Authorization": "Bearer " + tok, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                raw = r.read()
                try:
                    data = json.loads(raw.decode("utf-8", "replace"))
                except Exception:
                    _google_set_error("bad response")
                    raise GoogleError("bad response")
                _google_clear_error()
                return data if isinstance(data, dict) else {}
        except urllib.error.HTTPError as e:
            try:
                e.read()
            except Exception:
                pass
            if e.code == 401 and attempt == 0 and retry:
                tok = _google_token(force=True)
                continue
            if e.code == 401:
                _google_set_error("HTTP 401")
                raise GoogleError("HTTP 401")
            _google_set_error(f"HTTP {e.code}")
            raise GoogleError(f"HTTP {e.code}")
        except GoogleError:
            raise
        except urllib.error.URLError as e:
            reason = getattr(e, "reason", None)
            if isinstance(reason, (socket.timeout, TimeoutError)):
                _google_set_error("timeout")
                raise GoogleError("timeout")
            _google_set_error("network error")
            raise GoogleError("network error")
        except (socket.timeout, TimeoutError):
            _google_set_error("timeout")
            raise GoogleError("timeout")
        except Exception:
            _google_set_error("network error")
            raise GoogleError("network error")
    _google_set_error("HTTP 401")
    raise GoogleError("HTTP 401")


# ---- calendar ----
def _parse_google_dt(s):
    if not isinstance(s, str) or not s:
        return None
    t = s.strip()
    if t.endswith("Z") or t.endswith("z"):
        t = t[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(t)
    except Exception:
        return None


def _normalize_google_event(it):
    if not isinstance(it, dict):
        return None
    if it.get("status") == "cancelled":
        return None
    start = it.get("start") if isinstance(it.get("start"), dict) else {}
    end = it.get("end") if isinstance(it.get("end"), dict) else {}
    sdt_raw = start.get("dateTime")
    sdate_raw = start.get("date")
    if isinstance(sdt_raw, str) and sdt_raw:
        dt = _parse_google_dt(sdt_raw)
        if dt is None:
            return None
        local = dt.astimezone() if dt.tzinfo is not None else dt
        date = local.strftime("%Y-%m-%d")
        time_s = local.strftime("%H:%M")
        all_day = False
        start_iso = sdt_raw
    elif isinstance(sdate_raw, str) and sdate_raw:
        try:
            d = datetime.strptime(sdate_raw[:10], "%Y-%m-%d")
        except Exception:
            return None
        date = d.strftime("%Y-%m-%d")
        time_s = None
        all_day = True
        start_iso = sdate_raw
    else:
        return None
    end_raw = end.get("dateTime") or end.get("date") or ""
    return {
        "id": str(it.get("id") or ""),
        "title": str(it.get("summary") or "(no title)"),
        "date": date,
        "time": time_s,
        "start": start_iso,
        "end": str(end_raw),
        "allDay": all_day,
        "source": "google",
    }


def _fetch_google_calendar():
    g = _google_config()
    cal_id = str(g.get("calendarId") or "primary")
    now = _now()
    tmin = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmax = datetime.fromtimestamp(now + 60 * 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    qs = urllib.parse.urlencode({
        "timeMin": tmin,
        "timeMax": tmax,
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": "250",
    })
    path = "/calendar/v3/calendars/" + urllib.parse.quote(cal_id, safe="") + "/events?" + qs
    data = _google_api_get(path)
    items = []
    for it in (data.get("items") or []):
        ev = _normalize_google_event(it)
        if ev is not None:
            items.append(ev)
    return items


def _google_calendar_data(force=False):
    """Return (items, error). Cached for pollCalendarSec."""
    g = _google_config()
    if not str(g.get("refreshToken") or "").strip():
        return [], ""
    if GOOGLE_NEEDS_RECONNECT:
        return [], (GOOGLE_ERROR or "needs_reconnect")
    ttl = _int_or(g.get("pollCalendarSec"), 300, 60, 3600)
    if not force:
        val, _ = GOOGLE_CAL_CACHE.get(ttl)
        if val is not None:
            return val, ""
    with GOOGLE_CAL_LOCK:
        if not force:
            val, _ = GOOGLE_CAL_CACHE.get(ttl)
            if val is not None:
                return val, ""
        try:
            items = _fetch_google_calendar()
            GOOGLE_CAL_CACHE.set(items)
            return items, ""
        except GoogleError as e:
            _google_clear_cache(GOOGLE_CAL_CACHE)
            return [], (GOOGLE_ERROR or str(e))
        except Exception:
            _google_set_error("calendar failed")
            _google_clear_cache(GOOGLE_CAL_CACHE)
            return [], GOOGLE_ERROR


# ---- mail ----
def _parse_from_header(v):
    v = (v or "").strip()
    if not v:
        return "", ""
    m = re.match(r'^\s*"?([^"<]*?)"?\s*<([^>]+)>\s*$', v)
    if m:
        name = m.group(1).strip().strip('"').strip()
        addr = m.group(2).strip()
        if not name:
            name = addr.split("@")[0] if "@" in addr else addr
        return name, addr
    addr = v.strip().strip("<>").strip()
    local = addr.split("@")[0] if "@" in addr else addr
    return local, addr


def _clean_snippet(s, limit=120):
    if not isinstance(s, str):
        return ""
    t = html_lib.unescape(s)
    t = TAG_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limit]


def _fetch_gmail_message(mid):
    qs = urllib.parse.urlencode(
        {"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]}, doseq=True
    )
    data = _google_api_get(
        "/gmail/v1/users/me/messages/" + urllib.parse.quote(mid, safe="") + "?" + qs
    )
    headers = {}
    payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
    for hd in (payload.get("headers") or []):
        if isinstance(hd, dict):
            name = str(hd.get("name") or "").lower()
            if name in ("from", "subject", "date") and name not in headers:
                headers[name] = str(hd.get("value") or "")
    frm, addr = _parse_from_header(headers.get("from", ""))
    subject = headers.get("subject", "")
    ts = 0
    try:
        iv = int(str(data.get("internalDate") or ""))
        if 0 < iv < 10 ** 16:
            ts = iv if iv >= 10 ** 12 else iv * 1000
    except Exception:
        ts = 0
    date_iso = ""
    if ts:
        try:
            date_iso = datetime.fromtimestamp(ts / 1000.0, timezone.utc).isoformat().replace("+00:00", "Z")
        except Exception:
            date_iso = ""
    if not ts and headers.get("date"):
        try:
            dt = parsedate_to_datetime(headers["date"])
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            ts = int(dt.timestamp() * 1000)
            date_iso = dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        except Exception:
            pass
    labels = data.get("labelIds") if isinstance(data.get("labelIds"), list) else []
    return {
        "id": str(data.get("id") or mid),
        "from": frm or addr or "(unknown sender)",
        "fromAddress": addr,
        "subject": subject,
        "snippet": _clean_snippet(data.get("snippet") or ""),
        "date": date_iso,
        "ts": ts,
        "unread": "UNREAD" in labels,
    }


def _fetch_google_mail():
    # Newest 20 inbox messages (read + unread), sorted newest-first, keep 15.
    qs = urllib.parse.urlencode({"q": "in:inbox", "maxResults": 20})
    data = _google_api_get("/gmail/v1/users/me/messages?" + qs)
    mids = []
    for m in (data.get("messages") or []):
        if isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"]:
            mids.append(m["id"])
    mids = mids[:20]
    items = []
    for mid in mids:
        try:
            items.append(_fetch_gmail_message(mid))
        except GoogleError:
            raise
        except Exception:
            continue
    items.sort(
        key=lambda it: (it.get("ts") if isinstance(it.get("ts"), (int, float)) else 0, str(it.get("id") or "")),
        reverse=True,
    )
    items = items[:15]
    unread_items = [
        {"id": it["id"], "from": it["from"], "subject": it["subject"], "ts": it["ts"]}
        for it in items
        if it.get("unread")
    ]
    unread = None
    try:
        lab = _google_api_get("/gmail/v1/users/me/labels/INBOX")
        if isinstance(lab.get("messagesUnread"), int):
            unread = lab["messagesUnread"]
    except GoogleError as e:
        if GOOGLE_NEEDS_RECONNECT or str(e) in ("HTTP 401", "invalid_grant"):
            raise
        unread = None
    if unread is None:
        unread = len(unread_items)
        _google_clear_error()
    return items, unread_items, int(unread)


def _google_mail_payload(force=False):
    g = _google_config()
    base = {
        "connected": bool(str(g.get("refreshToken") or "").strip()),
        "account": str(g.get("account") or ""),
        "unread": 0,
        "items": [],
        "unreadItems": [],
        "error": "",
        "updated": now_ms(),
    }
    if not base["connected"]:
        return base
    if GOOGLE_NEEDS_RECONNECT:
        base["error"] = GOOGLE_ERROR or "needs_reconnect"
        return base
    ttl = _int_or(g.get("pollMailSec"), 120, 30, 1800)
    if not force:
        val, _ = GOOGLE_MAIL_CACHE.get(ttl)
        if val is not None:
            return dict(val)
    with GOOGLE_MAIL_LOCK:
        if not force:
            val, _ = GOOGLE_MAIL_CACHE.get(ttl)
            if val is not None:
                return dict(val)
        try:
            items, unread_items, unread = _fetch_google_mail()
            payload = {
                "connected": True,
                "account": str(_google_config().get("account") or ""),
                "unread": unread,
                "items": items,
                "unreadItems": unread_items,
                "error": "",
                "updated": now_ms(),
            }
            GOOGLE_MAIL_CACHE.set(payload)
            return payload
        except GoogleError as e:
            _google_clear_cache(GOOGLE_MAIL_CACHE)
            out = dict(base)
            out["error"] = GOOGLE_ERROR or str(e)
            out["updated"] = now_ms()
            return out
        except Exception:
            _google_set_error("mail failed")
            _google_clear_cache(GOOGLE_MAIL_CACHE)
            out = dict(base)
            out["error"] = GOOGLE_ERROR or "mail failed"
            out["updated"] = now_ms()
            return out


# ---- announcements (ring buffer + rules) ----
def _in_quiet_hours(hour, quiet_start, quiet_end):
    s = _int_or(quiet_start, 23, 0, 23)
    e = _int_or(quiet_end, 7, 0, 23)
    if s == e:
        return False
    if s > e:
        return hour >= s or hour < e
    return s <= hour < e


def _read_local_events():
    out = []
    try:
        p = ROOT / "events.json"
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for ev in raw:
                    if not isinstance(ev, dict):
                        continue
                    date = ev.get("date")
                    title = ev.get("title")
                    if not isinstance(date, str) or not isinstance(title, str):
                        continue
                    t = ev.get("time") if isinstance(ev.get("time"), str) and ev.get("time") else None
                    out.append({"date": date, "title": title, "time": t})
    except Exception:
        return []
    return out


def _local_event_id(ev):
    raw = f"{ev.get('date')}|{ev.get('time') or ''}|{ev.get('title')}"
    return "local-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _event_start_ms(ev):
    start = ev.get("start")
    if isinstance(start, str) and start and not ev.get("allDay", False):
        dt = _parse_google_dt(start)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp() * 1000)
    date = ev.get("date")
    t = ev.get("time")
    if isinstance(date, str) and isinstance(t, str) and re.match(r"^\d{1,2}:\d{2}$", t):
        try:
            hh, mm = [int(x) for x in t.split(":")[:2]]
            d = datetime.strptime(date, "%Y-%m-%d").replace(hour=hh, minute=mm)
            return int(d.timestamp() * 1000)
        except Exception:
            return None
    return None


def _announce_emit(new_items, emitted, key, kind, text, until):
    if key in emitted:
        return False
    ts = now_ms()
    emitted[key] = ts
    new_items.append({"id": key, "kind": kind, "text": text, "ts": ts, "until": int(until)})
    return True


def _evaluate_announcements():
    global _LAST_EVAL
    if not GOOGLE_EVAL_LOCK.acquire(blocking=False):
        return
    try:
        _LAST_EVAL = _now()
        _evaluate_announcements_locked()
    except Exception:
        pass
    finally:
        GOOGLE_EVAL_LOCK.release()


def _maybe_evaluate_announcements():
    if _now() - _LAST_EVAL < 5.0:
        return
    _evaluate_announcements()


def _evaluate_announcements_locked():
    now = _now()
    now_ms_v = int(now * 1000)
    g = _google_config()
    notify = g.get("notify") if isinstance(g.get("notify"), dict) else {}
    notify = dict(DEFAULT_GOOGLE["notify"], **notify)
    events_on = bool(notify.get("events", True))
    mail_on = bool(notify.get("mail", True))
    lead = _int_or(notify.get("leadMin"), 15, 0, 120)
    qs = _int_or(notify.get("quietStart"), 23, 0, 23)
    qe = _int_or(notify.get("quietEnd"), 7, 0, 23)
    connected = bool(str(g.get("refreshToken") or "").strip())
    local_now = datetime.fromtimestamp(now)
    today_str = local_now.strftime("%Y-%m-%d")
    now_hour = local_now.hour
    quiet_now = _in_quiet_hours(now_hour, qs, qe)

    local_events = _read_local_events()
    cal_events = []
    if connected and events_on:
        try:
            cal_events, _ = _google_calendar_data()
        except Exception:
            cal_events = []
    mail_payload = None
    if connected and mail_on:
        try:
            mail_payload = _google_mail_payload()
        except Exception:
            mail_payload = None

    new_items = []
    with GOOGLE_STATE_LOCK:
        st = _google_state_load()
        emitted = st.get("emitted")
        if not isinstance(emitted, dict):
            emitted = {}
            st["emitted"] = emitted
        cutoff = now_ms_v - 3 * 86400 * 1000
        changed = False
        for k in [k for k, v in emitted.items() if not isinstance(v, (int, float)) or v < cutoff]:
            emitted.pop(k, None)
            changed = True

        def timed_event(ev_id, title, start_ms):
            nonlocal changed
            if start_ms is None:
                return
            start_hour = datetime.fromtimestamp(start_ms / 1000.0).hour
            if _in_quiet_hours(start_hour, qs, qe):
                return
            if not (start_ms - lead * 60000 <= now_ms_v < start_ms):
                return
            key = f"evt:{ev_id}:{lead}"
            if key in emitted:
                return
            if lead == 0:
                text = f"{title} starts now"
            else:
                rem = max(1, int(math.ceil((start_ms - now_ms_v) / 60000.0)))
                text = f"{title} in {rem} min"
            if _announce_emit(new_items, emitted, key, "event", text, start_ms + 5 * 60000):
                changed = True

        if events_on:
            for ev in local_events:
                title = ev.get("title")
                if not isinstance(title, str):
                    continue
                if not ev.get("time"):
                    continue
                timed_event(_local_event_id(ev), title, _event_start_ms(ev))
            end_of_day = datetime(local_now.year, local_now.month, local_now.day) + timedelta(days=1)
            eod_ms = int(end_of_day.timestamp() * 1000) - 1
            for ev in cal_events:
                if not isinstance(ev, dict):
                    continue
                eid = str(ev.get("id") or "")
                title = str(ev.get("title") or "(no title)")
                if ev.get("allDay"):
                    date = ev.get("date")
                    if date == today_str and 8 <= now_hour <= 9 and not quiet_now:
                        key = f"allday:{eid}:{date}"
                        if key not in emitted:
                            if _announce_emit(new_items, emitted, key, "event", f"{title} is today", eod_ms):
                                changed = True
                    continue
                timed_event(eid, title, _event_start_ms(ev))

        if mail_on and connected and isinstance(mail_payload, dict) and mail_payload.get("connected"):
            items = mail_payload.get("unreadItems") if isinstance(mail_payload.get("unreadItems"), list) else []
            ids = [it.get("id") for it in items if isinstance(it, dict) and isinstance(it.get("id"), str)]
            baseline = st.get("unreadBaseline")
            if not isinstance(baseline, list):
                st["unreadBaseline"] = ids
                changed = True
            else:
                mail_ann = st.get("mailAnnounced")
                if not isinstance(mail_ann, dict):
                    mail_ann = {}
                    st["mailAnnounced"] = mail_ann
                for k in [k for k, v in mail_ann.items() if not isinstance(v, (int, float)) or v < cutoff]:
                    mail_ann.pop(k, None)
                    changed = True
                base_set = set(str(x) for x in baseline)
                candidates = []
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    mid = it.get("id")
                    if not isinstance(mid, str) or not mid:
                        continue
                    if mid in base_set or mid in mail_ann or ("mail:" + mid) in emitted:
                        continue
                    ts = it.get("ts") if isinstance(it.get("ts"), (int, float)) else 0
                    if ts > 0 and (now_ms_v - ts) > 12 * 3600 * 1000:
                        mail_ann[mid] = now_ms_v
                        changed = True
                        continue
                    candidates.append(it)
                candidates.sort(
                    key=lambda it: (it.get("ts") if isinstance(it.get("ts"), (int, float)) else 0),
                    reverse=True,
                )
                if candidates and not quiet_now:
                    it = candidates[0]
                    mid = it["id"]
                    sender = str(it.get("from") or "").strip() or "someone"
                    subj = str(it.get("subject") or "").strip()
                    text = "New email from " + sender + (": " + (subj[:45].rstrip() + "…" if len(subj) > 48 else subj) if subj else "")
                    key = "mail:" + mid
                    if _announce_emit(new_items, emitted, key, "mail", text, now_ms_v + 30 * 60000):
                        mail_ann[mid] = now_ms_v
                        changed = True

        if changed:
            _google_state_save()

    if new_items:
        with GOOGLE_RING_LOCK:
            GOOGLE_RING.extend(new_items)
            while len(GOOGLE_RING) > 20:
                GOOGLE_RING.pop(0)


def google_status():
    g = _google_config()
    cid = str(g.get("clientId") or "").strip()
    sec = str(g.get("clientSecret") or "").strip()
    rt = str(g.get("refreshToken") or "").strip()
    notify = g.get("notify") if isinstance(g.get("notify"), dict) else {}
    clean_notify = {
        "events": bool(notify.get("events", True)),
        "mail": bool(notify.get("mail", True)),
        "leadMin": _int_or(notify.get("leadMin"), 15, 0, 120),
        "quietStart": _int_or(notify.get("quietStart"), 23, 0, 23),
        "quietEnd": _int_or(notify.get("quietEnd"), 7, 0, 23),
    }
    err = GOOGLE_ERROR
    if GOOGLE_NEEDS_RECONNECT and not err:
        err = "needs_reconnect"
    return {
        "configured": bool(cid and sec),
        "connected": bool(rt),
        "account": str(g.get("account") or ""),
        "hasSecret": bool(sec),
        "clientIdTail": cid[-14:] if cid else "",
        "error": err,
        "needsReconnect": bool(GOOGLE_NEEDS_RECONNECT),
        "notify": clean_notify,
        "pollCalendarSec": _int_or(g.get("pollCalendarSec"), 300, 60, 3600),
        "pollMailSec": _int_or(g.get("pollMailSec"), 120, 30, 1800),
    }


def _google_html_page(title, message, ok):
    accent = "#7ed957" if ok else "#ff9b7e"
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html_lib.escape(title)}</title>
<style>
  :root {{ color-scheme: dark; }}
  html, body {{ margin: 0; min-height: 100%; background: #0f0c0a; color: #f2e9df;
    font-family: ui-rounded, "Segoe UI", system-ui, sans-serif; }}
  main {{ min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 24px; }}
  .box {{ width: min(440px, 100%); background: #1b1613; border: 1px solid rgba(255, 226, 200, .16);
    border-radius: 16px; padding: 26px 26px 24px; box-shadow: 0 18px 50px rgba(0, 0, 0, .5); }}
  h1 {{ margin: 0 0 10px; font-size: 19px; letter-spacing: .02em; color: {accent}; }}
  p {{ margin: 0; font-size: 15px; line-height: 1.5; color: #d9cbbd; overflow-wrap: anywhere; }}
</style></head>
<body><main><div class="box"><h1>{html_lib.escape(title)}</h1><p>{html_lib.escape(message)}</p></div></main></body></html>"""
    return body


def handle_google_config(data):
    if not isinstance(data, dict):
        return {"ok": False, "error": "bad_request"}, 400
    g = _google_config()
    client_id = str(g.get("clientId") or "")
    client_secret = str(g.get("clientSecret") or "")
    clear_all = False
    ignore_secret = False
    if "clientId" in data:
        v = data.get("clientId")
        if not isinstance(v, str):
            return {"ok": False, "error": "bad_clientId"}, 400
        v = v.strip()
        if len(v) > 512:
            return {"ok": False, "error": "bad_clientId"}, 400
        if v == "":
            client_id = ""
            client_secret = ""
            clear_all = True
            ignore_secret = True
        else:
            client_id = v
    if "clientSecret" in data and not ignore_secret:
        v = data.get("clientSecret")
        if not isinstance(v, str):
            return {"ok": False, "error": "bad_clientSecret"}, 400
        v = v.strip()
        if len(v) > 512:
            return {"ok": False, "error": "bad_clientSecret"}, 400
        if v:
            client_secret = v
    notify_updates = {}
    if "notify" in data:
        n = data.get("notify")
        if not isinstance(n, dict):
            return {"ok": False, "error": "bad_notify"}, 400
        for k in ("events", "mail"):
            if k in n:
                if not isinstance(n[k], bool):
                    return {"ok": False, "error": "bad_notify"}, 400
                notify_updates[k] = n[k]
        if "leadMin" in n:
            v = n["leadMin"]
            if isinstance(v, bool) or not isinstance(v, int) or not (0 <= v <= 120):
                return {"ok": False, "error": "bad_notify"}, 400
            notify_updates["leadMin"] = v
        for k in ("quietStart", "quietEnd"):
            if k in n:
                v = n[k]
                if isinstance(v, bool) or not isinstance(v, int) or not (0 <= v <= 23):
                    return {"ok": False, "error": "bad_notify"}, 400
                notify_updates[k] = v
    poll_updates = {}
    for k, lo, hi in (("pollCalendarSec", 60, 3600), ("pollMailSec", 30, 1800)):
        if k in data:
            v = data[k]
            if isinstance(v, bool) or not isinstance(v, int) or not (lo <= v <= hi):
                return {"ok": False, "error": "bad_" + k}, 400
            poll_updates[k] = v

    def apply(gg):
        if "clientId" in data or "clientSecret" in data:
            gg["clientId"] = client_id
            gg["clientSecret"] = client_secret
        if clear_all:
            gg["refreshToken"] = ""
            gg["accessToken"] = ""
            gg["tokenExpires"] = 0
            gg["account"] = ""
        if notify_updates:
            gg["notify"].update(notify_updates)
        for k, v in poll_updates.items():
            gg[k] = v

    try:
        _google_write_cfg(apply)
    except Exception:
        return {"ok": False, "error": "write_failed"}, 500
    _google_clear_cache(GOOGLE_CAL_CACHE)
    _google_clear_cache(GOOGLE_MAIL_CACHE)
    if clear_all:
        _google_clear_error()
        with GOOGLE_STATE_LOCK:
            _google_state_reset_locked()
    global _LAST_EVAL
    _LAST_EVAL = 0.0
    return google_status(), 200


def handle_google_connect():
    g = _google_config()
    cid = str(g.get("clientId") or "").strip()
    sec = str(g.get("clientSecret") or "").strip()
    if not cid or not sec:
        return {"error": "not_configured"}, 400
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")
    redirect = f"http://127.0.0.1:{PORT}/api/google/callback"
    nowt = time.time()
    with GOOGLE_LOCK:
        for k in [k for k, v in GOOGLE_PENDING.items() if not isinstance(v, dict) or v.get("expires", 0) < nowt]:
            GOOGLE_PENDING.pop(k, None)
        GOOGLE_PENDING[state] = {"verifier": verifier, "expires": nowt + 600, "redirect": redirect}
    params = [
        ("client_id", cid),
        ("redirect_uri", redirect),
        ("response_type", "code"),
        ("scope", GOOGLE_SCOPES),
        ("access_type", "offline"),
        ("prompt", "consent"),
        ("state", state),
        ("code_challenge", challenge),
        ("code_challenge_method", "S256"),
    ]
    auth_url = GOOGLE_AUTH_BASE + "/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        params, quote_via=urllib.parse.quote
    )
    opened = False
    try:
        if not os.environ.get("INKWELL_GOOGLE_NO_BROWSER"):
            opened = bool(webbrowser.open(auth_url))
    except Exception:
        opened = False
    return {"ok": True, "authUrl": auth_url, "opened": opened}, 200


def handle_google_callback(query):
    if not query:
        return _google_html_page(
            "Inkwell",
            "Couldn't link Google (no sign-in data). Start again from Inkwell Settings.",
            False,
        ), 400
    params = urllib.parse.parse_qs(query, keep_blank_values=True)

    def one(k):
        v = params.get(k)
        return v[0] if v else ""

    err = one("error")
    if err:
        return _google_html_page("Inkwell — Google sign-in failed", f"Google returned: {err}", False), 400
    state = one("state")
    code = one("code")
    nowt = time.time()
    pend = None
    with GOOGLE_LOCK:
        for k in [k for k, v in GOOGLE_PENDING.items() if not isinstance(v, dict) or v.get("expires", 0) < nowt]:
            GOOGLE_PENDING.pop(k, None)
        if state:
            pend = GOOGLE_PENDING.pop(state, None)
    if not pend or pend.get("expires", 0) < nowt:
        return _google_html_page(
            "Inkwell — Google link failed",
            "The sign-in link expired. Go back to Inkwell → Settings and press Reconnect Google.",
            False,
        ), 400
    if not code:
        return _google_html_page(
            "Inkwell — Google link failed",
            "Couldn't link Google (missing code). Start again from Inkwell Settings.",
            False,
        ), 400
    g = _google_config()
    fields = {
        "code": code,
        "client_id": str(g.get("clientId") or ""),
        "client_secret": str(g.get("clientSecret") or ""),
        "redirect_uri": pend.get("redirect") or f"http://127.0.0.1:{PORT}/api/google/callback",
        "grant_type": "authorization_code",
        "code_verifier": pend.get("verifier") or "",
    }
    try:
        status, data = _google_post_form(GOOGLE_OAUTH_BASE + "/token", fields)
    except GoogleError as e:
        return _google_html_page(
            "Inkwell — Google link failed",
            f"Couldn't link Google ({e}). Start again from Inkwell Settings.",
            False,
        ), 400
    if status != 200 or not isinstance(data, dict) or not data.get("access_token"):
        reason = ""
        if isinstance(data, dict):
            reason = str(data.get("error_description") or data.get("error") or "")
        if not reason:
            reason = f"HTTP {status}"
        return _google_html_page(
            "Inkwell — Google link failed",
            f"Couldn't link Google ({reason}). Start again from Inkwell Settings.",
            False,
        ), 400
    access = str(data.get("access_token") or "")
    new_refresh = str(data.get("refresh_token") or "")
    try:
        expires_in = float(data.get("expires_in") or 3600)
    except Exception:
        expires_in = 3600.0
    old_refresh = str(g.get("refreshToken") or "")
    refresh = new_refresh or old_refresh
    if not refresh:
        return _google_html_page(
            "Inkwell — Google link failed",
            "Couldn't link Google (no refresh token). Start again from Inkwell Settings.",
            False,
        ), 400
    account = ""
    try:
        req = urllib.request.Request(
            GOOGLE_API_BASE + "/oauth2/v2/userinfo",
            headers={"Authorization": "Bearer " + access, "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=12) as r:
            info = json.loads(r.read().decode("utf-8", "replace"))
        if isinstance(info, dict):
            account = str(info.get("email") or "")
    except Exception:
        account = ""

    def apply(gg):
        gg["accessToken"] = access
        gg["refreshToken"] = refresh
        gg["tokenExpires"] = int(time.time() + expires_in - 60)
        if account:
            gg["account"] = account

    try:
        _google_write_cfg(apply)
    except Exception:
        return _google_html_page(
            "Inkwell — Google link failed",
            "Couldn't save Google credentials. Check that config.json is writable and try again.",
            False,
        ), 500
    _google_clear_error()
    _google_clear_cache(GOOGLE_CAL_CACHE)
    _google_clear_cache(GOOGLE_MAIL_CACHE)
    _google_ring_clear()
    global GOOGLE_STATE
    with GOOGLE_STATE_LOCK:
        GOOGLE_STATE = {"emitted": {}, "unreadBaseline": None, "mailAnnounced": {}}
    # immediate calendar + mail refresh; baseline current unread ids (no announcements for them)
    try:
        _google_calendar_data(force=True)
        payload = _google_mail_payload(force=True)
        if isinstance(payload, dict) and payload.get("connected"):
            ids = [
                it.get("id") for it in (payload.get("unreadItems") or [])
                if isinstance(it, dict) and isinstance(it.get("id"), str)
            ]
            with GOOGLE_STATE_LOCK:
                st = _google_state_load()
                st["unreadBaseline"] = ids
                _google_state_save()
    except Exception:
        pass
    return _google_html_page(
        "Inkwell is connected to Google",
        "You can close this tab and go back to your tablet.",
        True,
    ), 200


def handle_google_disconnect():
    def apply(gg):
        gg["refreshToken"] = ""
        gg["accessToken"] = ""
        gg["tokenExpires"] = 0
        gg["account"] = ""

    try:
        _google_write_cfg(apply)
    except Exception:
        return {"ok": False, "error": "write_failed"}, 500
    _google_clear_error()
    _google_clear_cache(GOOGLE_CAL_CACHE)
    _google_clear_cache(GOOGLE_MAIL_CACHE)
    _google_ring_clear()
    with GOOGLE_STATE_LOCK:
        _google_state_reset_locked()
    return google_status(), 200


def handle_announcements(since=None):
    _maybe_evaluate_announcements()
    now = now_ms()
    with GOOGLE_RING_LOCK:
        items = [dict(it) for it in GOOGLE_RING]
    if since is not None:
        items = [it for it in items if it.get("ts", 0) > since]
    return {"now": now, "items": items}


def handle_mail():
    _maybe_evaluate_announcements()
    return _google_mail_payload()


# ----------------------------------------------------------------------------
# /api/accessories — companion accessories (art lane owns public/assets/accessories/)
# ----------------------------------------------------------------------------
ACCESSORY_DIR = (PUBLIC / "assets" / "accessories").resolve()
ACCESSORY_DEFAULTS = []
ACCESSORY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")
ACCESSORY_IMAGE_RE = re.compile(r"^assets/[A-Za-z0-9][A-Za-z0-9._-]{0,63}(/[A-Za-z0-9][A-Za-z0-9._-]{0,63})*\.png$")
ACCESSORY_MIN_VARIANTS = 3  # at least 3 of the 5 pets (>= 2/3 of the roster)


def _accessory_rect(raw):
    """Strict 32x32-cell rect: [x, y, w, h] inside the cell, or None when invalid."""
    if isinstance(raw, (list, tuple)) and len(raw) == 4:
        try:
            vals = [int(v) for v in raw]
        except Exception:
            return None
        x, y, w, h = vals
        if 0 <= x <= 32 and 0 <= y <= 32 and 1 <= w <= 32 and 1 <= h <= 32 and x + w <= 32 and y + h <= 32:
            return [x, y, w, h]
    return None


def _accessory_variant_image(raw):
    """Validate a per-pet sprite path (relative to public/); returns it only if the file exists."""
    img = str(raw or "").strip().replace("\\", "/").lstrip("/")
    if not img or ".." in img.split("/") or "//" in img:
        return None
    if not ACCESSORY_IMAGE_RE.match(img):
        return None
    target = (PUBLIC / img).resolve()
    try:
        target.relative_to(PUBLIC)
    except ValueError:
        return None
    if not target.is_file():
        return None
    return img


def _accessory_variants(raw):
    """Per-pet variants map: {petId: {image, rect}} keeping only valid, existing sprites."""
    out = {}
    if not isinstance(raw, dict):
        return out
    for pet, v in raw.items():
        pid = str(pet or "").strip().lower()
        if not ACCESSORY_ID_RE.match(pid) or pid in out or not isinstance(v, dict):
            continue
        img = _accessory_variant_image(v.get("image"))
        rect = _accessory_rect(v.get("rect"))
        if not img or not rect:
            continue
        out[pid] = {"image": img, "rect": rect}
    return out


def handle_accessories():
    """List accessory sprites the art lane has shipped (at 0 = free). Missing dir/files -> available:false."""
    try:
        if not ACCESSORY_DIR.is_dir():
            return {"ok": True, "available": False, "unlocks": []}
        raw_cfg = {}
        cfg_path = (ACCESSORY_DIR / "accessories.json").resolve()
        try:
            cfg_path.relative_to(ACCESSORY_DIR)
            if cfg_path.is_file():
                parsed = json.loads(cfg_path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict):
                    raw_cfg = parsed
        except Exception as e:
            print(f"[accessories] ignoring bad accessories.json: {e}", flush=True)
            raw_cfg = {}
        src = raw_cfg.get("unlocks") if isinstance(raw_cfg.get("unlocks"), list) else ACCESSORY_DEFAULTS
        out = []
        seen = set()
        for it in src:
            if not isinstance(it, dict):
                continue
            aid = str(it.get("id") or "").strip().lower()
            if not ACCESSORY_ID_RE.match(aid) or aid in seen:
                continue
            try:
                at = int(it.get("at"))
            except Exception:
                continue
            if at < 0 or at > 100000:
                continue
            variants = _accessory_variants(it.get("variants"))
            if len(variants) < ACCESSORY_MIN_VARIANTS:
                continue
            name = str(it.get("name") or aid.capitalize())[:24]
            seen.add(aid)
            out.append({
                "id": aid,
                "name": name,
                "at": at,
                "variants": variants,
            })
        # Stable sort keeps catalog order (stacking order) for equal thresholds.
        out.sort(key=lambda u: u["at"])
        return {"ok": True, "available": bool(out), "unlocks": out}
    except Exception as e:
        print(f"[accessories] error: {e}", flush=True)
        return {"ok": True, "available": False, "unlocks": []}


# ----------------------------------------------------------------------------
# /api/timers — pet timers & reminders (timers.json)
# ----------------------------------------------------------------------------
TIMERS_LOCK = threading.Lock()
_TIMER_SEQ = 0
MAX_TIMERS = 20
TIMER_MIN_SEC = 5
TIMER_MAX_SEC = 86400
TIMER_MAX_AHEAD_MS = 7 * 86400000


def _load_timers_locked():
    try:
        if TIMERS_PATH.exists():
            raw = json.loads(TIMERS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("timers"), list):
                out = []
                for t in raw["timers"]:
                    if not isinstance(t, dict):
                        continue
                    due = t.get("dueAt")
                    if not isinstance(due, (int, float)) or isinstance(due, bool):
                        continue
                    raw_k = t.get("kind")
                    kind = "timer" if raw_k == "timer" else ("focus" if raw_k == "focus" else "remind")
                    out.append({
                        "id": str(t.get("id") or ""),
                        "kind": kind,
                        "label": str(t.get("label") or "")[:80],
                        "dueAt": int(due),
                        "createdAt": int(t.get("createdAt") or 0) if isinstance(t.get("createdAt"), (int, float)) else 0,
                    })
                return [t for t in out if t["id"]]
    except Exception as e:
        print(f"[timers] ignoring bad timers.json: {e}", flush=True)
    return []


def _save_timers_locked(timers):
    data = json.dumps({"timers": timers}, indent=2, ensure_ascii=False) + "\n"
    tmp = TIMERS_PATH.with_name(TIMERS_PATH.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        try:
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            pass
    os.replace(tmp, TIMERS_PATH)


def _timers_payload_locked(timers):
    timers.sort(key=lambda t: t["dueAt"])
    return sorted(timers, key=lambda t: t["dueAt"])


def handle_timers_get():
    now = now_ms()
    with TIMERS_LOCK:
        timers = _load_timers_locked()
        kept = [t for t in timers if t["dueAt"] >= now - 86400000]
        if len(kept) != len(timers):
            try:
                _save_timers_locked(kept)
            except Exception as e:
                print(f"[timers] prune save failed: {e}", flush=True)
        timers = sorted(kept, key=lambda t: t["dueAt"])
    return {"ok": True, "now": now, "timers": timers}


def handle_timers_post(data):
    global _TIMER_SEQ
    try:
        if not isinstance(data, dict):
            data = {}
        raw_kind = data.get("kind")
        if raw_kind in (None, "", "timer"):
            kind = "timer"
        elif raw_kind == "focus":
            kind = "focus"
        else:
            kind = "remind"
        default_label = "Timer" if kind == "timer" else ("Focus" if kind == "focus" else "Reminder")
        raw_label = data.get("label")
        label = raw_label.strip() if isinstance(raw_label, str) else ""
        label = label[:80] or default_label

        now = now_ms()
        has_in = "inSec" in data and data.get("inSec") is not None
        has_due = "dueAt" in data and data.get("dueAt") is not None
        if has_in == has_due:
            return {"ok": False, "error": "bad_due"}, 400
        if has_in:
            in_sec = data.get("inSec")
            if isinstance(in_sec, bool) or not isinstance(in_sec, (int, float)) or not math.isfinite(in_sec):
                return {"ok": False, "error": "bad_due"}, 400
            if in_sec < TIMER_MIN_SEC or in_sec > TIMER_MAX_SEC:
                return {"ok": False, "error": "bad_due"}, 400
            due_at = now + int(round(in_sec * 1000))
        else:
            due_at = data.get("dueAt")
            if isinstance(due_at, bool) or not isinstance(due_at, (int, float)) or not math.isfinite(due_at):
                return {"ok": False, "error": "bad_due"}, 400
            due_at = int(round(due_at))
            if due_at < now + 5000 or due_at > now + TIMER_MAX_AHEAD_MS:
                return {"ok": False, "error": "bad_due"}, 400

        with TIMERS_LOCK:
            timers = [t for t in _load_timers_locked() if t["dueAt"] >= now - 86400000]
            if len(timers) >= MAX_TIMERS:
                return {"ok": False, "error": "too_many"}, 400
            _TIMER_SEQ += 1
            timer = {
                "id": f"t{now}-{_TIMER_SEQ}",
                "kind": kind,
                "label": label,
                "dueAt": due_at,
                "createdAt": now,
            }
            timers.append(timer)
            timers = _timers_payload_locked(timers)
            _save_timers_locked(timers)
        return {"ok": True, "timer": timer, "timers": timers}, 200
    except Exception as e:
        print(f"[timers] post failed: {e}", flush=True)
        return {"ok": False, "error": "server_error"}, 500


def handle_timers_cancel(data):
    try:
        if not isinstance(data, dict):
            data = {}
        tid = data.get("id")
        clear_all = tid is None or tid == "*" or tid == ""
        with TIMERS_LOCK:
            timers = _load_timers_locked()
            if clear_all:
                kept = []
            else:
                sid = str(tid)
                kept = [t for t in timers if t["id"] != sid]
            kept = sorted(kept, key=lambda t: t["dueAt"])
            if len(kept) != len(timers):
                _save_timers_locked(kept)
        return {"ok": True, "timers": kept}, 200
    except Exception as e:
        print(f"[timers] cancel failed: {e}", flush=True)
        return {"ok": False, "error": "server_error"}, 500


# ----------------------------------------------------------------------------
# /api/calendar
# ----------------------------------------------------------------------------
# ---- US federal holidays (stdlib only) ----
_FIXED_HOLIDAYS = [
    ("New Year's Day", "New Year's", 1, 1),
    ("Juneteenth", "Juneteenth", 6, 19),
    ("Independence Day", "Independence", 7, 4),
    ("Veterans Day", "Veterans", 11, 11),
    ("Christmas Day", "Christmas", 12, 25),
]


def _nth_weekday(year, month, weekday, n):
    """year/month 1-based; weekday Mon=0..Sun=6; n 1-based. Returns a date."""
    first = date(year, month, 1)
    off = (weekday - first.weekday()) % 7
    return first + timedelta(days=off + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    """Last `weekday` of the month (used for Memorial Day, May only)."""
    last = date(year, month + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed_date(d):
    """Federal observed rule: Sat -> Fri before, Sun -> Mon after."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def us_holidays(year):
    """The 11 US federal holidays for `year`, sorted by observed date."""
    items = []
    for name, short, m, day in _FIXED_HOLIDAYS:
        items.append((name, short, date(year, m, day)))
    items.append(("Martin Luther King Jr. Day", "MLK Day", _nth_weekday(year, 1, 0, 3)))
    items.append(("Washington's Birthday", "Presidents", _nth_weekday(year, 2, 0, 3)))
    items.append(("Memorial Day", "Memorial", _last_weekday(year, 5, 0)))
    items.append(("Labor Day", "Labor Day", _nth_weekday(year, 9, 0, 1)))
    items.append(("Columbus Day", "Columbus", _nth_weekday(year, 10, 0, 2)))
    items.append(("Thanksgiving Day", "Thanksgiving", _nth_weekday(year, 11, 3, 4)))
    out = []
    for name, short, d in items:
        o = _observed_date(d)
        out.append({
            "name": name,
            "short": short,
            "date": d.isoformat(),
            "observed": o.isoformat(),
            "shift": (o - d).days,
        })
    out.sort(key=lambda h: (h["observed"], h["name"]))
    return out


def holiday_payload(requested_year=None):
    """Deduped holiday list for the year window (see SPEC §1.3)."""
    now = datetime.now().year
    y = requested_year if isinstance(requested_year, int) and 1990 <= requested_year <= 2100 else now
    seen = set()
    out = []
    for yr in sorted({now, now + 1, y - 1, y, y + 1}):
        for h in us_holidays(yr):
            key = (h["observed"], h["name"])
            if key in seen:
                continue
            seen.add(key)
            out.append(h)
    out.sort(key=lambda h: (h["observed"], h["name"]))
    return out


def handle_calendar(requested_year=None):
    local = []
    try:
        p = ROOT / "events.json"
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for ev in raw:
                    if not isinstance(ev, dict):
                        continue
                    date = ev.get("date")
                    title = ev.get("title")
                    if not isinstance(date, str) or not isinstance(title, str):
                        continue
                    t = ev.get("time")
                    local.append({
                        "date": date,
                        "title": title,
                        "time": t if isinstance(t, str) and t else None,
                    })
    except Exception:
        local = []
    _maybe_evaluate_announcements()
    g = _google_config()
    connected = bool(str(g.get("refreshToken") or "").strip())
    google_events = []
    err = ""
    if connected:
        google_events, err = _google_calendar_data()
    return {
        "local": local,
        "google": google_events,
        "googleStatus": {
            "connected": connected,
            "account": str(g.get("account") or ""),
            "error": err,
        },
        "holidays": holiday_payload(requested_year),
    }


def google_poller():
    while True:
        try:
            g = _google_config()
            connected = bool(str(g.get("refreshToken") or "").strip())
            if connected and not GOOGLE_NEEDS_RECONNECT:
                ttl_cal = _int_or(g.get("pollCalendarSec"), 300, 60, 3600)
                age = GOOGLE_CAL_CACHE.age()
                if age is None or age >= ttl_cal:
                    _google_calendar_data()
                ttl_mail = _int_or(g.get("pollMailSec"), 120, 30, 1800)
                age = GOOGLE_MAIL_CACHE.age()
                if age is None or age >= ttl_mail:
                    _google_mail_payload()
            _evaluate_announcements()
        except Exception:
            pass
        time.sleep(30)


# ----------------------------------------------------------------------------
# Hermes chat + deep views
# ----------------------------------------------------------------------------
CHAT_LOCK = threading.Lock()
BAD_LOCK = threading.Lock()
BAD_ATTEMPTS = {}
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")
MAX_BODY = 16 * 1024


def chat_conf():
    c = CONFIG.get("chat")
    return c if isinstance(c, dict) else {}


def chat_pin_value():
    p = chat_conf().get("pin")
    return str(p) if isinstance(p, (str, int)) else ""


def pin_matches(candidate):
    configured = chat_pin_value()
    if not configured:
        return False
    if candidate is None:
        candidate = ""
    return hmac.compare_digest(str(candidate).encode("utf-8"), configured.encode("utf-8"))


def chat_status():
    c = chat_conf()
    enabled = bool(c.get("enabled", True))
    out = {
        "enabled": enabled,
        "needsPin": bool(chat_pin_value()),
        "busy": CHAT_LOCK.locked(),
        "session": str(c.get("session") or "inkwell-tablet"),
        "dashboardUrl": str(CONFIG.get("dashboardUrl") or ""),
    }
    if not find_hermes_exe():
        out["enabled"] = False
        out["reason"] = "hermes-not-found"
    return out


def _prune_attempts(ip, now):
    arr = BAD_ATTEMPTS.get(ip) or []
    arr = [t for t in arr if now - t < 60.0]
    if arr:
        BAD_ATTEMPTS[ip] = arr
    else:
        BAD_ATTEMPTS.pop(ip, None)
    return arr


def ip_locked(ip):
    with BAD_LOCK:
        return len(_prune_attempts(ip, time.time())) >= 5


def record_bad(ip):
    with BAD_LOCK:
        now = time.time()
        arr = _prune_attempts(ip, now)
        arr.append(now)
        BAD_ATTEMPTS[ip] = arr


def clear_attempts(ip):
    with BAD_LOCK:
        BAD_ATTEMPTS.pop(ip, None)


def find_hermes_exe():
    exe = shutil.which("hermes")
    if exe:
        return exe
    local = os.environ.get("LOCALAPPDATA") or os.path.expandvars(r"%LOCALAPPDATA%")
    if local:
        for cand in (
            Path(local) / "hermes" / "bin" / "hermes.exe",
            Path(local) / "hermes" / "hermes-agent" / ".hermes" / "bin" / "hermes.exe",
        ):
            if cand.is_file():
                return str(cand)
    return None


def scrubbed_env():
    env = dict(os.environ)
    # Drop every Hermes session/delegation hook inherited from a parent agent,
    # while keeping HERMES_HOME so the CLI still finds the default profile.
    for k in list(env):
        if k.startswith("HERMES_") and k != "HERMES_HOME":
            env.pop(k, None)
    # Never let an inherited profile/config override the explicit -p profile.
    env.pop("HERMES_PROFILE", None)
    env.pop("HERMES_CONFIG", None)
    return env


def kill_process_tree(proc):
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


def run_hermes_proc(exe, argv, timeout):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    proc = subprocess.Popen(
        [exe] + argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=os.path.expanduser("~"),
        env=scrubbed_env(),
        creationflags=flags,
    )
    try:
        out_b, err_b = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_process_tree(proc)
        try:
            out_b, err_b = proc.communicate(timeout=5)
        except Exception:
            out_b, err_b = b"", b""
        return None, "", "", True
    return proc.returncode, out_b.decode("utf-8", "replace"), err_b.decode("utf-8", "replace"), False


def latest_oneshot_session_id():
    local = os.environ.get("LOCALAPPDATA") or os.path.expandvars(r"%LOCALAPPDATA%")
    db = Path(local) / "hermes" / "state.db"
    if not db.exists():
        return None
    con = None
    try:
        con = sqlite3.connect("file:" + db.as_posix() + "?mode=ro", uri=True, timeout=2.0)
        row = con.execute(
            "select id from sessions where source='oneshot' and profile_name='default' "
            "order by last_activity_at desc limit 1"
        ).fetchone()
        return row[0] if row else None
    except Exception:
        return None
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


def strip_ansi(text):
    return ANSI_RE.sub("", text or "")


def run_chat_turn(message, timeout):
    exe = find_hermes_exe()
    if not exe:
        return {"ok": False, "error": "hermes_missing"}, 502
    session = str(chat_conf().get("session") or "inkwell-tablet")
    profile = str(chat_conf().get("profile") or "default")
    rc, out, err, timed_out = run_hermes_proc(
        exe, ["-p", profile, "-z", message, "-c", session], timeout
    )
    if timed_out:
        return {"ok": False, "error": "timeout"}, 504
    if "No session found matching" in ((out or "") + "\n" + (err or "")):
        # Bootstrap the named session: fresh oneshot turn, then rename its id.
        rc, out, err, timed_out = run_hermes_proc(exe, ["-p", profile, "-z", message], timeout)
        if timed_out:
            return {"ok": False, "error": "timeout"}, 504
        sid = latest_oneshot_session_id()
        if sid:
            run_hermes_proc(
                exe, ["-p", profile, "sessions", "rename", sid, session], min(timeout, 30)
            )
    reply = strip_ansi(out or "").strip()
    if rc not in (0, None) and not reply:
        return {"ok": False, "error": "failed"}, 502
    return {"ok": True, "reply": reply}, 200


def handle_chat(data, ip):
    if not isinstance(data, dict):
        data = {}
    if not bool(chat_conf().get("enabled", True)):
        return {"ok": False, "error": "disabled"}, 403
    if ip_locked(ip):
        return {"ok": False, "error": "locked"}, 429
    if not pin_matches(data.get("pin")):
        record_bad(ip)
        return {"ok": False, "error": "pin"}, 401
    clear_attempts(ip)

    msg = data.get("message")
    if not isinstance(msg, str):
        msg = ""
    msg = msg.strip()
    if not msg:
        return {"ok": False, "error": "empty"}, 400
    try:
        max_chars = int(chat_conf().get("maxMessageChars") or 2000)
    except Exception:
        max_chars = 2000
    if len(msg) > max_chars:
        return {"ok": False, "error": "too_long"}, 400
    if data.get("style") == "pet":
        msg = msg + "\n\n[Answer in at most two short sentences, plain text, no markdown, no lists.]"

    if not CHAT_LOCK.acquire(blocking=False):
        return {"ok": False, "error": "busy"}, 409
    started = time.time()
    status = 502
    try:
        try:
            timeout = float(chat_conf().get("timeoutSec") or 240)
        except Exception:
            timeout = 240.0
        payload, status = run_chat_turn(msg, timeout)
        if status == 200 and payload.get("ok"):
            payload["ms"] = int((time.time() - started) * 1000)
        return payload, status
    except Exception:
        status = 502
        return {"ok": False, "error": "failed"}, 502
    finally:
        CHAT_LOCK.release()
        print(f"[chat] {status} {int((time.time() - started) * 1000)}ms", flush=True)


def handle_pin(data):
    if not isinstance(data, dict):
        data = {}
    if pin_matches(data.get("pin")):
        return {"ok": True}, 200
    return {"ok": False, "error": "pin"}, 401


def handle_pin_change(data, ip):
    global CONFIG
    if not isinstance(data, dict):
        data = {}
    current = str(data.get("current") or "").strip()
    new = str(data.get("new") or "").strip()
    if ip_locked(ip):
        return {"ok": False, "error": "locked"}, 429
    if not (new.isdigit() and len(new) == 6):
        return {"ok": False, "error": "bad_pin"}, 400
    configured = chat_pin_value()
    if configured and not hmac.compare_digest(current.encode("utf-8"), configured.encode("utf-8")):
        record_bad(ip)
        return {"ok": False, "error": "pin"}, 401
    if (configured and new == configured) or (current and new == current):
        return {"ok": False, "error": "same_pin"}, 400
    raw = read_raw_config()
    if raw is None:
        raw = copy.deepcopy(CONFIG)
    chat = raw.get("chat")
    chat = dict(chat) if isinstance(chat, dict) else {}
    chat["pin"] = new
    raw["chat"] = chat
    try:
        write_config_atomic(raw)
    except Exception:
        return {"ok": False, "error": "write_failed"}, 500
    CONFIG = load_config()
    clear_attempts(ip)
    return {"ok": True}, 200


def handle_hermes_sessions():
    local = os.environ.get("LOCALAPPDATA") or os.path.expandvars(r"%LOCALAPPDATA%")
    db = Path(local) / "hermes" / "state.db"
    if not db.exists():
        return {"ok": True, "sessions": []}
    con = None
    try:
        con = sqlite3.connect("file:" + db.as_posix() + "?mode=ro", uri=True, timeout=2.0)
        cur = con.execute(
            "select id, title, display_name, source, message_count, last_activity_at, model, archived, hidden "
            "from sessions where profile_name='default' and coalesce(archived,0)=0 and coalesce(hidden,0)=0 "
            "order by last_activity_at desc limit 14"
        )
        sessions = []
        for sid, title, display_name, source, msg_count, last_act, model, _archived, _hidden in cur.fetchall():
            t = title if isinstance(title, str) and title.strip() else ""
            if not t and isinstance(display_name, str) and display_name.strip():
                t = display_name.strip()
            if not t:
                try:
                    row = con.execute(
                        "select content from messages where session_id=? and role='user' order by id limit 1",
                        (sid,),
                    ).fetchone()
                    if row and row[0] is not None:
                        preview = str(row[0]).replace("\r", " ").replace("\n", " ").strip()
                        t = preview[:80] if preview else ""
                except Exception:
                    t = ""
            if not t:
                t = "(untitled)"
            ts = last_act
            if isinstance(ts, (int, float)):
                ts = int(round(ts * 1000)) if 0 < ts < 1e12 else int(ts)
            sessions.append({
                "id": sid,
                "title": t,
                "source": source or "",
                "message_count": int(msg_count) if isinstance(msg_count, (int, float)) else 0,
                "last_activity_at": ts,
                "model": model,
            })
        return {"ok": True, "sessions": sessions}
    except Exception as e:
        return {"ok": False, "sessions": [], "error": str(e)}
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass


def handle_hermes_cron():
    local = os.environ.get("LOCALAPPDATA") or os.path.expandvars(r"%LOCALAPPDATA%")
    p = Path(local) / "hermes" / "cron" / "jobs.json"
    try:
        if not p.exists():
            return {"ok": True, "jobs": []}
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            items = raw.get("jobs")
        elif isinstance(raw, list):
            items = raw
        else:
            items = None
        if not isinstance(items, list):
            return {"ok": False, "jobs": [], "error": "bad jobs.json"}
        jobs = []
        for j in items:
            if not isinstance(j, dict):
                continue
            sched = j.get("schedule_display")
            if not isinstance(sched, str) or not sched:
                s = j.get("schedule")
                sched = s if isinstance(s, str) else ("" if s is None else str(s))
            jobs.append({
                "name": j.get("name") if isinstance(j.get("name"), str) else "",
                "schedule": sched,
                "enabled": bool(j.get("enabled")),
                "last_status": j.get("last_status"),
            })
        return {"ok": True, "jobs": jobs}
    except Exception as e:
        return {"ok": False, "jobs": [], "error": str(e)}


# ----------------------------------------------------------------------------
# HTTP handler
# ----------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "Inkwell/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stdout.write("[http] " + (fmt % args) + "\n")
        sys.stdout.flush()

    # -- response helpers --
    def send_bytes(self, status, body, ctype, cache=None, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if cache:
            self.send_header("Cache-Control", cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def send_json(self, obj, status=200):
        body = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, body, "application/json; charset=utf-8", "no-store")

    def send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def send_not_modified(self, etag, cache, extra=None):
        self.send_response(304)
        self.send_header("ETag", etag)
        if cache:
            self.send_header("Cache-Control", cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()

    # -- routing --
    def do_GET(self):
        try:
            self.route_get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.send_json({"ok": False, "error": str(e)}, 200)
            except Exception:
                pass

    do_HEAD = do_GET

    def do_POST(self):
        try:
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            self.route_post(path, parsed.query)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self.send_json({"ok": False, "error": str(e)}, 200)
            except Exception:
                pass

    def route_get(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = parsed.query

        if path.startswith("/api/"):
            return self.route_api_get(path, query)

        # static
        if path == "/":
            path = "/index.html"
        rel = path.lstrip("/")
        target = (PUBLIC / rel).resolve()
        try:
            target.relative_to(PUBLIC)
        except ValueError:
            return self.send_bytes(404, b"not found", "text/plain; charset=utf-8", "no-store")
        if not target.is_file():
            return self.send_bytes(404, b"not found", "text/plain; charset=utf-8", "no-store")
        ext = target.suffix.lower()
        ctype = MIME.get(ext, "application/octet-stream")
        if ext in NO_STORE_EXT:
            # App shell: the browser must revalidate before reuse (cheap 304 via ETag).
            cache = "no-cache"
        elif rel.startswith("assets/") or rel.startswith("icons/") or rel == "manifest.webmanifest":
            cache = "no-cache"
        else:
            cache = "no-store"
        try:
            raw = target.read_bytes()
        except Exception:
            return self.send_bytes(404, b"not found", "text/plain; charset=utf-8", "no-store")
        body = raw
        gz = False
        if ext in GZIP_EXT and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
            try:
                packed = gzip.compress(raw, compresslevel=6)
            except Exception:
                packed = None
            if packed is not None and len(packed) < len(raw):
                body = packed
                gz = True
        etag = '"%s%s"' % (hashlib.sha1(raw).hexdigest()[:16], "-gz" if gz else "")
        extra = {"Vary": "Accept-Encoding", "ETag": etag}
        if rel == "sw.js":
            extra["Service-Worker-Allowed"] = "/"
        if (self.headers.get("If-None-Match") or "").strip() == etag:
            return self.send_not_modified(etag, cache, extra)
        if gz:
            extra["Content-Encoding"] = "gzip"
        return self.send_bytes(200, body, ctype, cache, extra)

    def route_api_get(self, path, query):
        if path == "/api/health":
            return self.send_json({"ok": True, "host": friendly_host(), "version": VERSION, "mode": "local"})

        if path == "/api/state":
            return self.send_json(handle_state())

        if path == "/api/work":
            return self.send_json(handle_work())

        if path == "/api/boards":
            return self.send_json(handle_boards())

        if path == "/api/tasks":
            board = None
            try:
                q = urllib.parse.parse_qs(query or "")
                vals = q.get("board")
                if vals:
                    board = vals[0]
            except Exception:
                board = None
            return self.send_json(handle_tasks(board))

        if path == "/api/weather":
            return self.send_json(handle_weather())

        if path == "/api/calendar":
            year = None
            try:
                q = urllib.parse.parse_qs(query or "")
                if q.get("year"):
                    year = int(q["year"][0])
            except Exception:
                year = None
            return self.send_json(handle_calendar(year))

        if path == "/api/mail":
            return self.send_json(handle_mail())

        if path == "/api/timers":
            return self.send_json(handle_timers_get())

        if path == "/api/accessories":
            return self.send_json(handle_accessories())

        if path == "/api/announcements":
            since = None
            try:
                q = urllib.parse.parse_qs(query or "")
                if q.get("since"):
                    since = int(float(q["since"][0]))
            except Exception:
                since = None
            return self.send_json(handle_announcements(since))

        if path == "/api/google/status":
            return self.send_json(google_status())

        if path == "/api/google/callback":
            body, status = handle_google_callback(query)
            return self.send_bytes(status, body.encode("utf-8"), "text/html; charset=utf-8", "no-store")

        if path == "/api/chat/status":
            return self.send_json(chat_status())

        if path == "/api/hermes/sessions":
            return self.send_json(handle_hermes_sessions())

        if path == "/api/hermes/cron":
            return self.send_json(handle_hermes_cron())

        if path == "/api/config":
            out = dict(CONFIG)
            out["port"] = PORT
            chat = dict(out.get("chat") or {})
            chat.pop("pin", None)
            out["chat"] = chat
            out.pop("google", None)
            return self.send_json(out)

        if path == "/api/spectrum":
            return self.send_json({"shown": False, "active": False, "fps": 0, "b": None, "ok": True})

        if path == "/api/art":
            return self.handle_art(query)

        return self.send_json({"ok": False, "error": "unknown endpoint"}, 404)

    def handle_art(self, query):
        art_id = ""
        try:
            q = urllib.parse.parse_qs(query or "")
            art_id = (q.get("v") or [""])[0]
        except Exception:
            art_id = ""
        if not art_id or not re.match(r"^[0-9a-fA-F]{6,64}$", art_id):
            return self.send_empty(204)
        try:
            target = None
            for ext in ("png", "jpg", "jpeg", "webp", "gif"):
                cand = ART_DIR / (art_id + "." + ext)
                if cand.is_file():
                    target = cand
                    break
            if target is None:
                return self.send_empty(204)
            resolved = target.resolve()
            try:
                resolved.relative_to(ART_DIR.resolve())
            except Exception:
                return self.send_empty(204)
            body = resolved.read_bytes()
            if not body:
                return self.send_empty(204)
            ctype = MIME.get(resolved.suffix.lower(), "image/jpeg")
            return self.send_bytes(200, body, ctype, "no-store")
        except Exception:
            return self.send_empty(204)

    def route_post(self, path, query):
        try:
            ln = int(self.headers.get("Content-Length") or 0)
        except Exception:
            ln = 0

        # weather location update (small JSON body)
        if path == "/api/weather/location":
            if ln > 1024:
                if ln <= 1_000_000:
                    try:
                        self.rfile.read(ln)
                    except Exception:
                        pass
                self.close_connection = True
                return self.send_json({"ok": False, "error": "too_large"}, 400)
            raw = b""
            if ln > 0:
                try:
                    raw = self.rfile.read(ln)
                except Exception:
                    raw = b""
            if len(raw) > 1024:
                return self.send_json({"ok": False, "error": "too_large"}, 400)
            data = {}
            if raw:
                try:
                    parsed = json.loads(raw.decode("utf-8", "replace"))
                    if isinstance(parsed, dict):
                        data = parsed
                except Exception:
                    data = {}
            name = data.get("name")
            if not isinstance(name, str) or not name.strip() or len(name) > 120:
                return self.send_json({"ok": False, "error": "bad_name"}, 400)
            payload, status = handle_weather_location(name)
            return self.send_json(payload, status)

        if path in ("/api/chat", "/api/chat/pin", "/api/chat/pin/change", "/api/google/config", "/api/google/connect", "/api/google/disconnect", "/api/announcements/ack", "/api/timers", "/api/timers/cancel"):
            if ln > MAX_BODY:
                if ln <= 1_000_000:
                    try:
                        self.rfile.read(ln)
                    except Exception:
                        pass
                self.close_connection = True
                return self.send_json({"ok": False, "error": "too_large"}, 413)
            raw = b""
            if ln > 0:
                try:
                    raw = self.rfile.read(ln)
                except Exception:
                    raw = b""
            data = {}
            if raw:
                try:
                    parsed = json.loads(raw.decode("utf-8", "replace"))
                    if isinstance(parsed, dict):
                        data = parsed
                except Exception:
                    data = {}
            if path.startswith("/api/google/"):
                if path == "/api/google/config":
                    payload, status = handle_google_config(data)
                elif path == "/api/google/connect":
                    payload, status = handle_google_connect()
                else:
                    payload, status = handle_google_disconnect()
                return self.send_json(payload, status)
            if path == "/api/announcements/ack":
                return self.send_json({"ok": True}, 200)
            if path == "/api/timers":
                payload, status = handle_timers_post(data)
                return self.send_json(payload, status)
            if path == "/api/timers/cancel":
                payload, status = handle_timers_cancel(data)
                return self.send_json(payload, status)
            if path == "/api/chat/pin":
                payload, status = handle_pin(data)
                return self.send_json(payload, status)
            ip = self.client_address[0] if self.client_address else "?"
            if path == "/api/chat/pin/change":
                payload, status = handle_pin_change(data, ip)
                return self.send_json(payload, status)
            payload, status = handle_chat(data, ip)
            return self.send_json(payload, status)

        if ln > MAX_BODY:
            if ln <= 1_000_000:
                try:
                    self.rfile.read(ln)
                except Exception:
                    pass
            self.close_connection = True
            return self.send_json({"ok": False, "error": "too_large"}, 413)

        # drain any request body so keep-alive stays sane
        try:
            if ln > 0:
                self.rfile.read(min(ln, 1_000_000))
        except Exception:
            pass

        if path.startswith("/api/media/"):
            action = path[len("/api/media/"):]
            if action not in MEDIA_ACTIONS:
                return self.send_json({"ok": False, "error": "unknown media action"}, 404)
            cmd = {"cmd": action}
            if action == "seek":
                ms = 0
                try:
                    q = urllib.parse.parse_qs(query or "")
                    ms = int(float((q.get("ms") or ["0"])[0]))
                except Exception:
                    ms = 0
                cmd["ms"] = max(0, ms)
            res = MEDIA_HELPER.send(cmd)
            if res is None:
                return self.send_json({"ok": False, "error": "no_media_source"}, 200)
            return self.send_json({"ok": True}, 200)

        if path == "/api/volume":
            st = MEDIA_HELPER.control_state()
            if not st or not st.get("canControl"):
                return self.send_json({"ok": False, "error": "no_media_source"}, 200)
            q = {}
            try:
                q = urllib.parse.parse_qs(query or "")
            except Exception:
                q = {}
            cmd = {"cmd": "volume"}
            op = (q.get("op") or [""])[0]
            if op == "mute":
                cmd["mute"] = not bool(st.get("muted"))
            else:
                lv = q.get("level")
                if not lv:
                    return self.send_json({"ok": False, "error": "bad_level"}, 200)
                try:
                    level = int(float(lv[0]))
                except Exception:
                    return self.send_json({"ok": False, "error": "bad_level"}, 200)
                cmd["level"] = max(0, min(100, level))
            expect = None
            if "level" in cmd:
                want_level = cmd["level"]
                expect = lambda st_: st_.get("volume") == want_level
            elif "mute" in cmd:
                want_mute = bool(cmd["mute"])
                expect = lambda st_: bool(st_.get("muted")) == want_mute
            newst = MEDIA_HELPER.send(cmd, wait=True, timeout=1.5, expect=expect)
            if newst is None:
                return self.send_json({"ok": False, "error": "no_media_source"}, 200)
            return self.send_json({"ok": True, "volume": newst.get("volume"), "muted": newst.get("muted")}, 200)

        return self.send_json({"ok": False, "error": "unknown endpoint"}, 404)


# ----------------------------------------------------------------------------
# startup
# ----------------------------------------------------------------------------
def port_available(port):
    """True when we can exclusively bind 0.0.0.0:port."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        try:
            s.close()
        except Exception:
            pass


def find_app_browser():
    """Return (kind, exe_path) of an installed Edge/Chrome, or (None, None)."""
    if os.name != "nt":
        return None, None
    pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    pf86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        ("msedge", [
            os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe"),
            os.path.join(pf, r"Microsoft\Edge\Application\msedge.exe"),
            os.path.join(local, r"Microsoft\Edge\Application\msedge.exe"),
        ]),
        ("chrome", [
            os.path.join(pf, r"Google\Chrome\Application\chrome.exe"),
            os.path.join(pf86, r"Google\Chrome\Application\chrome.exe"),
            os.path.join(local, r"Google\Chrome\Application\chrome.exe"),
        ]),
    ]
    for kind, paths in candidates:
        for p in paths:
            if p and os.path.isfile(p):
                return kind, p
    return None, None


def is_inkwell_running(port, timeout=1.5):
    """True when GET /api/health on localhost:port answers with Inkwell's shape."""
    url = f"http://127.0.0.1:{port}/api/health"
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with opener.open(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        return isinstance(data, dict) and data.get("ok") is True and bool(data.get("version"))
    except Exception:
        return False


def open_dashboard(port, prefer_app=False):
    url = f"http://localhost:{port}"
    if prefer_app:
        kind, exe = find_app_browser()
        if exe:
            try:
                subprocess.Popen(
                    [exe, f"--app={url}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                print(f"[inkwell] opened {kind} app window → {url}", flush=True)
                return
            except Exception:
                pass
    try:
        if webbrowser.open(url):
            print(f"[inkwell] opened browser → {url}", flush=True)
        else:
            print(f"[inkwell] attempted to open browser → {url}", flush=True)
    except Exception:
        print(f"[inkwell] could not open browser → {url}", flush=True)


def write_pidfile(path):
    try:
        p = Path(path)
        if p.parent and not p.parent.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(os.getpid()) + "\n", encoding="utf-8")
        return p
    except Exception as e:
        print(f"[inkwell] could not write pidfile {path}: {e}", flush=True)
        return None


def remove_pidfile(p):
    if not p:
        return
    try:
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace").strip()
            if not txt or txt == str(os.getpid()):
                p.unlink()
    except Exception:
        pass


def main():
    global PORT, CONFIG
    ap = argparse.ArgumentParser(description="Inkwell tablet dashboard server")
    ap.add_argument("--port", type=int, default=None, help="port to listen on (overrides config.json)")
    ap.add_argument("--host", default="0.0.0.0", help="interface to bind (default 0.0.0.0)")
    ap.add_argument("--open", action="store_true", help="open the dashboard in the browser once listening")
    ap.add_argument("--app", action="store_true", help="prefer an app window (Edge/Chrome --app=) when opening")
    ap.add_argument("--pidfile", default=None, help="write own PID to this file on start, remove on exit")
    args = ap.parse_args()
    CONFIG = load_config()
    if args.port:
        PORT = int(args.port)
    else:
        try:
            PORT = int(CONFIG.get("port", 8787))
        except Exception:
            PORT = 8787

    bootstrap_first_run()
    try:
        if args.port:
            PORT = int(args.port)
        else:
            PORT = int(CONFIG.get("port", 8787))
    except Exception:
        pass

    if not port_available(PORT):
        if is_inkwell_running(PORT):
            print(f"[inkwell] Inkwell is already running on port {PORT}", flush=True)
            if args.open or args.app:
                open_dashboard(PORT, prefer_app=args.app)
            sys.exit(0)
        print(f"[inkwell] port {PORT} is already in use — another Inkwell or app is bound to it.", flush=True)
        print(f"[inkwell] stop the other process or run: python server.py --port {PORT + 1}", flush=True)
        sys.exit(1)

    try:
        server = ThreadingHTTPServer((args.host, PORT), Handler)
    except OSError as e:
        print(f"[inkwell] could not bind {args.host}:{PORT}: {e}", flush=True)
        sys.exit(1)
    server.daemon_threads = True

    pid_path = write_pidfile(args.pidfile) if args.pidfile else None

    threading.Thread(target=google_poller, name="google-poller", daemon=True).start()
    start_background_helpers()

    ip = lan_ip()
    print(f"[inkwell] Inkwell v{VERSION} listening on {args.host}:{PORT} (mode: local)", flush=True)
    print(f"[inkwell] Open on this PC: http://localhost:{PORT}", flush=True)
    print(f"[inkwell] On your tablet/phone (same Wi-Fi): http://{ip}:{PORT}", flush=True)
    print("[inkwell] Windows may ask to allow Python through the firewall — click Allow (private networks).", flush=True)
    if args.open or args.app:
        threading.Thread(
            target=lambda: (time.sleep(0.3), open_dashboard(PORT, prefer_app=args.app)),
            daemon=True,
        ).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[inkwell] shutting down", flush=True)
    finally:
        server.server_close()
        remove_pidfile(pid_path)


if __name__ == "__main__":
    main()
