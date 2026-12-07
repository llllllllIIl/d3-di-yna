package app.yna.d3;

import android.content.Context;

import org.bouncycastle.asn1.x500.X500Name;
import org.bouncycastle.asn1.x509.BasicConstraints;
import org.bouncycastle.asn1.x509.Extension;
import org.bouncycastle.asn1.x509.GeneralName;
import org.bouncycastle.asn1.x509.GeneralNames;
import org.bouncycastle.asn1.x509.KeyUsage;
import org.bouncycastle.cert.jcajce.JcaX509ExtensionUtils;
import org.bouncycastle.cert.jcajce.JcaX509v3CertificateBuilder;
import org.bouncycastle.openssl.jcajce.JcaPEMWriter;
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder;

import java.io.IOException;
import java.math.BigInteger;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;
import java.util.zip.ZipInputStream;

final class ServerFiles {
    static Path prepare(Context context) throws Exception {
        Path root = context.getFilesDir().toPath().resolve("vacuula").toAbsolutePath();
        Files.createDirectories(root);
        try (ZipInputStream zip = new ZipInputStream(context.getAssets().open("server.zip"))) {
            for (var entry = zip.getNextEntry(); entry != null; entry = zip.getNextEntry()) {
                Path target = root.resolve(entry.getName()).normalize();
                if (!target.startsWith(root) || target.startsWith(root.resolve("data"))) {
                    throw new IOException("Contenuto del pacchetto non valido.");
                }
                if (entry.isDirectory()) {
                    Files.createDirectories(target);
                } else {
                    Files.createDirectories(target.getParent());
                    Files.copy(zip, target, StandardCopyOption.REPLACE_EXISTING);
                }
            }
        }
        ensureCertificate(root.resolve("data"));
        return root;
    }

    private static void ensureCertificate(Path data) throws Exception {
        Path ssl = data.resolve("ssl");
        Path cert = ssl.resolve("cert.pem");
        Path key = ssl.resolve("privkey.pem");
        if (Files.isRegularFile(cert) && Files.isRegularFile(key)) return;
        if (Files.exists(ssl)) throw new IOException("Certificato e chiave del D3 incompleti.");

        var generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(4096);
        var pair = generator.generateKeyPair();
        var name = new X500Name("O=Selfhosted Vacuula,OU=Vacuula,CN=Vacuula");
        var now = Instant.now();
        var builder = new JcaX509v3CertificateBuilder(
                name, new BigInteger(128, new SecureRandom()).setBit(127),
                Date.from(now.minus(1, ChronoUnit.DAYS)), Date.from(now.plus(3650, ChronoUnit.DAYS)),
                name, pair.getPublic());
        var identifiers = new JcaX509ExtensionUtils();
        builder.addExtension(Extension.basicConstraints, true, new BasicConstraints(true));
        builder.addExtension(Extension.keyUsage, true,
                new KeyUsage(KeyUsage.digitalSignature | KeyUsage.keyCertSign | KeyUsage.cRLSign));
        builder.addExtension(Extension.subjectKeyIdentifier, false,
                identifiers.createSubjectKeyIdentifier(pair.getPublic()));
        builder.addExtension(Extension.authorityKeyIdentifier, false,
                identifiers.createAuthorityKeyIdentifier(pair.getPublic()));
        builder.addExtension(Extension.subjectAlternativeName, false, new GeneralNames(new GeneralName[]{
                new GeneralName(GeneralName.dNSName, ".neatocloud.com"),
                new GeneralName(GeneralName.dNSName, "*.neatocloud.com"),
                new GeneralName(GeneralName.dNSName, "orbital.neatocloud.com"),
                new GeneralName(GeneralName.dNSName, "vacuula.local")
        }));
        var certificate = builder.build(new JcaContentSignerBuilder("SHA256withRSA").build(pair.getPrivate()));

        Files.createDirectories(data);
        Path staged = Files.createTempDirectory(data, "ssl-");
        try {
            try (var writer = new JcaPEMWriter(Files.newBufferedWriter(staged.resolve("privkey.pem")))) {
                writer.writeObject(pair.getPrivate());
            }
            try (var writer = new JcaPEMWriter(Files.newBufferedWriter(staged.resolve("cert.pem")))) {
                writer.writeObject(certificate);
            }
            Files.move(staged, ssl, StandardCopyOption.ATOMIC_MOVE);
        } finally {
            Files.deleteIfExists(staged.resolve("cert.pem"));
            Files.deleteIfExists(staged.resolve("privkey.pem"));
            Files.deleteIfExists(staged);
        }
    }

    private ServerFiles() {}
}
