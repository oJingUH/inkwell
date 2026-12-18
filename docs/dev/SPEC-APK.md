# Inkwell APK — Android WebView wrapper for the tablet

Deliver an installable Android app **Inkwell** on the Galaxy Tab S10 FE (serial `R52Y303RX0P`, connected over
USB via adb) that opens the Inkwell dashboard fullscreen in a WebView with the Inky app icon. No offline bundling:
the app is a client for the dashboard server on PHYXEON — default URL `http://192.168.1.14:8787/` (Wi-Fi LAN,
verified reachable from the tablet with real HTTP 200), with `http://127.0.0.1:8787/` as the USB/adb-reverse
alternative. The URL is editable in-app.

Project folder: `C:/Users/Rubixcube/repos/inkwell-apk` (new). The dashboard itself is at
`C:/Users/Rubixcube/repos/inkwell` — read-only for you (you may copy `public/icons/icon-512.png` and
`icon-192.png` for launcher icons; do not modify anything there). Do not touch `C:/Users/Rubixcube/repos/inkwell/public/assets`
or the running server on port 8787.

## Toolchain (this Windows box has NO Android Studio, NO JDK, NO Gradle, NO SDK — set it up locally)

Install a private toolchain under `C:/Users/Rubixcube/` (no admin, no winget, just curl + unzip):

- JDK 21 (Adoptium Temurin zip, ~190 MB):
  `curl -L -o jdk21.zip "https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/hotspot/normal/eclipse"`
  → unzip to `C:/Users/Rubixcube/tools/jdk21/` (the zip has a `jdk-21.0.x+y/` folder inside; find `bin/javac.exe`).
- Android command-line tools (153 MB, URL verified reachable):
  `https://dl.google.com/android/repository/commandlinetools-win-11076708_latest.zip`
  → `C:/Users/Rubixcube/Android/Sdk/cmdline-tools/latest/` (zip root is `cmdline-tools/`; it must end up as
  `cmdline-tools/latest/bin/sdkmanager.bat`).
- Then with the JDK on PATH for the call:
  `sdkmanager.bat --sdk_root=C:/Users/Rubixcube/Android/Sdk "platforms;android-35" "build-tools;35.0.0"` (or 34/34.0.0)
  and accept licences non-interactively (`yes | sdkmanager.bat --licenses --sdk_root=...` or `--licenses` with stdin
  fed `y`s). You only need: `platforms/android-XX/android.jar` and `build-tools/XX/aapt2.exe`, `d8.bat`(or d8.jar),
  `zipalign.exe`, `apksigner.bat`.

**No Gradle.** Build directly with the SDK tools — deterministic and avoids wrapper/maven downloads. A script
(`build.py` using Python 3.14 with subprocess, or `build.cmd`) in the repo does:
1. `aapt2 compile --dir res -o compiled.zip` (or per-file `.flat` outputs)
2. `aapt2 link -o base.apk -I <android.jar> --manifest AndroidManifest.xml --min-sdk-version 26
   --target-sdk-version 34 --version-code 1 --version-name 1.0 --java gen compiled.zip`
3. `javac -source 8 -target 8 -bootclasspath <android.jar> -d classes gen/.../R.java src/.../*.java`
   (add `-Xlint:-options` to silence the bootclasspath warning)
4. `d8 --release --lib <android.jar> --min-api 26 --output dex/ classes/**/*.class` → `dex/classes.dex`
5. add `classes.dex` at the APK root (Python `zipfile` append works; `zip` CLI may not exist)
6. `zipalign -f 4 unsigned.apk aligned.apk`
7. `keytool -genkeypair -keystore debug.keystore -alias inkwell -keyalg RSA -keysize 2048 -validity 10000
   -storepass android -keypass android -dname "CN=Inkwell"` (once), then
   `apksigner sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android --out inkwell.apk aligned.apk`

Output: `C:/Users/Rubixcube/repos/inkwell-apk/inkwell.apk`.

## App spec

- Package `com.squid.inkwell`, label **Inkwell**, versionName 1.0, versionCode 1, `minSdk 26`, `targetSdk 34`.
- `AndroidManifest.xml`: `<uses-permission android:name="android.permission.INTERNET"/>`;
  `<application android:usesCleartextTraffic="true" android:label="@string/app_name" android:icon="@mipmap/ic_launcher"
  android:roundIcon="@mipmap/ic_launcher" android:theme="@style/AppTheme">`; single exported LAUNCHER activity
  `.MainActivity` with `android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|smallestScreenSize|uiMode"`
  so rotation never reloads the WebView. `res/values/styles.xml`: `AppTheme` parent `android:Theme.Material.NoActionBar`
  with `windowBackground` `#15110F`, `android:windowFullscreen` true.
- Icons: generate `res/mipmap-mdpi|hdpi|xhdpi|xxhdpi|xxxhdpi/ic_launcher.png` (48/72/96/144/192 px) from
  `repos/inkwell/public/icons/icon-512.png` with Pillow (installed: PIL 13), LANCZOS downscale.
- `MainActivity.java` (one file, Java, no third-party libs, UI built in code — no layout XML needed):
  - WebView fills the window; `setBackgroundColor(0xFF15110F)`; settings: `setJavaScriptEnabled(true)`,
    `setDomStorageEnabled(true)`, `setSupportZoom(false)`, `setBuiltInZoomControls(false)`,
    `setDisplayZoomControls(false)`, `setMediaPlaybackRequiresUserGesture(true)`,
    `setCacheMode(LOAD_DEFAULT)`; append `" InkwellApp/1.0"` to the default user agent.
  - URL store: `SharedPreferences("inkwell")` key `"url"`, default `http://192.168.1.14:8787/`.
    If the launch intent carries a string extra `url`, save it first (deep-link style override for testing).
  - Immersive fullscreen: `WindowCompat`-free (no androidx!) — use `WindowInsetsController`/`setDecorFitsSystemWindows(false)`
    + hide system bars with `BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE`, re-apply in `onWindowFocusChanged`; cutout mode
    short edges. `FLAG_KEEP_SCREEN_ON`. Landscape + portrait both fine.
  - Back button (`OnBackPressedCallback`-free: override `onBackPressed()`): if `webView.canGoBack()` go back,
    else `moveTaskToBack(true)`.
  - Error handling: `WebViewClient` with `onReceivedError` (main frame) and `onReceivedHttpError` (main frame,
    status >= 400) → show a **native error overlay** (built in code, on top of the WebView): dark `#15110F`
    background, cream `#F7ECE2` text, title "Can't reach Inkwell", the failing URL, an `EditText` prefilled with
    the current URL (selectable, `inputType=textUri`, hint `http://192.168.1.14:8787/`), and two buttons with
    min 48dp height: **Save & Retry** (persist new URL + load it, hide overlay) and **Reload** (just reload).
    Also show the overlay briefly on load if the page fails to finish within 20 s (optional; `onPageFinished` hides it).
  - Also accept `onReceivedSslError` default (no bypass needed; server is http).
- `README.md` in `inkwell-apk/`: what it is, the default URL + how to change it (error screen → edit URL → Save & Retry),
  how to rebuild (`build.py`/`build.cmd`), where the toolchain lives, how it connects (Wi-Fi `192.168.1.14:8787`
  or USB `adb reverse` + `127.0.0.1:8787`), signing note (debug keystore, sideload only).

## Install + verify on the tablet (do this yourself; it is plugged in)

ADB: `C:/Users/Rubixcube/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe`
(serial `R52Y303RX0P`). Allowed: `adb install -r inkwell.apk`, `adb shell am start -n com.squid.inkwell/.MainActivity`
(optionally `--es url <url>`), `adb exec-out screencap -p > shot.png` (+ look at it), `adb logcat -d -t 200`,
`adb shell input tap/keyevent` for taps inside the app, and returning to the desk panel afterwards with
`adb shell am start -n net.oxog.phonebox.deskpanel/.MainActivity`. Do NOT change any device setting, do not
uninstall anything, do not reopen Chrome.

Acceptance:
1. `inkwell.apk` exists, `apksigner verify --verbose inkwell.apk` says verified.
2. `adb install -r inkwell.apk` → Success.
3. Launch → screenshot after ~8 s shows the Inkwell dashboard (INKWELL wordmark, clock, weather, fleet, six-tab
   bar incl. Hermes) filling the tablet screen — **take the screenshot and actually look at it** (vision or your
   own OCR/inspection) to confirm it's the dashboard and not Chrome/Chrome-error page; confirm no status bar /
   nav bar over the app and that the Inky mascot is visible.
4. `adb logcat -d -t 300 | grep -E "AndroidRuntime|FATAL"` shows no crash from com.squid.inkwell.
5. Error overlay path: `am start -n com.squid.inkwell/.MainActivity --es url http://192.168.1.14:1/` → within a
   few seconds the native error overlay appears (screenshot it); then restore the real URL with
   `am start -n com.squid.inkwell/.MainActivity --es url http://192.168.1.14:8787/` (or the safe path
   `http://192.168.1.14:8787/` — the 192.168.1.14:1 should refuse quickly) and confirm the dashboard loads again.
6. End by returning the tablet to the PhoneBox desk panel; leave Inkwell installed.
7. Report: files created, toolchain paths, every command + real output, the screenshot inspection result, and
   an honest "could not verify" list.
