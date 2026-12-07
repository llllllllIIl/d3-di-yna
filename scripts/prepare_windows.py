"""Create the local data directory and Neato-compatible CA on Windows."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

server = Path(__file__).resolve().parents[1] / "server"
(server / "src" / "vacuula_server" / "_build_version.py").write_text(
    'APP_VERSION = "1.1.1+d3"\n# Local D3 extension of upstream 1.1.1.\n', encoding="utf-8")
ssl_dir = server / "data" / "ssl"
ssl_dir.mkdir(parents=True, exist_ok=True)
cert_path, key_path = ssl_dir / "cert.pem", ssl_dir / "privkey.pem"

if cert_path.exists() and key_path.exists():
    print("Certificato Vacuula già presente.")
elif cert_path.exists() or key_path.exists():
    raise SystemExit("Certificato o chiave mancanti: ripristina la coppia esistente prima di continuare.")
else:
    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Selfhosted, selfsigned Vacuula"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Vacuula"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Vacuula"),
    ])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=True, crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(host) for host in
            (".neatocloud.com", "*.neatocloud.com", "orbital.neatocloud.com", "vacuula.local")]), critical=False)
        .sign(key, hashes.SHA256()))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print("Creato il certificato locale per la connessione del Neato.")
