"""
Input Validators
================
Sanitization and validation utilities for user input.
Defense against injection attacks.
"""

import re
import html
from typing import Optional


def sanitize_string(value: str, max_length: int = 1000) -> str:
    """
    Sanitize a user-provided string:
    - Strip leading/trailing whitespace
    - HTML-encode special characters
    - Truncate to max_length
    - Remove null bytes
    """
    if not value:
        return ""
    value = value.strip()
    value = value.replace("\x00", "")  # Remove null bytes
    value = html.escape(value, quote=True)
    return value[:max_length]


def is_valid_email(email: str) -> bool:
    """Basic email format validation."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email)) and len(email) <= 254


def is_safe_filename(filename: str) -> bool:
    """
    Check if a filename is safe (no path traversal, no special chars).
    Prevents directory traversal attacks via file uploads.
    """
    if not filename:
        return False

    # Block path traversal
    if ".." in filename or "/" in filename or "\\" in filename:
        return False

    # Block null bytes
    if "\x00" in filename:
        return False

    # Only allow alphanumeric, dash, underscore, dot
    if not re.match(r'^[a-zA-Z0-9_\-][a-zA-Z0-9_\-. ]*$', filename):
        return False

    # Block dangerous extensions
    dangerous_extensions = {
        '.exe', '.bat', '.cmd', '.com', '.msi', '.scr', '.pif',
        '.sh', '.bash', '.cgi', '.pl', '.py', '.php', '.jsp',
    }
    ext = '.' + filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext in dangerous_extensions:
        return False

    return len(filename) <= 255


def sanitize_filename(filename: str) -> Optional[str]:
    """
    Sanitize a filename, returning None if it can't be made safe.
    """
    if not filename:
        return None

    # Remove path components
    filename = filename.replace("\\", "/").split("/")[-1]

    # Remove non-safe characters
    filename = re.sub(r'[^a-zA-Z0-9_\-. ]', '', filename)
    filename = filename.strip(". ")

    if not filename or not is_safe_filename(filename):
        return None

    return filename
