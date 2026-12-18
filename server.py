#!/usr/bin/env python3
"""Inkwell — Squid's tablet dashboard server (stdlib only)."""

import argparse
import ctypes
import copy
import hmac
import json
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.3.3"
ROOT = Path(__file__).resolve().parent
PUBLIC = (ROOT / "public").resolve()
AGENT = (os.environ.get("INKWELL_AGENT_URL") or "http://127.0.0.1:8765").rstrip("/")
DENVER = {"city": "Denver", "lat": 39.739, "lon": -104.985}
MEDIA_ACTIONS = {"playpause", "next", "prev", "seek"}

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


# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------
CONFIG_PATH = ROOT / "config.json"
EVENTS_PATH = ROOT / "events.json"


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
                cfg.update(raw)
                cfg["mascot"] = mascot
                cfg["chat"] = chat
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
MODE = "agent"  # "agent" | "standalone"


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def now_ms():
    return int(time.time() * 1000)


def agent_fetch(path, method="GET", timeout=2.5, body=None, headers=None):
    req = urllib.request.Request(
        AGENT + path, method=method, data=body, headers=headers or {}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(), r.headers.get("Content-Type", "")


def agent_json(path, method="GET", timeout=2.5):
    status, raw, _ = agent_fetch(path, method=method, timeout=timeout)
    return status, json.loads(raw.decode("utf-8", "replace"))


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


STATE_CACHE = Cache()
STATE_LAST_REQ = 0.0
STATE_LOCK = threading.Lock()
WEATHER_CACHE = Cache()
WEATHER_LOCK = threading.Lock()
LOCAL_STATE_CACHE = Cache()


# ----------------------------------------------------------------------------
# /api/state fetch + poller
# ----------------------------------------------------------------------------
def fetch_state():
    _, data = agent_json("/api/state", timeout=2.5)
    if isinstance(data, dict):
        STATE_CACHE.set(data)
    return data


def state_poller():
    global MODE
    last_poll = 0.0
    last_probe = time.time()
    while True:
        try:
            if MODE == "agent":
                active = (time.time() - STATE_LAST_REQ) <= 60.0
                if active and (time.time() - last_poll) >= 1.0:
                    last_poll = time.time()
                    try:
                        fetch_state()
                    except Exception:
                        MODE = "standalone"
                        last_probe = time.time()
            else:
                # periodically re-probe the agent so it can come back later
                if (time.time() - last_probe) >= 10.0:
                    last_probe = time.time()
                    try:
                        _, data = agent_json("/api/state", timeout=1.2)
                        if isinstance(data, dict):
                            STATE_CACHE.set(data)
                            MODE = "agent"
                    except Exception:
                        pass
        except Exception:
            pass
        time.sleep(0.25)


# ----------------------------------------------------------------------------
# local, stdlib-only collector (standalone mode)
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
    }


def _nvidia_smi_gpu():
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
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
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
    line = (r.stdout or "").strip().splitlines()
    if not line:
        return None
    parts = [p.strip() for p in line[0].split(",")]

    def num(i):
        if i >= len(parts):
            return None
        try:
            v = float(parts[i])
            return v if v == v else None
        except Exception:
            return None

    name = parts[0] if parts and parts[0] else None
    mem_used = num(2)
    mem_total = num(3)
    g = _empty_gpu()
    g["name"] = name
    g["util"] = num(1)
    g["temp"] = num(4)
    g["vramUsed"] = round(mem_used / 1024.0, 2) if mem_used is not None else None
    g["vramTotal"] = round(mem_total / 1024.0, 2) if mem_total is not None else None
    if name or g["util"] is not None:
        g["vendor"] = "nvidia"
        g["source"] = "nvidia-smi"
    return g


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
    gpu = _empty_gpu()
    if include_gpu:
        try:
            g = _nvidia_smi_gpu()
            if g:
                gpu = g
        except Exception:
            pass
    state = {
        "ts": now_ms(),
        "host": friendly_host(),
        "os": _os_tag(),
        "mode": "standalone",
        "pc": {
            "cpu": cpu,
            "cpuTemp": None,
            "cpuName": _cpu_name(),
            "ramUsedGb": ram_used,
            "ramTotalGb": ram_total,
            "gpu": gpu,
            "gpus": [gpu],
            "netDownBps": None,
            "netUpBps": None,
            "disks": _disks(),
            "uptimeSec": _uptime_sec(),
            "cpuCores": os.cpu_count(),
        },
        "media": None,
        "audio": {"volume": 0, "muted": False, "canControl": False},
        "ping": None,
    }
    return state, new_prev


def local_collector():
    prev = None
    first = True
    while True:
        try:
            standalone = MODE == "standalone"
            snap, new_prev = build_local_state(prev, include_gpu=standalone)
            prev = new_prev
            if standalone or LOCAL_STATE_CACHE.value is None:
                LOCAL_STATE_CACHE.set(snap)
            sleep_s = 0.25 if first else (1.0 if standalone else 1.5)
            first = False
            time.sleep(sleep_s)
        except Exception:
            time.sleep(1.0)


def handle_state():
    global STATE_LAST_REQ, MODE
    STATE_LAST_REQ = time.time()
    if MODE == "standalone":
        val, _ = LOCAL_STATE_CACHE.get(3600)
        if val is None:
            try:
                val, _ = build_local_state(None, include_gpu=False)
                LOCAL_STATE_CACHE.set(val)
            except Exception:
                val = {"ts": now_ms(), "host": friendly_host(), "os": _os_tag(), "mode": "standalone",
                       "pc": {"cpu": None, "cpuTemp": None, "cpuName": None, "ramUsedGb": None,
                              "ramTotalGb": None, "gpu": _empty_gpu(), "gpus": [_empty_gpu()],
                              "netDownBps": None, "netUpBps": None, "disks": [], "uptimeSec": None},
                       "media": None, "audio": {"volume": 0, "muted": False, "canControl": False}, "ping": None}
        out = dict(val)
        out["ok"] = True
        ts = val.get("ts")
        out["ageMs"] = max(0, now_ms() - ts) if isinstance(ts, (int, float)) else int((LOCAL_STATE_CACHE.age() or 0) * 1000)
        return out
    # serve cache if <= 0.5 s old
    val, _ = STATE_CACHE.get(0.5)
    if val is not None:
        out = dict(val)
        out["ok"] = True
        ts = val.get("ts")
        out["ageMs"] = max(0, now_ms() - ts) if isinstance(ts, (int, float)) else int((STATE_CACHE.age() or 0) * 1000)
        return out
    try:
        with STATE_LOCK:
            val, _ = STATE_CACHE.get(0.5)
            if val is None:
                val = fetch_state()
            out = dict(val)
            out["ok"] = True
            ts = val.get("ts")
            out["ageMs"] = max(0, now_ms() - ts) if isinstance(ts, (int, float)) else int((STATE_CACHE.age() or 0) * 1000)
            return out
    except Exception:
        MODE = "standalone"
        fallback, _ = build_local_state(None, include_gpu=False)
        fallback["ok"] = True
        fallback["ageMs"] = 0
        return fallback


# ----------------------------------------------------------------------------
# /api/work
# ----------------------------------------------------------------------------
def standalone_work():
    return {"ok": True, "sessions": [], "hermes": {"online": False, "agents": [], "sessions": []}}


def handle_work():
    if MODE != "agent":
        return standalone_work()
    try:
        _, data = agent_json("/api/work", timeout=3.0)
        if isinstance(data, dict):
            data.setdefault("ok", True)
            return data
        return {"ok": False, "sessions": [], "hermes": None, "error": "bad agent reply"}
    except Exception:
        return standalone_work()


# ----------------------------------------------------------------------------
# /api/tasks (read-only sqlite)
# ----------------------------------------------------------------------------
def handle_tasks():
    counts = {"running": 0, "ready": 0, "blocked": 0, "todo": 0}
    db = Path(os.path.expandvars(r"%LOCALAPPDATA%\hermes\kanban.db"))
    if not db.exists():
        return {"tasks": [], "counts": counts, "error": "kanban db not found"}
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
            st = status if status in counts else None
            if st:
                counts[st] += 1
        return {"tasks": tasks, "counts": counts}
    except Exception as e:
        return {"tasks": [], "counts": counts, "error": str(e)}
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
    return {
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
            stale = WEATHER_CACHE.value
            if stale is not None:
                out = dict(stale)
                out["stale"] = True
                out["error"] = str(e)
                return out
            return {"ok": False, "error": str(e)}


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
# /api/calendar
# ----------------------------------------------------------------------------
def handle_calendar():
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
    agent_events = []
    try:
        _, cal = agent_json("/api/calendar", timeout=2.0)
        if isinstance(cal, dict) and isinstance(cal.get("events"), list):
            agent_events = cal["events"]
    except Exception:
        agent_events = []
    return {"local": local, "agent": agent_events}


# ----------------------------------------------------------------------------
# adb reverse
# ----------------------------------------------------------------------------
def run_adb_reverse(port):
    if MODE != "agent":
        return "skipped (standalone mode)"
    try:
        _, info = agent_json("/api/info", timeout=2.5)
    except Exception as e:
        return f"skipped (agent unreachable: {e})"
    adb = info.get("adb")
    entries = info.get("deviceEntries") or []
    if not adb or not os.path.isfile(adb):
        return "skipped (adb not found)"
    if not entries:
        return "skipped (no device)"
    results = []
    for ent in entries:
        serial = ent.get("serial") if isinstance(ent, dict) else None
        if not serial:
            continue
        try:
            r = subprocess.run(
                [adb, "-s", serial, "reverse", f"tcp:{port}", f"tcp:{port}"],
                capture_output=True, text=True, timeout=8,
            )
            if r.returncode == 0:
                results.append(f"{serial}: ok")
            else:
                msg = (r.stderr or r.stdout or "").strip().replace("\n", " ")
                results.append(f"{serial}: failed rc={r.returncode} {msg[:160]}")
        except Exception as e:
            results.append(f"{serial}: failed {e}")
    return "; ".join(results) if results else "skipped (no serial)"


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
            cache = "no-store"
        elif rel.startswith("assets/") or rel.startswith("icons/") or rel == "manifest.webmanifest":
            cache = "no-cache"
        else:
            cache = "no-store"
        try:
            body = target.read_bytes()
        except Exception:
            return self.send_bytes(404, b"not found", "text/plain; charset=utf-8", "no-store")
        extra = {"Service-Worker-Allowed": "/"} if rel == "sw.js" else None
        return self.send_bytes(200, body, ctype, cache, extra)

    def route_api_get(self, path, query):
        if path == "/api/health":
            global MODE
            agent = False
            host = None
            mode = MODE
            if MODE == "agent":
                try:
                    _, st = agent_json("/api/state", timeout=1.5)
                    agent = True
                    if isinstance(st, dict):
                        STATE_CACHE.set(st)
                        host = st.get("host") or host
                except Exception:
                    MODE = "standalone"
                    mode = "standalone"
                    agent = False
            if MODE == "standalone" or not agent:
                mode = "standalone"
                agent = False
                host = friendly_host()
            if not host:
                host = friendly_host()
            return self.send_json({"ok": True, "agent": agent, "host": host, "version": VERSION, "mode": mode})

        if path == "/api/state":
            return self.send_json(handle_state())

        if path == "/api/work":
            return self.send_json(handle_work())

        if path == "/api/tasks":
            return self.send_json(handle_tasks())

        if path == "/api/weather":
            return self.send_json(handle_weather())

        if path == "/api/calendar":
            return self.send_json(handle_calendar())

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
            return self.send_json(out)

        if path == "/api/spectrum":
            if MODE != "agent":
                return self.send_json({"shown": False, "active": False, "fps": 0, "b": None, "ok": True})
            try:
                _, data = agent_json("/api/spectrum", timeout=1.5)
                if not isinstance(data, dict):
                    return self.send_json({"shown": False, "active": False, "fps": 0, "b": None, "ok": False})
                return self.send_json(data)
            except Exception as e:
                return self.send_json({"shown": False, "active": False, "fps": 0, "b": None, "ok": False, "error": "agent unreachable", "detail": str(e)})

        if path == "/api/art":
            if MODE != "agent":
                return self.send_empty(204)
            try:
                status, body, ctype = agent_fetch("/api/art", timeout=3.0)
                if status == 204 or not body:
                    return self.send_empty(204)
                return self.send_bytes(200, body, ctype or "image/jpeg", "no-store")
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return self.send_empty(204)
                return self.send_empty(204)
            except Exception:
                return self.send_empty(204)

        return self.send_json({"ok": False, "error": "unknown endpoint"}, 404)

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

        if path in ("/api/chat", "/api/chat/pin", "/api/chat/pin/change"):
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
            if MODE != "agent":
                return self.send_json({"ok": False, "error": "no_media_source"}, 200)
            suffix = ("?" + query) if query else ""
            try:
                status, body, _ = agent_fetch(f"/api/media/{action}{suffix}", method="POST", body=b"", timeout=4.0)
                try:
                    parsed = json.loads(body.decode("utf-8", "replace"))
                    return self.send_json(parsed, status)
                except Exception:
                    return self.send_bytes(status, body, "application/json; charset=utf-8", "no-store")
            except urllib.error.HTTPError as e:
                try:
                    raw = e.read()
                    return self.send_bytes(e.code, raw, "application/json; charset=utf-8", "no-store")
                except Exception:
                    return self.send_json({"ok": False, "error": f"agent http {e.code}"}, e.code)
            except Exception as e:
                return self.send_json({"ok": False, "error": "agent unreachable", "detail": str(e)})

        if path == "/api/volume":
            if MODE != "agent":
                return self.send_json({"ok": False, "error": "no_media_source"}, 200)
            suffix = ("?" + query) if query else ""
            try:
                status, body, _ = agent_fetch(f"/api/volume{suffix}", method="POST", body=b"", timeout=4.0)
                try:
                    parsed = json.loads(body.decode("utf-8", "replace"))
                    return self.send_json(parsed, status)
                except Exception:
                    return self.send_bytes(status, body, "application/json; charset=utf-8", "no-store")
            except urllib.error.HTTPError as e:
                try:
                    raw = e.read()
                    return self.send_bytes(e.code, raw, "application/json; charset=utf-8", "no-store")
                except Exception:
                    return self.send_json({"ok": False, "error": f"agent http {e.code}"}, e.code)
            except Exception as e:
                return self.send_json({"ok": False, "error": "agent unreachable", "detail": str(e)})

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
    global PORT, MODE, CONFIG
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

    # agent status / mode detection
    agent_ok = False
    try:
        _, st = agent_json("/api/state", timeout=1.5)
        STATE_CACHE.set(st)
        agent_ok = True
        MODE = "agent"
    except Exception:
        agent_ok = False
        MODE = "standalone"
    if agent_ok:
        print(f"[inkwell] PhoneBox agent: reachable at {AGENT}", flush=True)
    else:
        print(f"[inkwell] PhoneBox agent: offline — running standalone (local collector)", flush=True)

    # adb reverse (non-fatal)
    adb_msg = run_adb_reverse(PORT)
    print(f"[inkwell] adb reverse tcp:{PORT}: {adb_msg}", flush=True)

    try:
        server = ThreadingHTTPServer((args.host, PORT), Handler)
    except OSError as e:
        print(f"[inkwell] could not bind {args.host}:{PORT}: {e}", flush=True)
        sys.exit(1)
    server.daemon_threads = True

    pid_path = write_pidfile(args.pidfile) if args.pidfile else None

    threading.Thread(target=state_poller, name="state-poller", daemon=True).start()
    threading.Thread(target=local_collector, name="local-collector", daemon=True).start()

    ip = lan_ip()
    print(f"[inkwell] Inkwell v{VERSION} listening on {args.host}:{PORT} (mode: {MODE})", flush=True)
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
