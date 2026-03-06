"""
Server Runner
==============
Starts the HTTPS server using Uvicorn with TLS.
Run this file directly: python run.py
"""

import os
import sys
from pathlib import Path

# Add the server directory to Python path
_server_dir = str(Path(__file__).resolve().parent)
sys.path.insert(0, _server_dir)

import uvicorn
from app.config import get_settings


def create_data_directories(settings):
    """Create secure data directories if they don't exist."""
    dirs = [
        Path(settings.DATA_DIR) / "db",
        Path(settings.DATA_DIR) / "uploads",
        Path(settings.DATA_DIR) / "keys",
        Path(settings.DATA_DIR) / "logs",
        Path(settings.DATA_DIR) / "backups",
        Path(settings.CERTS_DIR),
    ]

    for directory in dirs:
        directory.mkdir(parents=True, exist_ok=True)
        try:
            if directory.name in ("keys", "db", "backups"):
                os.chmod(directory, 0o700)
            elif directory.name == "logs":
                os.chmod(directory, 0o750)
        except (OSError, AttributeError):
            pass


def check_tls_certs(settings) -> bool:
    """Check if TLS certificates exist."""
    cert_path = Path(settings.TLS_CERT_FILE)
    key_path = Path(settings.TLS_KEY_FILE)

    if cert_path.exists() and key_path.exists():
        return True

    print("\n" + "=" * 60)
    print("⚠  TLS CERTIFICATES NOT FOUND")
    print("=" * 60)
    print(f"  Expected cert: {cert_path}")
    print(f"  Expected key:  {key_path}")
    print()
    print("  Generate self-signed certs for development:")
    print("    python generate_certs.py")
    print()
    print("  For production, use Let's Encrypt or your CA's certs.")
    print("=" * 60)
    return False


def main():
    settings = get_settings()

    create_data_directories(settings)
    print(f"✓ Data directories ready at {settings.DATA_DIR}")

    has_tls = check_tls_certs(settings)

    config = {
        "app": "app.main:app",
        "host": settings.HOST,
        "port": settings.PORT,
        "workers": settings.WORKERS,
        "log_level": settings.LOG_LEVEL.lower(),
        "access_log": True,
        "server_header": False,
        "date_header": False,
        "timeout_keep_alive": 5,
    }

    if has_tls:
        config["ssl_certfile"] = settings.TLS_CERT_FILE
        config["ssl_keyfile"] = settings.TLS_KEY_FILE
        protocol = "https"
    else:
        protocol = "http"
        if settings.ENVIRONMENT == "production":
            print("\n🚨 REFUSING TO START: TLS required in production mode!")
            print("   Set ENVIRONMENT=development in .env to run without TLS.")
            sys.exit(1)
        print("\n⚠  Running WITHOUT TLS (development mode only)")

    print(f"\n🚀 {settings.APP_NAME} v{settings.APP_VERSION}")
    print(f"   Listening on {protocol}://{settings.HOST}:{settings.PORT}")
    print(f"   Environment: {settings.ENVIRONMENT}")
    print(f"   Database: {settings.DATABASE_BACKEND}")

    if settings.DEBUG:
        print(f"   API Docs: {protocol}://localhost:{settings.PORT}/docs")

    print()

    uvicorn.run(**config)


if __name__ == "__main__":
    main()
