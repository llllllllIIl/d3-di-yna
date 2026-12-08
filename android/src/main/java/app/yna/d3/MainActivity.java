package app.yna.d3;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.net.URI;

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
    private Button desktop;
    private Button stop;
    private WebView browser;
    private Uri dashboard;
    private boolean desktopDashboard;
    private boolean connectingToDesktop;
    private boolean firstServerStatus = true;
    private ValueCallback<Uri[]> pendingFiles;

    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            String phase = intent.getStringExtra("phase");
            String note = intent.getStringExtra("message");
            String host = intent.getStringExtra("host");
            boolean canReconnect = firstServerStatus && ServerService.IDLE.equals(phase);
            firstServerStatus = false;
            if (canReconnect && reconnectToDesktop()) return;
            if (ServerService.RUNNING.equals(phase) && host != null) {
                Uri url = Uri.parse("http://" + host + ":8050/");
                int robotPort = intent.getIntExtra("robotPort", 0);
                int listenPort = intent.getIntExtra(ServerService.LISTEN_PORT, robotPort);
                String detail = listenPort == robotPort
                        ? url.getAuthority() + " · D3 " + robotPort
                        : robotPort + " → " + host + ":" + listenPort;
                showDashboard(url, note + "\n" + detail, false);
            } else if (ServerService.STOPPING.equals(phase) && dashboard != null) {
                stop.setEnabled(false);
                stop.setText("Arresto…");
            } else if (!(ServerService.IDLE.equals(phase) && (desktopDashboard || connectingToDesktop))) {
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
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                var safe = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            } else {
                view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
        setContentView(root);

        toolbar = new LinearLayout(this);
        toolbar.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.setMinimumHeight(dp(60));
        toolbar.setPadding(dp(16), 0, dp(12), 0);
        address = label("", 13, MUTED);
        address.setTextIsSelectable(true);
        toolbar.addView(address, new LinearLayout.LayoutParams(0, -2, 1));
        stop = button("Ferma server");
        stop.setOnClickListener(view -> {
            if (desktopDashboard) {
                showHome("Server fermo sul telefono", true);
            } else {
                stop.setEnabled(false);
                requestService(ServerService.STOP);
            }
        });
        toolbar.addView(stop);
        root.addView(toolbar, new LinearLayout.LayoutParams(-1, -2));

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
        desktop = button("Usa il server del PC");
        desktop.setOnClickListener(view -> openDesktop());
        home.addView(start, new LinearLayout.LayoutParams(-1, dp(52)));
        var secondaryLayout = new LinearLayout.LayoutParams(-1, dp(52));
        secondaryLayout.topMargin = dp(8);
        desktop.setTextColor(Color.WHITE);
        desktop.setBackgroundTintList(ColorStateList.valueOf(Color.rgb(38, 43, 46)));
        home.addView(desktop, secondaryLayout);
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
        var filter = new IntentFilter(ServerService.STATUS);
        int flags = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU ? RECEIVER_NOT_EXPORTED : 0;
        registerReceiver(receiver, filter, ServerService.STATUS_PERMISSION, null, flags);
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
        firstServerStatus = false;
        getPreferences(MODE_PRIVATE).edit().putBoolean("preferPhoneHosting", true).apply();
        showHome("Avvio del server…", false);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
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

    private String desktopAddress() {
        return getPreferences(MODE_PRIVATE).getString("desktopServer", getString(R.string.desktop_default_url));
    }

    private boolean reconnectToDesktop() {
        String saved = desktopAddress();
        if (saved.isEmpty() || getPreferences(MODE_PRIVATE).getBoolean("preferPhoneHosting", false)) return false;
        try {
            connectToDesktop(DesktopServer.address(saved), false);
            return true;
        } catch (IllegalArgumentException error) {
            return false;
        }
    }

    private void openDesktop() {
        firstServerStatus = false;
        String saved = desktopAddress();
        try {
            connectToDesktop(DesktopServer.address(saved), true);
        } catch (IllegalArgumentException error) {
            chooseDesktopAddress(saved);
        }
    }

    private void chooseDesktopAddress(String value) {
        var input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setSingleLine(true);
        input.setHint("http://192.168.1.20:8050/");
        input.setText(value);
        var dialog = new AlertDialog.Builder(this).setTitle("Indirizzo del server del PC")
                .setView(input).setNegativeButton("Annulla", null).setPositiveButton("Collega", null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            try {
                URI server = DesktopServer.address(input.getText().toString());
                dialog.dismiss();
                connectToDesktop(server, true);
            } catch (IllegalArgumentException error) {
                input.setError("Inserisci l'indirizzo IPv4 locale mostrato sul PC.");
            }
        });
    }

    private void connectToDesktop(URI server, boolean editAddressOnFailure) {
        showHome("Connessione al server del PC…", false);
        connectingToDesktop = true;
        new Thread(() -> {
            try {
                DesktopServer.verify(server);
                runOnUiThread(() -> {
                    if (isDestroyed() || !connectingToDesktop) return;
                    getPreferences(MODE_PRIVATE).edit()
                            .putString("desktopServer", server.toString())
                            .putBoolean("preferPhoneHosting", false)
                            .apply();
                    showDashboard(Uri.parse(server.toString()), "Server sul PC\n" + server.getAuthority(), true);
                });
            } catch (Exception error) {
                runOnUiThread(() -> {
                    if (isDestroyed() || !connectingToDesktop) return;
                    showHome("Server del PC irraggiungibile. Controlla che il PC sia acceso e che il telefono sia sulla rete di casa.", true);
                    if (editAddressOnFailure && !isFinishing() && hasWindowFocus()) chooseDesktopAddress(server.toString());
                });
            }
        }, "verify-desktop-server").start();
    }

    private void showHome(String message, boolean enabled) {
        desktopDashboard = false;
        connectingToDesktop = false;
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
        desktop.setEnabled(enabled);
    }

    private void showDashboard(Uri url, String title, boolean onDesktop) {
        desktopDashboard = onDesktop;
        connectingToDesktop = false;
        home.setVisibility(View.GONE);
        toolbar.setVisibility(View.VISIBLE);
        browser.setVisibility(View.VISIBLE);
        stop.setText(onDesktop ? "Chiudi" : "Ferma server");
        stop.setEnabled(true);
        address.setText(title);
        if (!url.equals(dashboard)) {
            dashboard = url;
            // A new APK should fetch the current dashboard on first open,
            // including when updating from a PC server with the old cache tag.
            Uri entry = url.buildUpon().appendQueryParameter("app", getString(R.string.dashboard_revision)).build();
            browser.loadUrl(entry.toString());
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
