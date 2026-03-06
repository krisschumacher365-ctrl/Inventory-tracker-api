"""
Encryption Utilities
====================
Provides data-at-rest encryption using Fernet (AES-128-CBC + HMAC-SHA256).
Used to encrypt sensitive fields before storing in the database.

Key Management:
- The encryption key is loaded from environment variable ENCRYPTION_KEY
- If not set, a new key is generated and saved to data/keys/fernet.key
- In production, use a proper key management service (AWS KMS, HashiCorp Vault, etc.)
"""

import os
import base64
import hashlib
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings

settings = get_settings()


def _get_or_create_key() -> bytes:
    """
    Load the Fernet encryption key from config or generate + persist one.
    """
    if settings.ENCRYPTION_KEY:
        # Derive a valid Fernet key from the config value
        key_bytes = hashlib.sha256(settings.ENCRYPTION_KEY.encode()).digest()
        return base64.urlsafe_b64encode(key_bytes)

    keys_dir = Path(settings.DATA_DIR) / "keys"
    keys_dir.mkdir(parents=True, exist_ok=True)
    key_file = keys_dir / "fernet.key"

    if key_file.exists():
        return key_file.read_bytes().strip()

    # Generate a new key
    key = Fernet.generate_key()
    key_file.write_bytes(key)

    # Restrict file permissions (owner-only on Unix)
    try:
        os.chmod(key_file, 0o600)
    except (OSError, AttributeError):
        pass  # Windows doesn't support chmod the same way

    print(f"🔑 Generated new encryption key at {key_file}")
    return key


# Module-level cipher instance
_fernet = Fernet(_get_or_create_key())


def encrypt(plaintext: str) -> str:
    """
    Encrypt a string. Returns a URL-safe base64-encoded ciphertext.
    The ciphertext includes a timestamp for key rotation support.
    """
    if not plaintext:
        return ""
    return _fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt(ciphertext: str) -> str:
    """
    Decrypt a previously encrypted string.
    Raises ValueError if the ciphertext is invalid or tampered with.
    """
    if not ciphertext:
        return ""
    try:
        return _fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        raise ValueError("Decryption failed: invalid or corrupted ciphertext")


def generate_secure_token(length: int = 32) -> str:
    """Generate a cryptographically secure random token."""
    return secrets.token_urlsafe(length)


def hash_token(token: str) -> str:
    """
    Hash a token for storage (e.g., refresh tokens).
    We store the hash, never the raw token — so even if the DB leaks,
    tokens can't be extracted.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
