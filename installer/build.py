#!/usr/bin/env python3
"""Build the Windows Inkwell installer (Inno Setup 6).

Run with:
  %LOCALAPPDATA%\\hermes\\tools\\python-3.14.9+20261021-win32-x64\\python.exe installer/build.py

Steps:
  1. Download + verify the Python 3.12.7 embeddable zip (cached in installer/.cache/).
  2. Unpack it to installer/.cache/py.
  3. Stage installer/.cache/layout/ (server, public site files, config.default.json,
     LICENSE, README, embeddable python, icon.ico, launchers).
  4. Build installer/.cache/inkwell.ico (multi-size 16..256) from public/icons/icon-512.png.
  5. Run ISCC on installer/inkwell.iss -> dist/Inkwell-Setup-1.16.0.exe.
  6. Print sizes + sha256.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / ".cache"
PYDIR = CACHE / "py"
LAYOUT = CACHE / "layout"
PY_ZIP = CACHE / "python-3.12.7-embed-amd64.zip"
PY_URL = "https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip"
PY_SIZE = 11062583
VERSION = "1.16.0"
OUT_EXE = ROOT / "dist" / f"Inkwell-Setup-{VERSION}.exe"

SITE_FILES = [
    "index.html",
    "style.css",
    "app.js",
    "mascot.js",
    "sw.js",
    "manifest.webmanifest",
]
SITE_DIRS = ["assets", "icons"]

INKWELL_CMD = (
    "@echo off\r\n"
    "cd /d \"%~dp0\"\r\n"
    "\"%~dp0python\\python.exe\" \"%~dp0server.py\" --open --pidfile \"%~dp0inkwell.pid\"\r\n"
)

INKWELL_HIDDEN_VBS = (
    "Option Explicit\r\n"
    "Dim sh, fso, here\r\n"
    "Set sh = CreateObject(\"WScript.Shell\")\r\n"
    "Set fso = CreateObject(\"Scripting.FileSystemObject\")\r\n"
    "here = fso.GetParentFolderName(WScript.ScriptFullName)\r\n"
    "sh.CurrentDirectory = here\r\n"
    "sh.Run \"\"\"\" & here & \"\\python\\python.exe\"\" \"\"\" & here & \"\\server.py\"\" "
    "--open --pidfile \"\"\" & here & \"\\inkwell.pid\"\"\", 0, False\r\n"
)


def log(msg):
    print(f"[build] {msg}", flush=True)


def ensure_python_embed():
    CACHE.mkdir(parents=True, exist_ok=True)
    if not PY_ZIP.exists() or PY_ZIP.stat().st_size != PY_SIZE:
        log(f"downloading {PY_URL}")
        tmp = PY_ZIP.with_suffix(".part")
        urllib.request.urlretrieve(PY_URL, tmp)
        got = tmp.stat().st_size
        if got != PY_SIZE:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"python embed zip size mismatch: got {got}, expected {PY_SIZE}")
        os.replace(tmp, PY_ZIP)
    got = PY_ZIP.stat().st_size
    if got != PY_SIZE:
        raise SystemExit(f"python embed zip size mismatch: {got} != {PY_SIZE}")
    log(f"python embed zip: {PY_ZIP.name} ({got} bytes, verified)")
    if not (PYDIR / "python.exe").is_file():
        if PYDIR.exists():
            shutil.rmtree(PYDIR)
        PYDIR.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(PY_ZIP) as zf:
            zf.extractall(PYDIR)
        if not (PYDIR / "python.exe").is_file():
            raise SystemExit("python.exe missing after extracting embed zip")
    log(f"python embed unpacked: {PYDIR}")


def make_ico():
    from PIL import Image

    src = ROOT / "public" / "icons" / "icon-512.png"
    if not src.is_file():
        raise SystemExit(f"missing source icon: {src}")
    im = Image.open(src).convert("RGBA")
    sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    out = CACHE / "inkwell.ico"
    im.save(out, format="ICO", sizes=sizes)
    log(f"icon: {out} ({out.stat().st_size} bytes)")
    return out


def stage_layout(ico_path):
    if LAYOUT.exists():
        shutil.rmtree(LAYOUT)
    LAYOUT.mkdir(parents=True, exist_ok=True)

    for name in ["server.py", "config.default.json", "LICENSE", "README.md"]:
        src = ROOT / name
        if not src.is_file():
            raise SystemExit(f"missing required file: {src}")
        shutil.copy2(src, LAYOUT / name)

    pub = ROOT / "public"
    (LAYOUT / "public").mkdir(parents=True, exist_ok=True)
    for name in SITE_FILES:
        src = pub / name
        if not src.is_file():
            raise SystemExit(f"missing public file: {src}")
        shutil.copy2(src, LAYOUT / "public" / name)
    for d in SITE_DIRS:
        src = pub / d
        if not src.is_dir():
            raise SystemExit(f"missing public dir: {src}")
        shutil.copytree(src, LAYOUT / "public" / d)

    connector_src = ROOT / "connector"
    if not (connector_src / "media-helper.ps1").is_file():
        raise SystemExit(f"missing connector helper: {connector_src / 'media-helper.ps1'}")
    shutil.copytree(connector_src, LAYOUT / "connector")

    shutil.copytree(PYDIR, LAYOUT / "python")
    shutil.copy2(ico_path, LAYOUT / "icon.ico")

    (LAYOUT / "inkwell.cmd").write_bytes(INKWELL_CMD.encode("utf-8"))
    (LAYOUT / "inkwell-hidden.vbs").write_bytes(INKWELL_HIDDEN_VBS.encode("utf-8"))
    stop_src = HERE / "stop-inkwell.cmd"
    if not stop_src.is_file():
        raise SystemExit(f"missing helper: {stop_src}")
    stop_txt = stop_src.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n")
    (LAYOUT / "stop-inkwell.cmd").write_bytes(stop_txt.encode("utf-8"))
    log(f"layout staged: {LAYOUT}")
    total = 0
    count = 0
    for p in LAYOUT.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
            count += 1
    log(f"layout: {count} files, {total / (1024 * 1024):.1f} MB")


def find_iscc():
    cands = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ]
    which = shutil.which("ISCC.exe") or shutil.which("iscc")
    if which:
        cands.append(Path(which))
    for c in cands:
        if c and c.is_file():
            return c
    raise SystemExit("ISCC.exe not found (Inno Setup 6). Install with: winget install JRSoftware.InnoSetup")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ensure_python_embed()
    ico = make_ico()
    stage_layout(ico)
    iscc = find_iscc()
    log(f"ISCC: {iscc}")
    OUT_EXE.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(iscc), str(HERE / "inkwell.iss")], cwd=str(HERE), text=True, capture_output=True)
    if r.stdout:
        print(r.stdout.rstrip())
    if r.stderr:
        print(r.stderr.rstrip(), file=sys.stderr)
    if r.returncode != 0:
        raise SystemExit(f"ISCC failed with exit code {r.returncode}")
    if not OUT_EXE.is_file():
        raise SystemExit(f"installer not produced: {OUT_EXE}")
    size = OUT_EXE.stat().st_size
    digest = sha256(OUT_EXE)
    print(f"[build] installer: {OUT_EXE}")
    print(f"[build] size: {size} bytes ({size / (1024 * 1024):.2f} MB)")
    print(f"[build] sha256: {digest}")
    print(f"[build] python embed: {PY_ZIP.stat().st_size} bytes, icon: {ico.stat().st_size} bytes")


if __name__ == "__main__":
    main()
