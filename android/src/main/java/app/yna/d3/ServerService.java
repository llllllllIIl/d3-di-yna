package app.yna.d3;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.util.Log;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.net.Inet4Address;
import java.util.TimeZone;
import java.util.concurrent.Executors;

public final class ServerService extends Service {
    static final String START = "app.yna.d3.START";
    static final String STOP = "app.yna.d3.STOP";
    static final String QUERY = "app.yna.d3.QUERY";
    static final String STATUS = "app.yna.d3.STATUS";
    static final String STATUS_PERMISSION = "app.yna.d3.SERVER_STATUS";
    static final String IDLE = "idle";
    static final String STARTING = "starting";
    static final String RUNNING = "running";
    static final String STOPPING = "stopping";
    static final String LISTEN_PORT = "listenPort";
    private static final String CHANNEL = "server";
    private static final int NOTICE = 1;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final java.util.concurrent.ExecutorService worker = Executors.newSingleThreadExecutor();
    private String phase = IDLE;
    private String message = "Server fermo";
    private String host;
    private int robotPort;
    private int listenPort;
    private PyObject backend;
    private PowerManager.WakeLock wakeLock;
    private Runnable stopDeadline;
    private final Runnable monitor = new Runnable() {
        @Override public void run() {
            if (!phase.equals(RUNNING)) return;
            if (!host.equals(wifiAddress())) {
                beginStop("La Wi-Fi è cambiata. Premi Avvia per riconnetterti.");
            } else {
                main.postDelayed(this, 2000);
            }
        }
    };

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? QUERY : intent.getAction();
        if (START.equals(action) && phase.equals(IDLE)) {
            beginStart();
        } else if (STOP.equals(action) && !phase.equals(IDLE) && !phase.equals(STOPPING)) {
            beginStop("Server fermo");
        } else {
            publish();
            if (phase.equals(IDLE)) stopSelf(startId);
        }
        return START_NOT_STICKY;
    }

    private void beginStart() {
        phase = STARTING;
        message = "Avvio del server…";
        getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel(CHANNEL, "Server D3", NotificationManager.IMPORTANCE_LOW));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTICE, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
        } else {
            startForeground(NOTICE, notification());
        }
        wakeLock = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "D3diYNA:Server");
        wakeLock.acquire();
        publish();

        worker.execute(() -> {
            String address = wifiAddress();
            if (address == null) {
                main.post(() -> fail("Collega il telefono alla Wi-Fi di casa e riprova."));
                return;
            }
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                backend = Python.getInstance().getModule("yna_host");
                var preferences = getSharedPreferences("server", MODE_PRIVATE);
                int port = backend.callAttr("check_port", address, preferences.getInt(LISTEN_PORT, 0)).toInt();
                if (port == 0) {
                    main.post(() -> fail("Le porte 335, 443 e 8335 sono indisponibili sulla Wi-Fi."));
                    return;
                }
                var root = ServerFiles.prepare(this);
                int advertisedPort = backend.callAttr("start", root.toString(), address, TimeZone.getDefault().getID(), port).toInt();
                preferences.edit().putInt(LISTEN_PORT, port).apply();
                main.post(() -> {
                    if (!phase.equals(STARTING)) return;
                    host = address;
                    robotPort = advertisedPort;
                    listenPort = port;
                    phase = RUNNING;
                    message = robotPort == listenPort ? "Server attivo" : "Serve un inoltro LAN per il D3";
                    getSystemService(NotificationManager.class).notify(NOTICE, notification());
                    publish();
                    main.post(monitor);
                });
            } catch (Exception error) {
                Log.e("D3Server", "Avvio del server non riuscito", error);
                main.post(() -> fail("Avvio non riuscito. Riprova sulla Wi-Fi di casa."));
            }
        });
    }

    private void fail(String reason) {
        if (phase.equals(STARTING)) beginStop(reason);
    }

    private void beginStop(String finalMessage) {
        phase = STOPPING;
        message = "Arresto del server…";
        main.removeCallbacks(monitor);
        publish();
        stopDeadline = () -> finishStop(finalMessage);
        main.postDelayed(stopDeadline, 6000);
        worker.execute(() -> {
            try {
                if (backend != null) backend.callAttr("stop");
            } catch (Exception error) {
                Log.e("D3Server", "Chiusura del server incompleta", error);
            } finally {
                main.post(() -> finishStop(finalMessage));
            }
        });
    }

    private void finishStop(String reason) {
        if (stopDeadline != null) main.removeCallbacks(stopDeadline);
        phase = IDLE;
        host = null;
        robotPort = 0;
        listenPort = 0;
        message = reason;
        releaseWakeLock();
        stopForeground(STOP_FOREGROUND_REMOVE);
        publish();
        stopSelf();
        // The separate service process owns the Python interpreter and its module state.
        android.os.Process.killProcess(android.os.Process.myPid());
    }

    @Override public void onDestroy() {
        main.removeCallbacks(monitor);
        releaseWakeLock();
        if (!phase.equals(IDLE) && !phase.equals(STOPPING)) beginStop("Server fermo");
        worker.shutdown();
        super.onDestroy();
    }

    private void releaseWakeLock() {
        if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
    }

    private void publish() {
        sendBroadcast(new Intent(STATUS).setPackage(getPackageName())
                .putExtra("phase", phase).putExtra("message", message)
                .putExtra("host", host).putExtra("robotPort", robotPort).putExtra(LISTEN_PORT, listenPort), STATUS_PERMISSION);
    }

    private Notification notification() {
        var open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        var stop = PendingIntent.getService(this, 1, new Intent(this, ServerService.class).setAction(STOP), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, CHANNEL).setSmallIcon(R.drawable.d3_icon)
                .setContentTitle("D3 di YNA").setContentText(message).setOngoing(true).setContentIntent(open)
                .addAction(new Notification.Action.Builder(null, "Ferma server", stop).build()).build();
    }

    private String wifiAddress() {
        var manager = getSystemService(ConnectivityManager.class);
        for (Network network : manager.getAllNetworks()) {
            var capabilities = manager.getNetworkCapabilities(network);
            if (capabilities == null || !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) continue;
            var properties = manager.getLinkProperties(network);
            if (properties == null) continue;
            for (var link : properties.getLinkAddresses()) {
                var address = link.getAddress();
                if (address instanceof Inet4Address && address.isSiteLocalAddress()) return address.getHostAddress();
            }
        }
        return null;
    }
}
