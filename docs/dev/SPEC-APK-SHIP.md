# Inkwell APK — shareable build v1.2.0 (first-run setup, release signing)

The APK is going on GitHub Releases for friends: it must not assume Squid's LAN address and must be a properly
versioned build. Context: `SPEC-APK.md` (original contract); toolchain: JDK 21 `C:/Users/Rubixcube/tools/jdk21`,
Android SDK `C:/Users/Rubixcube/Android/Sdk` (platforms/android-35, build-tools/35.0.0); build with
`python build.py` in `C:/Users/Rubixcube/repos/inkwell-apk`; device serial `R52Y303RX0P` (2304×1440 landscape,
CSS viewport 1316×823, system font_scale 1.3 — keep `setTextZoom(100)`).

Work only in `C:/Users/Rubixcube/repos/inkwell-apk` (plus adb). Do not touch `C:/Users/Rubixcube/repos/inkwell`
or its :8787 server. No device settings changes.

## 1. First-run "Connect to Inkwell" screen (native, replaces the hard-coded default)

- Remove the current default URL `http://192.168.1.14:8787/`. If SharedPreferences `inkwell`/`url` is empty/missing
  at launch → show a **native connect screen** (same dark visual language + helpers as the existing "Can't reach
  Inkwell" error overlay; reuse them and the overlay ScrollView so the keyboard never hides the button):
  - Title: `Connect to Inkwell`
  - Body: `Enter the address of the Inkwell desktop app. It is shown in the Inkwell window on your PC.`
  - `EditText` `Dashboard URL` (inputType textUri, hint `http://192.168.1.20:8787`, prefilled empty, selectable)
  - Primary button `Connect` (min 48dp) + secondary text button `Quit` (finishActivity)
  - Helper line (12–13sp dim): `Same Wi-Fi as your PC.  USB: adb reverse tcp:8787 tcp:8787  then use http://127.0.0.1:8787`
- On Connect: trim input; if it has no scheme, prefix `http://`; validate it parses as http(s) with a host (else
  inline error `That doesn't look like a web address`); strip trailing slash; save to prefs; hide overlay; load it.
  Load failure → the existing error overlay (editable URL + Save & Retry / Reload), which must keep working.
- Saved URL present → load directly as today (no connect screen).
- `am start … --es url <url>` deep-link override keeps working (saves the URL). Add a second extra `--ez reset true`
  that clears the saved URL and shows the connect screen (for testing).
- Optional nicety if trivial: in the error overlay add a `Change address` label on the URL field (it already errors
  into that screen).

## 2. Version + release signing

- versionName `1.2.0`, versionCode `2`, label **Inkwell**, package stays `com.squid.inkwell`, `setTextZoom(100)` kept.
- Keystore: create `keystore/inkwell-release.jks` (keytool: RSA 2048, validity 10000, alias `inkwell`,
  storepass + keypass `inkwell`, dname `CN=Inkwell`), and `keystore/README.md` with the passwords and the note
  that the keystore is NOT committed to the public repo (keep it locally for future updates; git-ignored).
- `build.py`: add `--release` → signs with that keystore (`apksigner sign --v2-signing-enabled true
  --v3-signing-enabled true`), output `dist/inkwell-1.2.0.apk`; without the flag keep the debug build as today.
  Print size + sha256.

## 3. Verify on the tablet (real adb, screenshots you actually inspect)

1. `adb install -r dist/inkwell-1.2.0.apk`; `adb shell pm clear com.squid.inkwell` (simulate fresh install);
   `am start -n com.squid.inkwell/.MainActivity` → wait 3 s → screenshot → confirm the **Connect to Inkwell**
   screen is shown (no auto-load attempt of an old URL); save `verify/ship/connect.png`.
2. Tap the URL field, `adb shell input text 'http://192.168.1.14:8787/'` (escape as needed), hide keyboard if it
   covers the button (BACK), tap **Connect** → wait ~10 s → screenshot `verify/ship/dashboard.png` → the
   dashboard loads (ember theme, Home) fullscreen, no Chrome bar.
3. Bad URL path: `am start -n com.squid.inkwell/.MainActivity --ez reset true --es url http://192.168.1.14:1/` →
   error overlay with editable URL appears (`verify/ship/error-overlay.png`) → restore with
   `--es url http://192.168.1.14:8787/` → dashboard loads again.
4. `apksigner verify --verbose dist/inkwell-1.2.0.apk` → Verifies, v2/v3 true, 1 signer; `aapt2 dump badging` →
   versionName 1.2.0 / versionCode 2.
5. `adb logcat -d -t 400 | grep -E "FATAL|AndroidRuntime"` → none from com.squid.inkwell.
6. Leave the tablet on the Inkwell dashboard (Home) — Squid is using it.
7. Rewrite `README.md` for the APK: what it is, build steps (toolchain paths), `--release` signing, first-run
   flow, URL change paths, adb testing extras, tablet quirks (font scale → textZoom 100; force-stop before
   relaunch to pick up new web assets).
8. Report last: files changed, commands + real output, screenshot findings, unverified list.
