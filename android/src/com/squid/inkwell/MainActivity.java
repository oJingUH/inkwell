package com.squid.inkwell;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.SslErrorHandler;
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

import java.util.Locale;

public class MainActivity extends Activity {

    private static final String PREFS = "inkwell";
    private static final String KEY_URL = "url";
    private static final String APP_VERSION = "1.2.0";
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
    private boolean errorShown = false;
    private boolean connectShown = false;
    private String currentUrl = "";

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
        // Dashboard is sized for 100% text zoom; the tablet's 1.3 system font scale broke the layout fit.
        ws.setTextZoom(100);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                super.onPageStarted(view, url, favicon);
                handler.removeCallbacks(timeoutRunnable);
                handler.postDelayed(timeoutRunnable, TIMEOUT_MS);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                handler.removeCallbacks(timeoutRunnable);
                if (!errorShown && !connectShown) {
                    hideError();
                }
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

        buildConnectOverlay();
        connectOverlay.setVisibility(View.GONE);
        buildErrorOverlay();
        overlay.setVisibility(View.GONE);

        root.addView(webView);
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
        helper.setText("Same Wi-Fi as your PC.  USB: adb reverse tcp:8787 tcp:8787  then use http://127.0.0.1:8787");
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
                    content.setPadding(content.getPaddingLeft(), content.getPaddingTop(),
                            content.getPaddingRight(), basePadBottom + ime);
                    if (ime > 0) {
                        connectOverlay.post(new Runnable() {
                            @Override
                            public void run() {
                                connectOverlay.fullScroll(View.FOCUS_DOWN);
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
        connectOverlay.setVisibility(View.VISIBLE);
        connectOverlay.bringToFront();
        connectOverlay.requestFocus();
    }

    private void hideConnect() {
        connectShown = false;
        if (connectOverlay != null) {
            connectOverlay.setVisibility(View.GONE);
        }
        if (webView != null) {
            webView.requestFocus();
        }
    }

    // ---- "Can't reach Inkwell" error overlay --------------------------------

    private void buildErrorOverlay() {
        overlay = newOverlayScroll();
        LinearLayout overlayContent = newOverlayContent(overlay);

        overlayContent.addView(newTitle("Can't reach Inkwell"));

        TextView subtitle = newSubtitle(
                "The dashboard at this address did not respond. Check the URL or that the tablet is on the same Wi-Fi as PHYXEON (or run adb reverse tcp:8787 tcp:8787 and use 127.0.0.1).");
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
                + (detail != null && !detail.isEmpty() ? "  (" + detail + ")" : ""));
        urlInput.setText(currentUrl);
        urlInput.setSelection(urlInput.getText().length());
        urlInput.clearFocus();
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm != null) {
            imm.hideSoftInputFromWindow(urlInput.getWindowToken(), 0);
        }
        overlay.setVisibility(View.VISIBLE);
        overlay.bringToFront();
        overlay.requestFocus();
    }

    private void hideError() {
        errorShown = false;
        if (overlay != null) {
            overlay.setVisibility(View.GONE);
        }
        if (webView != null) {
            webView.requestFocus();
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
    }

    @Override
    protected void onResume() {
        super.onResume();
        applyImmersive();
        if (webView != null) {
            webView.onResume();
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (webView != null) {
            webView.onPause();
        }
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(timeoutRunnable);
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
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
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            moveTaskToBack(true);
        }
    }
}
