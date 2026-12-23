# Inkwell APK

Android WebView wrapper for the **Inkwell** dashboard. It opens the dashboard
fullscreen (immersive, no status/nav bars) with the Inky app icon and remembers
the dashboard address you enter on first run. No offline bundling — it is a
client for the Inkwell desktop app / server (for example on `PHYXEON`).

- Package: `com.squid.inkwell`
- Label: **Inkwell**
- versionName `1.16.1`, versionCode `22`, minSdk 26, targetSdk 34
- No hard-coded server address: the first launch asks for the address.
- WebView wrapper: most features (such as the v1.3.0 Companions and the v1.7.0
  Ask Inky pet assistant) come from the Inkwell server and need no APK change.
  The v1.8.0 **voice bridge** (`window.inkwellVoice`, see below) is native and
  ships in the APK.

## First run (Connect to Inkwell)

On a fresh install (no saved address) the app shows a native **Connect to
Inkwell** screen instead of loading anything:

- Title `Connect to Inkwell`, short explanation, `Dashboard URL` field
  (`textUri`, hint `http://192.168.1.20:8787`), primary **Connect** button and a
  secondary **Quit** button, plus a helper line:
  `Same Wi-Fi as your PC. USB: run adb reverse tcp:8787 tcp:8787, then use http://127.0.0.1:8787`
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

## Voice bridge (v1.8.0)

The APK injects a native speech bridge into the WebView before any page loads:

- `window.inkwellVoice` (installed with `webView.addJavascriptInterface(..., "inkwellVoice")`):

  | Method | Behaviour |
  |---|---|
  | `available()` | `true` iff `SpeechRecognizer.isRecognitionAvailable()` (does not need RECORD_AUDIO) |
  | `start()` | starts a session; requests `RECORD_AUDIO` at runtime when missing; a second `start()` while active emits `error/busy` only (the session continues) |
  | `stop()` | `SpeechRecognizer.stopListening()` → final result; 5 s watchdog falls back to `error/no-speech` |
  | `cancel()` | aborts the session (`SpeechRecognizer.cancel()`), emits `error/cancelled` then `end`; idle → no-op |

- Native events are pushed back with `webView.evaluateJavascript("window.inkwellVoiceOn({...})")`:
  `{"type":"partial","text":...}`, `{"type":"final","text":...}`,
  `{"type":"error","code":"no-speech|no-match|network|busy|audio|no-permission|unsupported|cancelled|unknown"}`,
  `{"type":"end"}`. Per session: partials, then one `final` or one `error`, then exactly one `end`.
- `@JavascriptInterface` methods hop to the main looper before touching
  `SpeechRecognizer` or `evaluateJavascript`. The recognizer is created per
  session and destroyed after `final`/`error`/`cancel`.
- `RECORD_AUDIO` is declared in the manifest plus a `<queries>` entry for
  `android.speech.RecognitionService` (Android 11+ package visibility, otherwise
  `isRecognitionAvailable()` returns false). The runtime dialog uses request
  code `4101`; grant → the session starts seamlessly; deny → `error/no-permission`
  + `end` (the web side hides the mic and keeps the ask bar as plain typing).
- `onPause()` cancels a live session (`cancelled` + `end`) so it never survives
  backgrounding. Two Android-specific details handled here:
  - the system `RECORD_AUDIO` dialog pauses the activity on Android 17, so
    `onPause` leaves a pending permission request alone (no recognizer exists
    yet) — `onRequestPermissionsResult` finishes it;
  - while that dialog is up `webView.onPause()` is skipped, because it flips
    `document.hidden` and the web side cancels a listening session on
    `visibilitychange`.
- `onDestroy()` removes the watchdog, cancels/destroys the recognizer and drops
  the WebView reference — no `evaluateJavascript` after `onDestroy`.
- Logging (`adb logcat -s Inkwell`) is greppable and never contains transcript
  text: `voice available=<b>`, `voice start`, `voice stop`, `voice cancel`,
  `voice partial len=<n>`, `voice final len=<n>`, `voice error <code>`,
  `voice end`.

Full contract: `docs/dev/SPEC-VOICE.md` (git-ignored).

## Build

No Gradle; built directly with SDK tools via `build.py` (Python 3.14) or
`build.cmd`. Run from this folder:

    # Debug build (debug.keystore) -> inkwell.apk
    python build.py

    # Release build (keystore/inkwell-release.jks) -> dist/inkwell-1.16.1.apk
    python build.py --release

Both print the output path, size and sha256. Pipeline: aapt2 compile → aapt2
link (versionCode 22, versionName 1.16.1) → javac → d8 → add classes.dex →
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

    adb install -r dist/inkwell-1.16.1.apk
    adb shell am start -n com.squid.inkwell/.MainActivity

## Verifying a build

    apksigner verify --verbose dist/inkwell-1.16.1.apk
    aapt2 dump badging dist/inkwell-1.16.1.apk | head -3
    aapt2 dump badging dist/inkwell-1.16.1.apk | grep RECORD_AUDIO
    aapt2 dump xmltree --file AndroidManifest.xml dist/inkwell-1.16.1.apk | grep -A3 "E: queries"

## Tablet quirks (Galaxy Tab S10 FE, serial R52Y303RX0P)

- System font size: the app does **not** pin `setTextZoom(100)` — the WebView follows
  Android's system font scale (Settings → Accessibility → Font size; the tablet's
  `font_scale=1.3` setting gives ~130% text). The dashboard CSS wraps and grows the
  card headers, rail header, clock card, weather stats, system glance rows, tab bar
  and chips so 100 / 130 / 200 % render without clipping (it used to ignore the
  system setting). There is no in-app text-size control; change the system setting
  and reopen the app. Verified by font-scale emulation in a Chromium engine (see
  `verify/v1.16.1-tablet/`).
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
- Voice bridge testing on this tablet: the system `RECORD_AUDIO` dialog pauses
  the activity and `webView.onPause()` hides the page (`document.hidden`) — the
  APK skips the WebView pause while its own permission request is pending (see
  Voice bridge above). If the rail's Ask button or the mic is missing after a
  web update, the service worker is serving an old shell: force-stop, then
  `adb shell pm clear com.squid.inkwell` and relaunch with
  `--es url http://127.0.0.1:8787/` (clearing data also revokes RECORD_AUDIO —
  grant it again with `adb shell pm grant com.squid.inkwell android.permission.RECORD_AUDIO`
  or through the dialog).
- Verified screenshots and artifacts from the 1.2.0 ship run are in
  `verify/ship/` (connect, dashboard, error-overlay, dashboard-restored,
  final-home, apksigner.txt, badging.txt, logcat.txt).
- Verified screenshots from the 1.3.0 Companions run are in `verify/pet/`
  (home, settings-companion, mochi, mochi-home, pet).
- Verified screenshots from the 1.3.2 companion-colour run are in
  `verify/colors/` (Ember home, Phosphor home, final Ember home, build checks).
- Verified screenshots from the 1.8.0 voice run are in `verify/voice/`
  (harness bridge states, real-page listening/answer/timer/denial, logcat).

## Layout

    AndroidManifest.xml        manifest (package com.squid.inkwell, singleTop activity, RECORD_AUDIO, <queries>)
    src/com/squid/inkwell/MainActivity.java   everything: WebView, connect screen, error overlay, voice bridge
    res/                       app icon (mipmaps), app_name, AppTheme
    build.py / build.cmd       SDK build script (--release for the signed release APK)
    keystore/                  release keystore + README (jks git-ignored)
    dist/inkwell-1.16.1.apk     signed release APK (git-ignored build output)
    verify/ship/               on-device verification evidence for 1.2.0
    verify/pet/                on-device verification evidence for 1.3.0 (Companions)
    verify/voice/              on-device verification evidence for 1.8.0 (native voice bridge)