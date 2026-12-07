package app.yna.d3;

import android.Manifest;
import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private static final int BACKGROUND = Color.rgb(15, 17, 19);
    private static final int GOLD = Color.rgb(228, 202, 146);
    private static final int MUTED = Color.rgb(171, 181, 190);
    private static final int NOTIFICATIONS = 1;
    private static final int FILE_PICKER = 2;

    private LinearLayout home;
    private LinearLayout toolbar;
    private TextView status;
    private TextView address;
    private Button start;
    private Button stop;
    private WebView browser;
    private Uri dashboard;
    private ValueCallback<Uri[]> pendingFiles;

    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            String phase = intent.getStringExtra("phase");
            String note = intent.getStringExtra("message");
            String host = intent.getStringExtra("host");
            if (ServerService.RUNNING.equals(phase) && host != null) {
                showDashboard(host, intent.getIntExtra("robotPort", 0));
            } else if (ServerService.STOPPING.equals(phase) && dashboard != null) {
                stop.setEnabled(false);
                stop.setText("Arresto…");
            } else {
                showHome(note, ServerService.IDLE.equals(phase));
            }
        }
    };

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        var root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BACKGROUND);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            var safe = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            return insets;
        });
        setContentView(root);

        toolbar = new LinearLayout(this);
        toolbar.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.setPadding(dp(16), 0, dp(12), 0);
        address = label("", 13, MUTED);
        address.setTextIsSelectable(true);
        toolbar.addView(address, new LinearLayout.LayoutParams(0, -2, 1));
        stop = button("Ferma server");
        stop.setOnClickListener(view -> {
            stop.setEnabled(false);
            requestService(ServerService.STOP);
        });
        toolbar.addView(stop);
        root.addView(toolbar, new LinearLayout.LayoutParams(-1, dp(60)));

        home = new LinearLayout(this);
        home.setOrientation(LinearLayout.VERTICAL);
        home.setGravity(Gravity.CENTER);
        home.setPadding(dp(28), dp(24), dp(28), dp(40));
        var logo = new ImageView(this);
        logo.setImageResource(R.drawable.d3_icon);
        home.addView(logo, new LinearLayout.LayoutParams(dp(80), dp(80)));
        var title = label("D3 di YNA", 30, Color.WHITE);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setPadding(0, dp(18), 0, dp(12));
        home.addView(title);
        status = label("Server fermo", 16, MUTED);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, 0, 0, dp(22));
        home.addView(status, new LinearLayout.LayoutParams(-1, -2));
        start = button("Avvia server");
        start.setPadding(dp(20), 0, dp(20), 0);
        start.setOnClickListener(view -> startHosting());
        home.addView(start, new LinearLayout.LayoutParams(-1, dp(52)));
        root.addView(home, new LinearLayout.LayoutParams(-1, 0, 1));

        browser = new WebView(this);
        browser.setBackgroundColor(BACKGROUND);
        var web = browser.getSettings();
        web.setJavaScriptEnabled(true);
        web.setDomStorageEnabled(true);
        web.setAllowFileAccess(false);
        web.setSupportMultipleWindows(false);
        browser.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                return dashboard == null || !"http".equals(url.getScheme())
                        || !dashboard.getAuthority().equals(url.getAuthority());
            }
        });
        browser.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (pendingFiles != null) pendingFiles.onReceiveValue(null);
                pendingFiles = callback;
                try {
                    startActivityForResult(params.createIntent(), FILE_PICKER);
                    return true;
                } catch (android.content.ActivityNotFoundException error) {
                    pendingFiles = null;
                    return false;
                }
            }
        });
        root.addView(browser, new LinearLayout.LayoutParams(-1, 0, 1));
        showHome("Server fermo", true);
    }

    @Override public void onStart() {
        super.onStart();
        registerReceiver(receiver, new IntentFilter(ServerService.STATUS), RECEIVER_NOT_EXPORTED);
        requestService(ServerService.QUERY);
    }

    @Override public void onStop() {
        unregisterReceiver(receiver);
        super.onStop();
    }

    @Override public void onDestroy() {
        if (pendingFiles != null) pendingFiles.onReceiveValue(null);
        browser.destroy();
        super.onDestroy();
    }

    private void startHosting() {
        showHome("Avvio del server…", false);
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
                && !getPreferences(MODE_PRIVATE).getBoolean("askedNotifications", false)) {
            getPreferences(MODE_PRIVATE).edit().putBoolean("askedNotifications", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATIONS);
        } else {
            requestService(ServerService.START);
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code == NOTIFICATIONS) requestService(ServerService.START);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == FILE_PICKER && pendingFiles != null) {
            pendingFiles.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data));
            pendingFiles = null;
        }
    }

    private void requestService(String action) {
        Intent intent = new Intent(this, ServerService.class).setAction(action);
        if (ServerService.START.equals(action)) startForegroundService(intent);
        else startService(intent);
    }

    private void showHome(String message, boolean enabled) {
        if (dashboard != null) {
            dashboard = null;
            browser.stopLoading();
            browser.loadUrl("about:blank");
        }
        toolbar.setVisibility(View.GONE);
        browser.setVisibility(View.GONE);
        home.setVisibility(View.VISIBLE);
        status.setText(message == null ? "Server fermo" : message);
        start.setEnabled(enabled);
    }

    private void showDashboard(String host, int robotPort) {
        home.setVisibility(View.GONE);
        toolbar.setVisibility(View.VISIBLE);
        browser.setVisibility(View.VISIBLE);
        stop.setText("Ferma server");
        stop.setEnabled(true);
        Uri url = Uri.parse("http://" + host + ":8050/");
        address.setText("Server attivo\n" + url.getAuthority() + " · D3 " + robotPort);
        if (!url.equals(dashboard)) {
            dashboard = url;
            browser.loadUrl(url.toString());
        }
    }

    private TextView label(String words, int size, int color) {
        var result = new TextView(this);
        result.setText(words);
        result.setTextSize(size);
        result.setTextColor(color);
        return result;
    }

    private Button button(String text) {
        var result = new Button(this);
        result.setText(text);
        result.setAllCaps(false);
        result.setTextColor(BACKGROUND);
        result.setBackgroundTintList(ColorStateList.valueOf(GOLD));
        return result;
    }

    private int dp(int size) { return Math.round(size * getResources().getDisplayMetrics().density); }
}
