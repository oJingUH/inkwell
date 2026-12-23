package com.squid.inkwell;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.JavascriptInterface;
import android.webkit.SslErrorHandler;
import android.webkit.WebBackForwardList;
import android.webkit.WebHistoryItem;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.Locale;

import org.json.JSONObject;

public class MainActivity extends Activity {

    private static final String PREFS = "inkwell";
    private static final String KEY_URL = "url";
    private static final String APP_VERSION = "1.16.1";
    private static final String HINT_URL = "http://192.168.1.20:8787";
    private static final int BG = 0xFF15110F;
    private static final int CREAM = 0xFFF7ECE2;
    private static final int MUTED = 0xFFB8A99E;
    private static final int DIM = 0xFF8A7B70;
    private static final int FIELD_BG = 0xFF241D19;
    private static final int ACCENT = 0xFF8C4A2F;
    private static final int SECONDARY = 0xFF2E2622;
    private static final int ERROR_TEXT = 0xFFE8895F;
    private static final long TIMEOUT_MS = 20000L;

    private WebView webView;
    private FrameLayout root;

    // "Can't reach Inkwell" error overlay
    private ScrollView overlay;
    private TextView failingUrlView;
    private EditText urlInput;
    private TextView errorInline;

    // First-run "Connect to Inkwell" overlay
    private ScrollView connectOverlay;
    private EditText connectInput;
    private TextView connectInline;

    private SharedPreferences prefs;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private VoiceBridge voiceBridge;
    private boolean voiceShutdown = false;
    private boolean errorShown = false;
    private boolean connectShown = false;
    private String currentUrl = "";

    // Floating "← Inkwell" pill: shown when the WebView leaves the Inkwell
    // dashboard origin (e.g. "Open Hermes dashboard" / Tailscale OAuth).
    private TextView inkwellPill;
    private boolean pillVisible = false;
    private boolean onExternalOrigin = false;
    private boolean pendingHistoryClear = false;

    // IME state tracked from the WebView's window insets (edge-to-edge window:
    // the IME is drawn over the content unless we shrink the WebView ourselves).
    private int lastImeBottom = 0;
    private long imeHiddenAt = 0L;

    private final Runnable timeoutRunnable = new Runnable() {
        @Override
        public void run() {
            if (!isFinishing() && !connectShown && !currentUrl.isEmpty()) {
                showError(currentUrl, "Timed out waiting for the page");
            }
        }
    };

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE);

        // Launch extras: --ez reset true clears the saved URL (shows the connect
        // screen unless --es url is also given); --es url <url> saves the URL.
        Intent intent = getIntent();
        boolean reset = intent != null && intent.getBooleanExtra("reset", false);
        if (reset) {
            prefs.edit().remove(KEY_URL).apply();
        }
        if (intent != null && intent.hasExtra("url")) {
            String overrideRaw = intent.getStringExtra("url");
            if (overrideRaw != null && !overrideRaw.trim().isEmpty()) {
                String norm = normalizeUrl(overrideRaw);
                String overrideUrl = norm != null ? norm : overrideRaw.trim();
                prefs.edit().putString(KEY_URL, overrideUrl).apply();
                currentUrl = overrideUrl;
            }
        }
        if (currentUrl.isEmpty()) {
            String saved = prefs.getString(KEY_URL, "");
            if (saved != null && !saved.trim().isEmpty()) {
                currentUrl = saved.trim();
            }
        }
        boolean hasSavedUrl = !currentUrl.isEmpty();

        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        applyImmersive();

        root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        root.setLayoutParams(new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        webView = new WebView(this);
        webView.setLayoutParams(new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        webView.setBackgroundColor(BG);

        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setSupportZoom(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setMediaPlaybackRequiresUserGesture(true);
        ws.setCacheMode(WebSettings.LOAD_DEFAULT);
        ws.setUserAgentString(ws.getUserAgentString() + " InkwellApp/" + APP_VERSION);
        // Text size follows Android's system font scale (Settings -> Accessibility -> Font size):
        // no setTextZoom() pin here. The dashboard CSS is the scaling layer (card headers, rail
        // header, clock card, weather stats, glance rows and the tab bar wrap instead of clipping).

        applyWebViewImeInsets();

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (request != null && request.isForMainFrame() && request.getUrl() != null) {
                    evaluatePill(request.getUrl().toString());
                }
                return super.shouldOverrideUrlLoading(view, request);
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                super.onPageStarted(view, url, favicon);
                handler.removeCallbacks(timeoutRunnable);
                handler.postDelayed(timeoutRunnable, TIMEOUT_MS);
                evaluatePill(url);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                handler.removeCallbacks(timeoutRunnable);
                if (pendingHistoryClear && !currentUrl.isEmpty() && !isExternal(url)) {
                    pendingHistoryClear = false;
                    if (view != null) {
                        view.clearHistory();
                    }
                }
                if (!errorShown && !connectShown) {
                    hideError();
                }
                evaluatePill(url);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request != null && request.isForMainFrame()) {
                    handler.removeCallbacks(timeoutRunnable);
                    CharSequence desc = (error != null) ? error.getDescription() : null;
                    showError(request.getUrl() != null ? request.getUrl().toString() : currentUrl,
                            desc != null ? desc.toString() : "Connection failed");
                }
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                super.onReceivedHttpError(view, request, response);
                if (request != null && request.isForMainFrame() && response != null
                        && response.getStatusCode() >= 400) {
                    handler.removeCallbacks(timeoutRunnable);
                    showError(request.getUrl() != null ? request.getUrl().toString() : currentUrl,
                            "HTTP " + response.getStatusCode());
                }
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                showError(error != null && error.getUrl() != null ? error.getUrl() : currentUrl,
                        "SSL error");
            }
        });

        // Native voice bridge for the Ask Inky bar. Must be installed on the
        // same WebView instance before any loadUrl, so the page sees
        // window.inkwellVoice from its very first script.
        voiceBridge = new VoiceBridge();
        webView.addJavascriptInterface(voiceBridge, "inkwellVoice");

        buildConnectOverlay();
        connectOverlay.setVisibility(View.GONE);
        buildErrorOverlay();
        overlay.setVisibility(View.GONE);
        buildInkwellPill();

        root.addView(webView);
        root.addView(inkwellPill);
        root.addView(connectOverlay);
        root.addView(overlay);
        setContentView(root);
        applyImmersive();

        if (hasSavedUrl) {
            webView.loadUrl(currentUrl);
        } else {
            showConnect();
        }
    }

    private float dp(float v) {
        return v * getResources().getDisplayMetrics().density;
    }

    /**
     * Edge-to-edge window (setDecorFitsSystemWindows(false)) means the soft
     * keyboard overlays the WebView instead of resizing it. Pad the WebView by
     * the IME height so its viewport (CSS 100dvh) shrinks to sit above the
     * keyboard and focused inputs/tab bar stay reachable.
     */
    private void applyWebViewImeInsets() {
        if (webView == null) {
            return;
        }
        webView.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                int ime;
                if (Build.VERSION.SDK_INT >= 30) {
                    ime = insets.getInsets(WindowInsets.Type.ime()).bottom;
                } else {
                    ime = insets.getSystemWindowInsetBottom();
                }
                onImeInsetChanged(ime);
                // Shrink the WebView itself (bottom margin) so its measured
                // height — and therefore the CSS 100dvh viewport — reflows
                // above the keyboard. Padding alone does not resize the viewport.
                ViewGroup.LayoutParams rawLp = v.getLayoutParams();
                if (rawLp instanceof ViewGroup.MarginLayoutParams) {
                    ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) rawLp;
                    if (lp.bottomMargin != ime) {
                        lp.bottomMargin = ime;
                        v.setLayoutParams(lp);
                    }
                }
                return insets;
            }
        });
    }

    private void onImeInsetChanged(int ime) {
        if (ime == lastImeBottom) {
            return;
        }
        android.util.Log.i("Inkwell", "ime inset " + lastImeBottom + " -> " + ime);
        if (ime > 0) {
            lastImeBottom = ime;
            imeHiddenAt = 0L;
            // The WebView viewport just shrank under the keyboard; tell the page
            // to bring the focused field (textarea / input) into view above it.
            handler.removeCallbacks(revealFocusedField);
            handler.postDelayed(revealFocusedField, 100);
            handler.postDelayed(revealFocusedField, 350);
        } else if (lastImeBottom > 0) {
            lastImeBottom = 0;
            imeHiddenAt = SystemClock.uptimeMillis();
            handler.removeCallbacks(revealFocusedField);
        }
    }

    private final Runnable revealFocusedField = new Runnable() {
        @Override
        public void run() {
            WebView wv = webView;
            if (wv == null || lastImeBottom <= 0) {
                return;
            }
            try {
                wv.evaluateJavascript("(function(){var e=document.activeElement;"
                        + "if(e&&e!==document.body&&e.scrollIntoView){"
                        + "e.scrollIntoView({block:'center',inline:'nearest'});}})()", null);
            } catch (Exception e) { /* ignore */ }
        }
    };

    /** True while the soft keyboard is up (or was just dismissed, within the same key event). */
    private boolean isImeOpen() {
        if (lastImeBottom > 0) {
            return true;
        }
        return imeHiddenAt > 0 && SystemClock.uptimeMillis() - imeHiddenAt < 300;
    }

    // ---- URL handling -------------------------------------------------------

    /**
     * Normalises user input into a loadable URL: trims, prefixes http:// when
     * no scheme is present, strips trailing slashes, and requires an http(s)
     * URL with a host. Returns null when the input is not a web address.
     */
    private static String normalizeUrl(String raw) {
        String s = raw == null ? "" : raw.trim();
        if (s.isEmpty()) {
            return null;
        }
        for (int i = 0; i < s.length(); i++) {
            if (Character.isWhitespace(s.charAt(i))) {
                return null;
            }
        }
        if (!s.contains("://")) {
            s = "http://" + s;
        }
        while (s.endsWith("/")) {
            s = s.substring(0, s.length() - 1);
        }
        Uri uri;
        try {
            uri = Uri.parse(s);
        } catch (Exception e) {
            return null;
        }
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null || host.isEmpty()) {
            return null;
        }
        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("http") && !scheme.equals("https")) {
            return null;
        }
        return s;
    }

    // ---- Floating "← Inkwell" pill ------------------------------------------

    /** Origin = scheme + host + effective port, lowercased; null for non-http(s). */
    private static String originOf(String url) {
        if (url == null) {
            return null;
        }
        Uri uri;
        try {
            uri = Uri.parse(url);
        } catch (Exception e) {
            return null;
        }
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null || host.isEmpty()) {
            return null;
        }
        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("http") && !scheme.equals("https")) {
            return null;
        }
        int port = uri.getPort();
        if (port <= 0) {
            port = scheme.equals("https") ? 443 : 80;
        }
        return scheme + "://" + host.toLowerCase(Locale.ROOT) + ":" + port;
    }

    /** True when url is http(s) and lives on a different origin than the Inkwell dashboard. */
    private boolean isExternal(String url) {
        String ink = originOf(currentUrl);
        String cur = originOf(url);
        if (ink == null || cur == null) {
            return false;
        }
        return !ink.equals(cur);
    }

    private void hidePill() {
        if (inkwellPill != null) {
            inkwellPill.setVisibility(View.GONE);
        }
        pillVisible = false;
        onExternalOrigin = false;
    }

    /**
     * Shows the pill only when the main frame is off the Inkwell origin and no
     * connect/error overlay is up. Logs host only (no paths or query strings).
     */
    private void evaluatePill(String url) {
        boolean show = false;
        String host = "";
        if (!connectShown && !errorShown && !currentUrl.isEmpty() && url != null) {
            try {
                Uri u = Uri.parse(url);
                if (u != null && u.getHost() != null) {
                    host = u.getHost();
                }
            } catch (Exception e) {
                host = "";
            }
            show = isExternal(url);
        }
        onExternalOrigin = show;
        boolean changed = show != pillVisible;
        pillVisible = show;
        if (inkwellPill != null) {
            inkwellPill.setVisibility(show ? View.VISIBLE : View.GONE);
        }
        if (changed) {
            android.util.Log.i("Inkwell", "external nav " + host + " pill=" + (show ? "1" : "0"));
        }
    }

    private void buildInkwellPill() {
        // Compact 48 dp icon chip (Android minimum touch target): leaves the
        // external page's own title/header visible instead of covering it.
        TextView pill = new TextView(this);
        pill.setText("←");
        pill.setContentDescription("Back to Inkwell");
        pill.setTextColor(CREAM);
        pill.setTextSize(20f);
        pill.setTypeface(null, Typeface.BOLD);
        pill.setGravity(Gravity.CENTER);
        pill.setSingleLine(true);
        pill.setIncludeFontPadding(false);
        pill.setPadding(0, 0, 0, 0);
        pill.setMinHeight((int) dp(48));
        pill.setMinWidth((int) dp(48));
        pill.setWidth((int) dp(48));
        pill.setHeight((int) dp(48));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xE61B1512);
        bg.setCornerRadius(dp(24));
        bg.setStroke(Math.max(1, (int) dp(1)), 0x33F7ECE2);
        pill.setBackground(bg);
        pill.setElevation(dp(6));
        pill.setClickable(true);
        pill.setFocusable(true);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                (int) dp(48), (int) dp(48));
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.leftMargin = (int) dp(12);
        lp.topMargin = (int) dp(12);
        pill.setLayoutParams(lp);
        pill.setVisibility(View.GONE);
        pill.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (webView == null || currentUrl.isEmpty()) {
                    hidePill();
                    return;
                }
                // Returning home: drop the external page from the back stack so
                // a later system back does not re-enter the Hermes dashboard.
                pendingHistoryClear = true;
                hidePill();
                webView.loadUrl(currentUrl);
            }
        });
        inkwellPill = pill;
    }

    private void hideKeyboard() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        View focused = getCurrentFocus();
        if (imm != null && focused != null) {
            imm.hideSoftInputFromWindow(focused.getWindowToken(), 0);
        } else if (imm != null && urlInput != null) {
            imm.hideSoftInputFromWindow(urlInput.getWindowToken(), 0);
        }
    }

    // ---- Shared UI builders (same dark visual language for both overlays) ---

    private ScrollView newOverlayScroll() {
        ScrollView sv = new ScrollView(this);
        sv.setBackgroundColor(BG);
        sv.setFillViewport(true);
        sv.setClickable(true);
        sv.setFocusable(true);
        sv.setFocusableInTouchMode(true);
        // Both overlays start GONE; while hidden, their EditTexts must never be
        // reachable by focus search / fullScroll(FOCUS_DOWN) — a hidden EditText
        // grabbing focus takes the IME away from the WebView. show*() restores
        // FOCUS_BEFORE_DESCENDANTS.
        sv.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        sv.setLayoutParams(new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        sv.setElevation(dp(8));
        return sv;
    }

    private LinearLayout newOverlayContent(ScrollView parent) {
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setBackgroundColor(BG);
        content.setGravity(Gravity.CENTER);
        content.setPadding((int) dp(32), (int) dp(24), (int) dp(32), (int) dp(24));
        content.setLayoutParams(new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT, ScrollView.LayoutParams.WRAP_CONTENT));
        return content;
    }

    private TextView newTitle(String text) {
        TextView title = new TextView(this);
        title.setText(text);
        title.setTextColor(CREAM);
        title.setTextSize(26f);
        title.setGravity(Gravity.CENTER_HORIZONTAL);
        title.setTypeface(null, Typeface.BOLD);
        return title;
    }

    private TextView newSubtitle(String text) {
        TextView subtitle = new TextView(this);
        subtitle.setText(text);
        subtitle.setTextColor(MUTED);
        subtitle.setTextSize(15f);
        subtitle.setGravity(Gravity.CENTER_HORIZONTAL);
        return subtitle;
    }

    private EditText newUrlInput(String hint) {
        EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setHint(hint);
        input.setHintTextColor(0xFF6B5D54);
        input.setTextColor(CREAM);
        input.setTextSize(17f);
        input.setSingleLine(true);
        input.setSelectAllOnFocus(false);
        input.setTextIsSelectable(true);
        input.setImeOptions(EditorInfo.IME_ACTION_GO);
        input.setPadding((int) dp(12), (int) dp(12), (int) dp(12), (int) dp(12));
        input.setBackground(new ColorDrawable(FIELD_BG));
        return input;
    }

    private Button newPrimaryButton(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(CREAM);
        b.setBackground(new ColorDrawable(ACCENT));
        b.setAllCaps(false);
        b.setTextSize(16f);
        b.setMinHeight((int) dp(48));
        b.setMinimumHeight((int) dp(48));
        return b;
    }

    private Button newSecondaryButton(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(CREAM);
        b.setBackground(new ColorDrawable(SECONDARY));
        b.setAllCaps(false);
        b.setTextSize(16f);
        b.setMinHeight((int) dp(48));
        b.setMinimumHeight((int) dp(48));
        return b;
    }

    private TextView newInlineError() {
        TextView tv = new TextView(this);
        tv.setTextColor(ERROR_TEXT);
        tv.setTextSize(13f);
        tv.setVisibility(View.GONE);
        return tv;
    }

    private LinearLayout newForm(int widthDp) {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams formLp = new LinearLayout.LayoutParams(
                (int) dp(widthDp), LinearLayout.LayoutParams.WRAP_CONTENT);
        formLp.gravity = Gravity.CENTER_HORIZONTAL;
        form.setLayoutParams(formLp);
        return form;
    }

    // ---- First-run connect screen -------------------------------------------

    private void buildConnectOverlay() {
        connectOverlay = newOverlayScroll();
        LinearLayout content = newOverlayContent(connectOverlay);

        content.addView(newTitle("Connect to Inkwell"));

        TextView subtitle = newSubtitle(
                "Enter the address of the Inkwell desktop app. It is shown in the Inkwell window on your PC.");
        LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(
                (int) dp(420), LinearLayout.LayoutParams.WRAP_CONTENT);
        subLp.gravity = Gravity.CENTER_HORIZONTAL;
        subLp.topMargin = (int) dp(10);
        subLp.bottomMargin = (int) dp(18);
        content.addView(subtitle, subLp);

        LinearLayout form = newForm(420);

        TextView editLabel = new TextView(this);
        editLabel.setText("Dashboard URL");
        editLabel.setTextColor(MUTED);
        editLabel.setTextSize(13f);
        form.addView(editLabel, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        connectInput = newUrlInput(HINT_URL);
        connectInput.setText("");
        connectInput.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override
            public boolean onEditorAction(TextView v, int actionId, android.view.KeyEvent event) {
                if (actionId == EditorInfo.IME_ACTION_GO) {
                    submitConnect();
                    return true;
                }
                return false;
            }
        });
        LinearLayout.LayoutParams inputLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        inputLp.topMargin = (int) dp(6);
        inputLp.bottomMargin = (int) dp(6);
        form.addView(connectInput, inputLp);

        connectInline = newInlineError();
        LinearLayout.LayoutParams errLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        errLp.bottomMargin = (int) dp(10);
        form.addView(connectInline, errLp);

        Button connect = newPrimaryButton("Connect");
        LinearLayout.LayoutParams connectLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, (int) dp(52));
        connectLp.topMargin = (int) dp(6);
        connect.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                submitConnect();
            }
        });
        form.addView(connect, connectLp);

        Button quit = newSecondaryButton("Quit");
        // Secondary text button: flat, no fill.
        quit.setBackground(new ColorDrawable(0x00000000));
        quit.setTextColor(MUTED);
        LinearLayout.LayoutParams quitLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        quitLp.topMargin = (int) dp(6);
        quit.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                hideKeyboard();
                finish();
            }
        });
        form.addView(quit, quitLp);

        content.addView(form);

        TextView helper = new TextView(this);
        helper.setText("Same Wi-Fi as your PC. USB: run adb reverse tcp:8787 tcp:8787, then use http://127.0.0.1:8787");
        helper.setTextColor(DIM);
        helper.setTextSize(12f);
        helper.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams helperLp = new LinearLayout.LayoutParams(
                (int) dp(420), LinearLayout.LayoutParams.WRAP_CONTENT);
        helperLp.gravity = Gravity.CENTER_HORIZONTAL;
        helperLp.topMargin = (int) dp(18);
        content.addView(helper, helperLp);

        connectOverlay.addView(content);

        // The window is edge-to-edge (setDecorFitsSystemWindows(false)), so the IME
        // is drawn over the content instead of resizing it. Pad the scroll content by
        // the IME height and scroll down while it is visible so Connect is never
        // hidden behind the keyboard.
        if (Build.VERSION.SDK_INT >= 30) {
            final int basePadBottom = content.getPaddingBottom();
            connectOverlay.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                @Override
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    int ime = insets.getInsets(WindowInsets.Type.ime()).bottom;
                    // ViewGroup.dispatchApplyWindowInsets has NO visibility check, so
                    // this listener also fires while the overlay is GONE. Running
                    // fullScroll(FOCUS_DOWN) on a hidden overlay focuses its EditText
                    // and steals the IME from the WebView ~150 ms after the keyboard
                    // opens for a WebView input. Only react while actually visible.
                    if (v.getVisibility() != View.VISIBLE) {
                        content.setPadding(content.getPaddingLeft(), content.getPaddingTop(),
                                content.getPaddingRight(), basePadBottom);
                        return insets;
                    }
                    content.setPadding(content.getPaddingLeft(), content.getPaddingTop(),
                            content.getPaddingRight(), basePadBottom + ime);
                    if (ime > 0) {
                        final ScrollView scroll = connectOverlay;
                        scroll.post(new Runnable() {
                            @Override
                            public void run() {
                                if (scroll.getVisibility() == View.VISIBLE) {
                                    scroll.fullScroll(View.FOCUS_DOWN);
                                }
                            }
                        });
                    }
                    return insets;
                }
            });
        }
    }

    private void submitConnect() {
        String norm = normalizeUrl(connectInput.getText().toString());
        if (norm == null) {
            connectInline.setText("That doesn't look like a web address");
            connectInline.setVisibility(View.VISIBLE);
            return;
        }
        connectInline.setVisibility(View.GONE);
        hideKeyboard();
        connectInput.clearFocus();
        currentUrl = norm;
        prefs.edit().putString(KEY_URL, norm).apply();
        errorShown = false;
        hideError();
        hideConnect();
        webView.loadUrl(currentUrl);
    }

    private void showConnect() {
        connectShown = true;
        errorShown = false;
        handler.removeCallbacks(timeoutRunnable);
        currentUrl = "";
        if (overlay != null) {
            overlay.setVisibility(View.GONE);
        }
        if (connectInline != null) {
            connectInline.setVisibility(View.GONE);
        }
        if (connectInput != null) {
            connectInput.setText("");
            connectInput.clearFocus();
        }
        if (webView != null) {
            webView.stopLoading();
        }
        hideKeyboard();
        connectOverlay.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS);
        connectOverlay.setVisibility(View.VISIBLE);
        connectOverlay.bringToFront();
        connectOverlay.requestFocus();
        connectOverlay.requestApplyInsets();
        hidePill();
    }

    private void hideConnect() {
        connectShown = false;
        if (connectInput != null) {
            connectInput.clearFocus();
        }
        if (connectOverlay != null) {
            connectOverlay.clearFocus();
            connectOverlay.setVisibility(View.GONE);
            connectOverlay.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
            connectOverlay.requestApplyInsets();
        }
        if (webView != null) {
            webView.requestFocus();
            evaluatePill(webView.getUrl());
        }
    }

    // ---- "Can't reach Inkwell" error overlay --------------------------------

    private void buildErrorOverlay() {
        overlay = newOverlayScroll();
        LinearLayout overlayContent = newOverlayContent(overlay);

        overlayContent.addView(newTitle("Can't reach Inkwell"));

        TextView subtitle = newSubtitle(
                "The dashboard at this address did not respond. Check the URL or that the tablet is on the same Wi-Fi as your PC (or run adb reverse tcp:8787 tcp:8787 and use 127.0.0.1).");
        LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        subLp.topMargin = (int) dp(10);
        subLp.bottomMargin = (int) dp(18);
        overlayContent.addView(subtitle, subLp);

        failingUrlView = new TextView(this);
        failingUrlView.setTextColor(MUTED);
        failingUrlView.setTextSize(13f);
        failingUrlView.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams failLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        failLp.bottomMargin = (int) dp(14);
        overlayContent.addView(failingUrlView, failLp);

        LinearLayout form = newForm(420);

        LinearLayout labelRow = new LinearLayout(this);
        labelRow.setOrientation(LinearLayout.HORIZONTAL);
        labelRow.setGravity(Gravity.CENTER_VERTICAL);

        TextView editLabel = new TextView(this);
        editLabel.setText("Dashboard URL");
        editLabel.setTextColor(MUTED);
        editLabel.setTextSize(13f);
        labelRow.addView(editLabel, new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        TextView changeAddress = new TextView(this);
        changeAddress.setText("Change address");
        changeAddress.setTextColor(ERROR_TEXT);
        changeAddress.setTextSize(13f);
        changeAddress.setGravity(Gravity.END);
        labelRow.addView(changeAddress, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        form.addView(labelRow, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        urlInput = newUrlInput(HINT_URL);
        urlInput.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override
            public boolean onEditorAction(TextView v, int actionId, android.view.KeyEvent event) {
                if (actionId == EditorInfo.IME_ACTION_GO) {
                    submitErrorUrl();
                    return true;
                }
                return false;
            }
        });
        LinearLayout.LayoutParams inputLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        inputLp.topMargin = (int) dp(6);
        inputLp.bottomMargin = (int) dp(6);
        form.addView(urlInput, inputLp);

        errorInline = newInlineError();
        LinearLayout.LayoutParams errLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        errLp.bottomMargin = (int) dp(10);
        form.addView(errorInline, errLp);

        LinearLayout buttons = new LinearLayout(this);
        buttons.setOrientation(LinearLayout.HORIZONTAL);
        buttons.setGravity(Gravity.CENTER_HORIZONTAL);

        Button saveRetry = newPrimaryButton("Save & Retry");
        LinearLayout.LayoutParams b1 = new LinearLayout.LayoutParams(
                0, (int) dp(52), 1f);
        b1.rightMargin = (int) dp(8);
        saveRetry.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                submitErrorUrl();
            }
        });
        buttons.addView(saveRetry, b1);

        Button reload = newSecondaryButton("Reload");
        LinearLayout.LayoutParams b2 = new LinearLayout.LayoutParams(
                0, (int) dp(52), 1f);
        b2.leftMargin = (int) dp(8);
        reload.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                errorInline.setVisibility(View.GONE);
                errorShown = false;
                hideError();
                webView.reload();
            }
        });
        buttons.addView(reload, b2);

        form.addView(buttons, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        overlayContent.addView(form);
        overlay.addView(overlayContent);

        // Same IME-inset padding as the connect screen: the edge-to-edge window
        // draws the keyboard over the form, so pad the scroll content by the IME height.
        if (Build.VERSION.SDK_INT >= 30) {
            final int basePadBottom = overlayContent.getPaddingBottom();
            overlay.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                @Override
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    int ime = insets.getInsets(WindowInsets.Type.ime()).bottom;
                    // Insets are dispatched to GONE children too; ignore them while the
                    // overlay is hidden (fullScroll(FOCUS_DOWN) would focus urlInput and
                    // steal the IME from the WebView's field).
                    if (v.getVisibility() != View.VISIBLE) {
                        overlayContent.setPadding(overlayContent.getPaddingLeft(), overlayContent.getPaddingTop(),
                                overlayContent.getPaddingRight(), basePadBottom);
                        return insets;
                    }
                    overlayContent.setPadding(overlayContent.getPaddingLeft(), overlayContent.getPaddingTop(),
                            overlayContent.getPaddingRight(), basePadBottom + ime);
                    if (ime > 0) {
                        final ScrollView scroll = overlay;
                        scroll.post(new Runnable() {
                            @Override
                            public void run() {
                                if (scroll.getVisibility() == View.VISIBLE) {
                                    scroll.fullScroll(View.FOCUS_DOWN);
                                }
                            }
                        });
                    }
                    return insets;
                }
            });
        }
    }

    private void submitErrorUrl() {
        String norm = normalizeUrl(urlInput.getText().toString());
        if (norm == null) {
            errorInline.setText("That doesn't look like a web address");
            errorInline.setVisibility(View.VISIBLE);
            return;
        }
        errorInline.setVisibility(View.GONE);
        hideKeyboard();
        urlInput.clearFocus();
        currentUrl = norm;
        prefs.edit().putString(KEY_URL, norm).apply();
        errorShown = false;
        hideError();
        webView.loadUrl(currentUrl);
    }

    private void showError(String url, String detail) {
        errorShown = true;
        if (connectOverlay != null) {
            connectOverlay.setVisibility(View.GONE);
        }
        connectShown = false;
        if (errorInline != null) {
            errorInline.setVisibility(View.GONE);
        }
        failingUrlView.setText("URL: " + (url == null ? "" : url)
                + (detail != null && !detail.isEmpty() ? " (" + detail + ")" : ""));
        urlInput.setText(currentUrl);
        urlInput.setSelection(urlInput.getText().length());
        urlInput.clearFocus();
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm != null) {
            imm.hideSoftInputFromWindow(urlInput.getWindowToken(), 0);
        }
        overlay.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS);
        overlay.setVisibility(View.VISIBLE);
        overlay.bringToFront();
        overlay.requestFocus();
        overlay.requestApplyInsets();
        hidePill();
    }

    private void hideError() {
        errorShown = false;
        if (urlInput != null) {
            urlInput.clearFocus();
        }
        if (overlay != null) {
            overlay.clearFocus();
            overlay.setVisibility(View.GONE);
            overlay.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
            overlay.requestApplyInsets();
        }
        if (webView != null) {
            webView.requestFocus();
            evaluatePill(webView.getUrl());
        }
    }

    private void applyImmersive() {
        Window window = getWindow();
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false);
            // DecorView may not exist yet in onCreate; Samsung throws NPE from
            // PhoneWindow.getInsetsController() when mDecor is null.
            if (window.peekDecorView() == null) {
                return;
            }
            WindowInsetsController controller = window.getInsetsController();
            if (controller != null) {
                controller.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                controller.setSystemBarsBehavior(
                        WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            if (window.peekDecorView() == null) {
                return;
            }
            window.getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                            | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = window.getAttributes();
            lp.layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            window.setAttributes(lp);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            applyImmersive();
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent == null) {
            return;
        }
        boolean reset = intent.getBooleanExtra("reset", false);
        String extraUrl = intent.getStringExtra("url");
        android.util.Log.i("Inkwell", "onNewIntent reset=" + reset + " url=" + extraUrl);
        if (reset) {
            prefs.edit().remove(KEY_URL).apply();
            currentUrl = "";
            showConnect();
        }
        if (intent.hasExtra("url")) {
            String overrideRaw = intent.getStringExtra("url");
            if (overrideRaw != null && !overrideRaw.trim().isEmpty()) {
                String norm = normalizeUrl(overrideRaw);
                String overrideUrl = norm != null ? norm : overrideRaw.trim();
                currentUrl = overrideUrl;
                prefs.edit().putString(KEY_URL, overrideUrl).apply();
                errorShown = false;
                connectShown = false;
                hideError();
                hideConnect();
                webView.loadUrl(currentUrl);
            }
        }
        evaluatePill(webView != null ? webView.getUrl() : null);
    }

    @Override
    protected void onResume() {
        super.onResume();
        applyImmersive();
        if (webView != null) {
            webView.onResume();
            evaluatePill(webView.getUrl());
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        // A voice session never survives backgrounding: abort it while the
        // page is still alive so the web side gets error/cancelled + end.
        boolean awaitingPermission = voiceBridge != null && voiceBridge.isAwaitingPermission();
        if (voiceBridge != null) {
            voiceBridge.cancelForLifecycle();
        }
        // While our own RECORD_AUDIO dialog is on top, the activity pauses but
        // the app is not backgrounded. WebView.onPause() would flip
        // document.hidden, and the web side cancels a live voice session on
        // visibilitychange (SPEC-VOICE §B4) — killing the request before the
        // user can tap Allow. Skip the WebView pause for that one case; real
        // backgrounding still hides the page via window visibility.
        if (webView != null && !awaitingPermission) {
            webView.onPause();
        }
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(timeoutRunnable);
        // Silent teardown: no evaluateJavascript after onDestroy.
        voiceShutdown = true;
        if (voiceBridge != null) {
            voiceBridge.shutdown();
        }
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == VoiceBridge.REQ_VOICE && voiceBridge != null) {
            voiceBridge.onPermissionResult(permissions, grantResults);
        }
    }

    /** URL without its #fragment (the tab switches are same-document hash changes). */
    private static String documentUrl(String url) {
        if (url == null) {
            return "";
        }
        int hash = url.indexOf('#');
        return hash >= 0 ? url.substring(0, hash) : url;
    }

    @Override
    public void onBackPressed() {
        if (errorShown) {
            hideError();
            return;
        }
        if (connectShown) {
            moveTaskToBack(true);
            return;
        }
        // Keyboard is up: Back dismisses the keyboard only (never a tab change / exit).
        if (isImeOpen()) {
            hideKeyboard();
            if (webView != null) {
                webView.clearFocus();
            }
            return;
        }
        boolean external = onExternalOrigin;
        boolean wentBack = false;
        if (webView != null && webView.canGoBack()) {
            WebBackForwardList list = webView.copyBackForwardList();
            if (list != null && list.getCurrentIndex() > 0) {
                int idx = list.getCurrentIndex();
                WebHistoryItem cur = list.getItemAtIndex(idx);
                WebHistoryItem prev = list.getItemAtIndex(idx - 1);
                String curDoc = documentUrl(cur != null ? cur.getUrl() : null);
                String prevDoc = documentUrl(prev != null ? prev.getUrl() : null);
                if (prev != null && !prevDoc.equals(curDoc)) {
                    // Real document navigation behind us: normal back.
                    webView.goBack();
                    wentBack = true;
                } else {
                    // Only same-document (#hash) tab entries behind us — skip them
                    // to the previous different document, if any.
                    int target = idx - 2;
                    while (target >= 0) {
                        WebHistoryItem it = list.getItemAtIndex(target);
                        if (it != null && !documentUrl(it.getUrl()).equals(curDoc)) {
                            break;
                        }
                        target--;
                    }
                    if (target >= 0) {
                        webView.evaluateJavascript("history.go(-" + (idx - target) + ")", null);
                        wentBack = true;
                    }
                }
            }
        }
        if (wentBack) {
            return;
        }
        if (external && webView != null && !currentUrl.isEmpty()) {
            // Off the Inkwell origin with nothing to go back to: go home
            // instead of backgrounding the app.
            pendingHistoryClear = true;
            hidePill();
            webView.loadUrl(currentUrl);
        } else {
            moveTaskToBack(true);
        }
    }

    // ---- Native voice bridge (window.inkwellVoice / window.inkwellVoiceOn) ---
    //
    // Contract: docs/dev/SPEC-VOICE.md §A. @JavascriptInterface methods run on
    // the WebView JavaBridge thread, so every entry point hops to the main
    // handler before touching SpeechRecognizer or WebView.evaluateJavascript.

    private static final int VOICE_STOP_WATCHDOG_MS = 5000;

    private static final String VOICE_LOG_TAG = "Inkwell";

    private void logVoice(String line) {
        android.util.Log.i(VOICE_LOG_TAG, line);
    }

    /** Emits one event into the page: window.inkwellVoiceOn({...}). Main thread only. */
    private void emitVoice(String type, String text, String code) {
        WebView wv = webView;
        if (wv == null || voiceShutdown) {
            return;
        }
        try {
            JSONObject o = new JSONObject();
            o.put("type", type);
            if (text != null) {
                o.put("text", text);
            }
            if (code != null) {
                o.put("code", code);
            }
            String payload = o.toString();
            wv.evaluateJavascript(
                    "if (typeof window.inkwellVoiceOn === 'function') { window.inkwellVoiceOn("
                            + payload + "); }", null);
        } catch (Exception e) {
            logVoice("voice emit failed " + e.getClass().getSimpleName());
        }
    }

    /** Maps a SpeechRecognizer.ERROR_* code to the bridge error code (SPEC-VOICE §A3). */
    private static String voiceErrorCode(int error) {
        switch (error) {
            case SpeechRecognizer.ERROR_NETWORK:
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
            case SpeechRecognizer.ERROR_SERVER:
            case SpeechRecognizer.ERROR_SERVER_DISCONNECTED:
                return "network";
            case SpeechRecognizer.ERROR_AUDIO:
            case SpeechRecognizer.ERROR_CLIENT:
                return "audio";
            case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                return "no-speech";
            case SpeechRecognizer.ERROR_NO_MATCH:
                return "no-match";
            case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:
            case SpeechRecognizer.ERROR_TOO_MANY_REQUESTS:
                return "busy";
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                return "no-permission";
            case SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED:
            case SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE:
                return "unsupported";
            default:
                return "unknown";
        }
    }

    private final class VoiceBridge {
        static final int REQ_VOICE = 4101;

        private SpeechRecognizer recognizer;
        private boolean active;       // a session is in flight
        private boolean pendingStart; // waiting on the RECORD_AUDIO runtime dialog

        // After stop(): if no terminal callback arrives within 5 s, give up
        // with error/no-speech and tear the session down.
        private final Runnable stopWatchdog = new Runnable() {
            @Override
            public void run() {
                if (!active) {
                    return;
                }
                endWithError("no-speech", "watchdog");
            }
        };

        private final RecognitionListener listener = new RecognitionListener() {
            @Override
            public void onReadyForSpeech(Bundle params) { }

            @Override
            public void onBeginningOfSpeech() { }

            @Override
            public void onRmsChanged(float rmsdB) { }

            @Override
            public void onBufferReceived(byte[] buffer) { }

            @Override
            public void onEndOfSpeech() { }

            @Override
            public void onPartialResults(Bundle partialResults) {
                if (!active) {
                    return;
                }
                String text = firstResult(partialResults);
                if (text == null) {
                    return;
                }
                text = text.trim();
                if (text.isEmpty()) {
                    return;
                }
                logVoice("voice partial len=" + text.length());
                emitVoice("partial", text, null);
            }

            @Override
            public void onResults(Bundle results) {
                if (!active) {
                    return;
                }
                String text = firstResult(results);
                if (text == null || text.trim().isEmpty()) {
                    endWithError("no-match", "empty results");
                    return;
                }
                text = text.trim();
                cleanupRecognizer(false);
                logVoice("voice final len=" + text.length());
                emitVoice("final", text, null);
                emitVoice("end", null, null);
            }

            @Override
            public void onError(int error) {
                if (!active) {
                    return;
                }
                endWithError(voiceErrorCode(error), "raw " + error);
            }

            @Override
            public void onEvent(int eventType, Bundle params) { }
        };

        // ---- JS entry points (JavaBridge thread → main thread) --------------

        @JavascriptInterface
        public boolean available() {
            boolean avail;
            try {
                avail = SpeechRecognizer.isRecognitionAvailable(MainActivity.this);
            } catch (Throwable t) {
                avail = false;
            }
            logVoice("voice available=" + avail);
            return avail;
        }

        @JavascriptInterface
        public void start() {
            handler.post(new Runnable() {
                @Override
                public void run() {
                    doStart();
                }
            });
        }

        @JavascriptInterface
        public void stop() {
            handler.post(new Runnable() {
                @Override
                public void run() {
                    doStop();
                }
            });
        }

        @JavascriptInterface
        public void cancel() {
            handler.post(new Runnable() {
                @Override
                public void run() {
                    doCancel();
                }
            });
        }

        // ---- Main-thread session logic -------------------------------------

        private void doStart() {
            logVoice("voice start");
            if (active || pendingStart) {
                // Rejected call: error/busy only, the active session continues.
                logVoice("voice error busy");
                emitVoice("error", null, "busy");
                return;
            }
            if (voiceShutdown) {
                return;
            }
            boolean granted;
            try {
                granted = checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                        == PackageManager.PERMISSION_GRANTED;
            } catch (Throwable t) {
                granted = false;
            }
            if (granted) {
                startRecognizer();
                return;
            }
            pendingStart = true;
            try {
                requestPermissions(new String[] { Manifest.permission.RECORD_AUDIO }, REQ_VOICE);
            } catch (Exception e) {
                pendingStart = false;
                logVoice("voice error no-permission (request failed " + e.getClass().getSimpleName() + ")");
                emitVoice("error", null, "no-permission");
                emitVoice("end", null, null);
            }
        }

        private void startRecognizer() {
            boolean available;
            try {
                available = SpeechRecognizer.isRecognitionAvailable(MainActivity.this);
            } catch (Throwable t) {
                available = false;
            }
            if (!available) {
                logVoice("voice error unsupported");
                emitVoice("error", null, "unsupported");
                emitVoice("end", null, null);
                return;
            }
            SpeechRecognizer r;
            try {
                r = SpeechRecognizer.createSpeechRecognizer(MainActivity.this);
                r.setRecognitionListener(listener);
            } catch (Exception e) {
                logVoice("voice error unknown (create " + e.getClass().getSimpleName() + ")");
                emitVoice("error", null, "unknown");
                emitVoice("end", null, null);
                return;
            }
            recognizer = r;
            active = true;

            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                    RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            String lang = "";
            try {
                lang = Locale.getDefault().toLanguageTag();
            } catch (Throwable t) {
                lang = "";
            }
            if (lang == null || lang.trim().isEmpty()) {
                lang = "en-US";
            }
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            intent.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
            try {
                r.startListening(intent);
            } catch (Exception e) {
                endWithError("unknown", "startListening " + e.getClass().getSimpleName());
            }
        }

        private void doStop() {
            logVoice("voice stop");
            if (pendingStart) {
                // Permission dialog still up: the session ends without audio.
                pendingStart = false;
                logVoice("voice error no-speech");
                emitVoice("error", null, "no-speech");
                emitVoice("end", null, null);
                return;
            }
            if (!active || recognizer == null) {
                return;
            }
            try {
                recognizer.stopListening();
            } catch (Exception e) {
                endWithError("unknown", "stopListening " + e.getClass().getSimpleName());
                return;
            }
            handler.removeCallbacks(stopWatchdog);
            handler.postDelayed(stopWatchdog, VOICE_STOP_WATCHDOG_MS);
        }

        private void doCancel() {
            logVoice("voice cancel");
            if (pendingStart) {
                pendingStart = false;
                logVoice("voice error cancelled");
                emitVoice("error", null, "cancelled");
                emitVoice("end", null, null);
                return;
            }
            if (!active) {
                return;
            }
            endWithError("cancelled", null);
        }

        /** True while the RECORD_AUDIO runtime dialog is up (main thread only). */
        boolean isAwaitingPermission() {
            return pendingStart;
        }

        /**
         * onPause hook: abort a live recognizer session (emits cancelled + end).
         * A pending RECORD_AUDIO dialog also pauses the activity on Android 17
         * (the PermissionController activity comes to the front), but no
         * recognizer exists yet, so leave pendingStart alone and let
         * onRequestPermissionsResult finish the session.
         */
        void cancelForLifecycle() {
            if (active) {
                doCancel();
            }
        }

        /** onDestroy hook: silent teardown, no events, no evaluateJavascript. */
        void shutdown() {
            handler.removeCallbacks(stopWatchdog);
            active = false;
            pendingStart = false;
            SpeechRecognizer r = recognizer;
            recognizer = null;
            if (r != null) {
                try {
                    r.cancel(); // SpeechRecognizer.cancel() — no cancelListening() in the SDK
                } catch (Throwable t) { /* ignore */ }
                try {
                    r.destroy();
                } catch (Throwable t) { /* ignore */ }
            }
        }

        /** Activity.onRequestPermissionsResult delegation (main thread). */
        void onPermissionResult(String[] permissions, int[] grantResults) {
            if (!pendingStart) {
                return;
            }
            pendingStart = false;
            boolean granted = grantResults != null && grantResults.length > 0
                    && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            if (granted) {
                startRecognizer();
            } else {
                logVoice("voice error no-permission");
                emitVoice("error", null, "no-permission");
                emitVoice("end", null, null);
            }
        }

        // ---- Helpers -------------------------------------------------------

        /** Terminal error path: emits error then end, destroys the recognizer. */
        private void endWithError(String code, String detail) {
            boolean wasActive = active || pendingStart;
            cleanupRecognizer(true);
            if (!wasActive) {
                return;
            }
            logVoice("voice error " + code + (detail != null ? " (" + detail + ")" : ""));
            emitVoice("error", null, code);
            emitVoice("end", null, null);
        }

        private void cleanupRecognizer(boolean cancelFirst) {
            handler.removeCallbacks(stopWatchdog);
            active = false;
            pendingStart = false;
            final SpeechRecognizer r = recognizer;
            recognizer = null;
            if (r != null) {
                if (cancelFirst) {
                    try {
                        r.cancel(); // SpeechRecognizer.cancel() — no cancelListening() in the SDK
                    } catch (Throwable t) { /* ignore */ }
                }
                // Destroy after the current callback unwinds (never re-enter
                // the recognizer from inside its own listener).
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            r.destroy();
                        } catch (Throwable t) { /* ignore */ }
                    }
                });
            }
        }

        private String firstResult(Bundle bundle) {
            if (bundle == null) {
                return null;
            }
            try {
                ArrayList<String> list =
                        bundle.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                if (list == null || list.isEmpty()) {
                    return null;
                }
                return list.get(0);
            } catch (Throwable t) {
                return null;
            }
        }
    }
}
