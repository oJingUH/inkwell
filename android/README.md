# Inkwell APK

Android WebView wrapper for the **Inkwell** dashboard. It opens the dashboard
fullscreen (immersive, no status/nav bars) with the Inky app icon and remembers
the dashboard address you enter on first run. No offline bundling — it is a
client for the Inkwell desktop app / server (for example on `PHYXEON`).

- Package: `com.squid.inkwell`
- Label: **Inkwell**
- versionName `1.3.2`, versionCode `5`, minSdk 26, targetSdk 34
- No hard-coded server address: the first launch asks for the address.
- WebView wrapper only: new web features (such as the v1.3.0 Companions —
  selectable mascots, tap/boop, speech bubbles, long-press petting) come from
  the Inkwell server and need no APK change.

## First run (Connect to Inkwell)

On a fresh install (no saved address) the app shows a native **Connect to
Inkwell** screen instead of loading anything:

- Title `Connect to Inkwell`, short explanation, `Dashboard URL` field
  (`textUri`, hint `http://192.168.1.20:8787`), primary **Connect** button and a
  secondary **Quit** button, plus a helper line:
  `Same Wi-Fi as your PC.  USB: adb reverse tcp:8787 tcp:8787  then use http://127.0.0.1:8787`
- Enter the address shown in the Inkwell window on the PC and tap **Connect**
  (or the keyboard's Go key). Input is trimmed, `http://` is added when no
  scheme is given, a trailing slash is stripped, and anything that is not an
  `http(s)` URL with a host shows the inline error
  `That doesn't look like a web address`.
- The address is saved to SharedPreferences `inkwell` / `url` and loaded. On
  later launches the saved address is loaded directly (no connect screen).
- The screen is a `ScrollView`; when the soft keyboard opens the content is
  padded by the IME height and scrolled so **Connect** stays visible above the
  keyboard.

## Changing the address

- If the dashboard cannot be reached (connection error, HTTP >= 400, SSL error)
  or does not finish loading within 20 s, the native **Can't reach Inkwell**
  overlay appears with the failing URL, an editable `Dashboard URL` field
  (prefilled with the saved address, labelled **Change address**),
  **Save & Retry** (validates, saves, reloads) and **Reload** (retries the
  current address).
- To start over completely, clear the saved address with the debug extra below
  (`--ez reset true`) or Android Settings → Apps → Inkwell → Storage → Clear
  storage; the next launch shows the connect screen again.

## adb testing extras

    # Fresh-launch override: saves the URL and loads it directly
    adb shell am start -n com.squid.inkwell/.MainActivity --es url http://192.168.1.14:8787/

    # Clear the saved URL and show the connect screen
    adb shell am start -n com.squid.inkwell/.MainActivity --ez reset true

    # Both together: reset, then load the given URL (e.g. a bad one to see the error overlay)
    adb shell am start -n com.squid.inkwell/.MainActivity --ez reset true --es url http://192.168.1.14:1/

    # Simulate a fresh install (keeps the APK, wipes SharedPreferences)
    adb shell pm clear com.squid.inkwell

The activity is `singleTop`, so when it is already on screen these intents are
delivered to `onNewIntent` and take effect without restarting the app. A
delivery log line is written for debugging: `adb logcat -s Inkwell` prints
`onNewIntent reset=... url=...`.

## Build

No Gradle; built directly with SDK tools via `build.py` (Python 3.14) or
`build.cmd`. Run from this folder:

    # Debug build (debug.keystore) -> inkwell.apk
    python build.py

    # Release build (keystore/inkwell-release.jks) -> dist/inkwell-1.3.2.apk
    python build.py --release

Both print the output path, size and sha256. Pipeline: aapt2 compile → aapt2
link (versionCode 5, versionName 1.3.2) → javac → d8 → add classes.dex →
zipalign → apksigner sign. The release path signs with
`apksigner sign --v2-signing-enabled true --v3-signing-enabled true`.

On this machine use the toolchain Python:
`C:/Users/Rubixcube/AppData/Local/hermes/tools/python-3.14.9+20261021-win32-x64/python.exe`
(e.g. `& "C:/.../python.exe" build.py --release` in PowerShell, or the MSYS
path in git-bash).

Toolchain (private, under `C:/Users/Rubixcube/`, no admin):

- JDK 21: `C:/Users/Rubixcube/tools/jdk21` (Temurin 21)
- Android SDK: `C:/Users/Rubixcube/Android/Sdk`
  - `platforms/android-35/android.jar`
  - `build-tools/35.0.0/` (aapt2, d8, zipalign, apksigner)

Override with `INKWELL_JAVA_HOME` / `INKWELL_SDK_ROOT` if needed. `apksigner`
needs `JAVA_HOME`/`java` on PATH when run manually (build.py sets it itself).

## Signing

- Debug (`python build.py`): local `debug.keystore`, alias `inkwell`,
  storepass/keypass `android` — for local sideload testing only.
- Release (`python build.py --release`): `keystore/inkwell-release.jks`
  (RSA 2048, alias `inkwell`, validity 10000 days, storepass/keypass
  `inkwell`), created automatically on first release build. See
  `keystore/README.md`. **The keystore is git-ignored — do not commit it.**
  Keep it locally: future updates must be signed with the same key to install
  over an existing release install (`adb install -r`). Switching an installed
  device from a debug-signed build to the release-signed APK requires
  uninstalling the debug build once
  (`INSTALL_FAILED_UPDATE_INCOMPATIBLE` otherwise).

## Install

    adb install -r dist/inkwell-1.3.2.apk
    adb shell am start -n com.squid.inkwell/.MainActivity

## Verifying a build

    apksigner verify --verbose dist/inkwell-1.3.2.apk
    aapt2 dump badging dist/inkwell-1.3.2.apk | head -3

## Tablet quirks (Galaxy Tab S10 FE, serial R52Y303RX0P)

- System font scale is 1.3, which broke the dashboard layout fit; the WebView
  keeps `setTextZoom(100)` so the dashboard renders at the size it was designed
  for. Do not remove it.
- WebView caches the dashboard's web assets aggressively. After the desktop app
  is updated, force-stop the app before relaunching to pick up new web assets:
  `adb shell am force-stop com.squid.inkwell` then start it again.
- The window is edge-to-edge (`setDecorFitsSystemWindows(false)`), so the IME
  overlays content; the connect screen handles IME insets itself (see above).
- Some static assets (for example `/assets/*.png`) are served with
  `Cache-Control: public, max-age=86400`; if a web asset change does not appear
  after force-stop, clear app data with `adb shell pm clear com.squid.inkwell`
  and relaunch with `--es url http://127.0.0.1:8787`.
- Back button: hides the error overlay, or goes back in the WebView, or sends
  the app to the background — it never finishes the activity.
- Verified screenshots and artifacts from the 1.2.0 ship run are in
  `verify/ship/` (connect, dashboard, error-overlay, dashboard-restored,
  final-home, apksigner.txt, badging.txt, logcat.txt).
- Verified screenshots from the 1.3.0 Companions run are in `verify/pet/`
  (home, settings-companion, mochi, mochi-home, pet).
- Verified screenshots from the 1.3.2 companion-colour run are in
  `verify/colors/` (Ember home, Phosphor home, final Ember home, build checks).

## Layout

    AndroidManifest.xml        manifest (package com.squid.inkwell, singleTop activity)
    src/com/squid/inkwell/MainActivity.java   everything: WebView, connect screen, error overlay
    res/                       app icon (mipmaps), app_name, AppTheme
    build.py / build.cmd       SDK build script (--release for the signed release APK)
    keystore/                  release keystore + README (jks git-ignored)
    dist/inkwell-1.3.2.apk     signed release APK (git-ignored build output)
    verify/ship/               on-device verification evidence for 1.2.0
    verify/pet/                on-device verification evidence for 1.3.0 (Companions)