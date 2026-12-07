package app.yna.d3;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URISyntaxException;
import java.nio.charset.StandardCharsets;

final class DesktopServer {
    static URI address(String value) {
        String input = value.trim();
        URI uri = URI.create(input.contains("://") ? input : "http://" + input);
        String host = uri.getHost();
        if (!"http".equalsIgnoreCase(uri.getScheme()) || host == null || uri.getRawUserInfo() != null
                || !isPrivateIpv4(host) || uri.getPort() == 0 || uri.getPort() > 65535) {
            throw new IllegalArgumentException("Inserisci l'indirizzo IPv4 locale del PC.");
        }
        int port = uri.getPort() < 0 ? 8050 : uri.getPort();
        try {
            return new URI("http", null, host, port, "/", null, null);
        } catch (URISyntaxException error) {
            throw new IllegalArgumentException("Indirizzo del PC non valido.", error);
        }
    }

    private static boolean isPrivateIpv4(String host) {
        String[] parts = host.split("\\.");
        if (parts.length != 4) return false;
        int[] numbers = new int[4];
        for (int i = 0; i < parts.length; i++) {
            if (!parts[i].matches("[0-9]{1,3}")) return false;
            numbers[i] = Integer.parseInt(parts[i]);
            if (numbers[i] > 255) return false;
        }
        return numbers[0] == 10 || (numbers[0] == 172 && numbers[1] >= 16 && numbers[1] <= 31)
                || (numbers[0] == 192 && numbers[1] == 168);
    }

    static void verify(URI address) throws IOException, JSONException {
        var connection = (HttpURLConnection) address.resolve("api/server").toURL().openConnection();
        connection.setConnectTimeout(2500);
        connection.setReadTimeout(2500);
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        try {
            if (connection.getResponseCode() != HttpURLConnection.HTTP_OK) {
                throw new IOException("Il server non risponde.");
            }
            try (var stream = connection.getInputStream(); var output = new ByteArrayOutputStream()) {
                byte[] chunk = new byte[512];
                for (int count; (count = stream.read(chunk)) != -1; ) {
                    if (output.size() + count > 4096) throw new IOException("Risposta del server troppo grande.");
                    output.write(chunk, 0, count);
                }
                var server = new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
                if (server.optString("version").isEmpty() || server.optInt("gen3_port") <= 0) {
                    throw new IOException("Il server non è Vacuula.");
                }
            }
        } finally {
            connection.disconnect();
        }
    }

    private DesktopServer() {}
}
