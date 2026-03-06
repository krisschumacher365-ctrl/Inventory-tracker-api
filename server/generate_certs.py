"""
Generate Self-Signed TLS Certificates
======================================
For DEVELOPMENT ONLY. Uses identity from application_variables/app_identity.py.
Usage: python generate_certs.py
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

try:
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:
    print("Install cryptography: pip install cryptography")
    sys.exit(1)

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import get_settings
from application_variables.app_identity import (
    ORG_NAME, ORG_COUNTRY, ORG_STATE, ORG_CITY,
)

settings = get_settings()


def generate_self_signed_cert():
    """Generate a self-signed TLS certificate and private key."""
    certs_dir = Path(settings.CERTS_DIR)
    certs_dir.mkdir(parents=True, exist_ok=True)

    cert_path = certs_dir / "server.crt"
    key_path = certs_dir / "server.key"

    if cert_path.exists() and key_path.exists():
        print(f"Certificates already exist at {certs_dir}")
        response = input("Overwrite? (y/N): ").strip().lower()
        if response != "y":
            print("Aborted.")
            return

    print("Generating RSA-4096 private key...")
    key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=4096,
    )

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, ORG_COUNTRY),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, ORG_STATE),
        x509.NameAttribute(NameOID.LOCALITY_NAME, ORG_CITY),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, ORG_NAME),
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
    ])

    import ipaddress
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.DNSName("127.0.0.1"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
            ]),
            critical=False,
        )
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=0),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )

    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    import os
    try:
        os.chmod(key_path, 0o600)
        os.chmod(cert_path, 0o644)
    except (OSError, AttributeError):
        pass

    print(f"\n✓ Certificate: {cert_path}")
    print(f"✓ Private key: {key_path}")
    print(f"✓ Valid for 365 days")
    print(f"✓ Organization: {ORG_NAME}")
    print(f"\n⚠  This is a SELF-SIGNED cert for development only.")


if __name__ == "__main__":
    generate_self_signed_cert()
