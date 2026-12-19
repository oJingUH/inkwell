#!/usr/bin/env python3
"""Build inkwell.apk directly with Android SDK tools (no Gradle).

Usage:  python build.py            -> debug build, output inkwell.apk
        python build.py --release  -> release build, output dist/inkwell-1.12.1.apk
Requires the private toolchain described in README.md:
  JDK 21          C:/Users/Rubixcube/tools/jdk21
  Android SDK     C:/Users/Rubixcube/Android/Sdk  (platforms/android-35, build-tools/35.0.0)
Set INKWELL_JAVA_HOME / INKWELL_SDK_ROOT to override.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JAVA_HOME = Path(os.environ.get("INKWELL_JAVA_HOME", "C:/Users/Rubixcube/tools/jdk21"))
SDK_ROOT = Path(os.environ.get("INKWELL_SDK_ROOT", "C:/Users/Rubixcube/Android/Sdk"))
PLATFORM = os.environ.get("INKWELL_PLATFORM", "android-35")
BUILD_TOOLS = os.environ.get("INKWELL_BUILD_TOOLS", "35.0.0")

VERSION_CODE = "16"
VERSION_NAME = "1.12.1"

ANDROID_JAR = SDK_ROOT / "platforms" / PLATFORM / "android.jar"
BT = SDK_ROOT / "build-tools" / BUILD_TOOLS
AAPT2 = BT / "aapt2.exe"
D8 = BT / "d8.bat"
ZIPALIGN = BT / "zipalign.exe"
APKSIGNER = BT / "apksigner.bat"
JAVAC = JAVA_HOME / "bin" / "javac.exe"
KEYTOOL = JAVA_HOME / "bin" / "keytool.exe"

BUILD = ROOT / "build"
GEN = BUILD / "gen"
CLASSES = BUILD / "classes"
DEX = BUILD / "dex"
COMPILED_FLATS = BUILD / "compiled"
COMPILED_ZIP = BUILD / "compiled.zip"
BASE_APK = BUILD / "base.apk"
UNSIGNED_APK = BUILD / "unsigned.apk"
ALIGNED_APK = BUILD / "aligned.apk"

DEBUG_KEYSTORE = ROOT / "debug.keystore"
DEBUG_OUT_APK = ROOT / "inkwell.apk"

RELEASE_KEYSTORE = ROOT / "keystore" / "inkwell-release.jks"
RELEASE_ALIAS = "inkwell"
RELEASE_PASS = "inkwell"
RELEASE_OUT_APK = ROOT / "dist" / f"inkwell-{VERSION_NAME}.apk"


def run(cmd, env=None):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    e = os.environ.copy()
    e["JAVA_HOME"] = str(JAVA_HOME)
    e["PATH"] = str(JAVA_HOME / "bin") + os.pathsep + e.get("PATH", "")
    if env:
        e.update(env)
    r = subprocess.run([str(c) for c in cmd], cwd=str(ROOT), env=e)
    if r.returncode != 0:
        sys.exit(f"command failed ({r.returncode}): {cmd[0]}")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Build inkwell.apk with SDK tools.")
    parser.add_argument("--release", action="store_true",
                        help=f"sign with {RELEASE_KEYSTORE.relative_to(ROOT)} and write "
                             f"{RELEASE_OUT_APK.relative_to(ROOT)}")
    args = parser.parse_args()

    for p in (ANDROID_JAR, AAPT2, D8, ZIPALIGN, APKSIGNER, JAVAC, KEYTOOL):
        if not p.exists():
            sys.exit(f"missing tool: {p}")

    for d in (GEN, CLASSES, DEX, COMPILED_FLATS):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    for f in (COMPILED_ZIP, BASE_APK, UNSIGNED_APK, ALIGNED_APK):
        if f.exists():
            f.unlink()

    # 1. aapt2 compile resources
    run([AAPT2, "compile", "--dir", "res", "-o", COMPILED_ZIP])

    # 2. aapt2 link
    run([
        AAPT2, "link", "-o", BASE_APK,
        "-I", ANDROID_JAR,
        "--manifest", "AndroidManifest.xml",
        "--min-sdk-version", "26",
        "--target-sdk-version", "34",
        "--version-code", VERSION_CODE,
        "--version-name", VERSION_NAME,
        "--java", GEN,
        COMPILED_ZIP,
    ])

    # 3. javac
    java_sources = [str(p) for p in sorted((ROOT / "src").rglob("*.java"))]
    r_sources = [str(p) for p in sorted(GEN.rglob("*.java"))]
    sources = r_sources + java_sources
    run([
        JAVAC, "-source", "8", "-target", "8", "-Xlint:-options",
        "-bootclasspath", ANDROID_JAR,
        "-d", CLASSES,
        *sources,
    ])

    # 4. d8
    class_files = [str(p) for p in sorted(CLASSES.rglob("*.class"))]
    run([
        D8, "--release", "--lib", ANDROID_JAR, "--min-api", "26",
        "--output", DEX,
        *class_files,
    ])
    classes_dex = DEX / "classes.dex"
    if not classes_dex.exists():
        sys.exit("d8 did not produce build/dex/classes.dex")

    # 5. add classes.dex to base apk root
    shutil.copyfile(BASE_APK, UNSIGNED_APK)
    with zipfile.ZipFile(UNSIGNED_APK, "a", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(classes_dex, "classes.dex")

    # 6. zipalign
    run([ZIPALIGN, "-f", "4", UNSIGNED_APK, ALIGNED_APK])

    # 7. keystore + sign
    if args.release:
        if not RELEASE_KEYSTORE.exists():
            RELEASE_KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
            run([
                KEYTOOL, "-genkeypair",
                "-keystore", RELEASE_KEYSTORE, "-alias", RELEASE_ALIAS,
                "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                "-storepass", RELEASE_PASS, "-keypass", RELEASE_PASS,
                "-dname", "CN=Inkwell",
            ])
        out_apk = RELEASE_OUT_APK
        out_apk.parent.mkdir(parents=True, exist_ok=True)
        run([
            APKSIGNER, "sign",
            "--ks", RELEASE_KEYSTORE,
            "--ks-key-alias", RELEASE_ALIAS,
            "--ks-pass", f"pass:{RELEASE_PASS}",
            "--key-pass", f"pass:{RELEASE_PASS}",
            "--v2-signing-enabled", "true",
            "--v3-signing-enabled", "true",
            "--out", out_apk,
            ALIGNED_APK,
        ])
    else:
        if not DEBUG_KEYSTORE.exists():
            run([
                KEYTOOL, "-genkeypair",
                "-keystore", DEBUG_KEYSTORE, "-alias", "inkwell",
                "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                "-storepass", "android", "-keypass", "android",
                "-dname", "CN=Inkwell",
            ])
        out_apk = DEBUG_OUT_APK
        run([
            APKSIGNER, "sign",
            "--ks", DEBUG_KEYSTORE,
            "--ks-pass", "pass:android",
            "--key-pass", "pass:android",
            "--out", out_apk,
            ALIGNED_APK,
        ])

    print(f"\nBuilt {out_apk}")
    print(f"  size:   {out_apk.stat().st_size} bytes")
    print(f"  sha256: {sha256_of(out_apk)}")


if __name__ == "__main__":
    main()
