"""
Validation utilities for chat room input sanitization.

Provides email validation, password strength checking,
file type whitelist, and input sanitization functions.
"""

import os
import re
import bleach
from typing import List, Optional, Tuple


# ---- Constants ----

# Allowed MIME types for upload
ALLOWED_IMAGE_MIMES = {
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/svg+xml"
}
ALLOWED_FILE_MIMES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf",
    "text/plain",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/zip", "application/x-rar-compressed",
}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}
ALLOWED_FILE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
    ".pdf", ".txt", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar",
}

# Regex patterns
EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_\u4e00-\u9fff\u0800-\u4e00]+$")
TAG_PATTERN = re.compile(r"<[^>]*>")


# ---- Email validation ----

def is_valid_email(email: str) -> bool:
    """Check if the email format is valid."""
    if not email or not isinstance(email, str):
        return False
    if len(email) > 254:
        return False
    return bool(EMAIL_PATTERN.match(email))


def normalize_email(email: str) -> str:
    """Normalize email to lowercase and strip whitespace."""
    return email.strip().lower()


# ---- Password strength ----

def check_password_strength(password: str) -> Tuple[bool, str, int]:
    """
    Check password strength. Returns (is_strong, message, score).

    Score:
      0-2 = weak, 3 = medium, 4-5 = strong
    """
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters", 0
    if len(password) > 128:
        return False, "Password too long (max 128 characters)", 0

    score = 0
    messages = []

    # Length bonus
    if len(password) >= 8:
        score += 1
    if len(password) >= 12:
        score += 1

    # Has lowercase
    if re.search(r"[a-z]", password):
        score += 1
    else:
        messages.append("missing lowercase letter")

    # Has uppercase
    if re.search(r"[A-Z]", password):
        score += 1
    else:
        messages.append("missing uppercase letter")

    # Has digit
    if re.search(r"[0-9]", password):
        score += 1
    else:
        messages.append("missing digit")

    # Has special character
    if re.search(r"[!@#$%^&*()_+\-=\[\]{}|;':",./<>?~]", password):
        score += 1
    else:
        messages.append("missing special character")

    if score >= 4:
        return True, "Strong password", score
    elif score >= 3:
        return True, "Medium password", score
    else:
        msg = ", ".join(messages) if messages else "too weak"
        return False, f"Weak password: {msg}", score


def hash_password(password: str) -> str:
    """Simple password strength hash for display purposes (placeholder)."""
    import hashlib
    return hashlib.sha256(password.encode()).hexdigest()[:16]


# ---- Input sanitization ----

def sanitize_username(username: str) -> str:
    """Sanitize username: strip HTML, trim whitespace, limit length."""
    if not username:
        return ""
    cleaned = bleach.clean(username, tags=[], strip=True)
    cleaned = cleaned.strip()
    return cleaned[:50]


def sanitize_display_name(name: str) -> str:
    """Sanitize display name for safe rendering."""
    if not name:
        return ""
    cleaned = bleach.clean(name, tags=[], strip=True)
    cleaned = cleaned.strip()
    return cleaned[:100]


def sanitize_message_text(text: str) -> str:
    """Sanitize message text: allow basic formatting, strip dangerous tags."""
    if not text:
        return ""
    allowed_tags = ["b", "i", "u", "s", "a", "code", "pre", "br"]
    allowed_attrs = {"a": ["href", "title"]}
    cleaned = bleach.clean(text, tags=allowed_tags, attributes=allowed_attrs, strip=True)
    return cleaned[:5000]


def strip_html(text: str) -> str:
    """Remove all HTML tags from text."""
    return TAG_PATTERN.sub("", text)


# ---- File validation ----

def is_allowed_file_type(filename: str, mime_type: Optional[str] = None,
                         strict_image: bool = False) -> bool:
    """
    Check if a file type is allowed.

    Args:
        filename: Original filename.
        mime_type: Optional MIME type for additional check.
        strict_image: If True, only allow image types.

    Returns:
        True if file type is allowed.
    """
    if not filename or "." not in filename:
        return False

    ext = os.path.splitext(filename)[1].lower()
    if strict_image:
        allowed_exts = ALLOWED_IMAGE_EXTENSIONS
        allowed_mimes = ALLOWED_IMAGE_MIMES
    else:
        allowed_exts = ALLOWED_FILE_EXTENSIONS
        allowed_mimes = ALLOWED_FILE_MIMES

    if ext not in allowed_exts:
        return False

    if mime_type and mime_type not in allowed_mimes:
        return False

    return True


def validate_file_size(file_size: int, max_mb: int = 10) -> Tuple[bool, str]:
    """Check if file size is within limits. Returns (ok, message)."""
    max_bytes = max_mb * 1024 * 1024
    if file_size <= 0:
        return False, "Empty file"
    if file_size > max_bytes:
        mb = file_size / 1048576
        return False, f"File too large ({mb:.1f} MB, max {max_mb} MB)"
    return True, "OK"


# ---- Username / display name format ----

def is_valid_username(username: str) -> Tuple[bool, str]:
    """Check if username is valid format."""
    if not username or not username.strip():
        return False, "Username cannot be empty"
    if len(username) < 2:
        return False, "Username must be at least 2 characters"
    if len(username) > 50:
        return False, "Username too long (max 50 characters)"
    return True, "OK"


def validate_room_name(name: str) -> Tuple[bool, str]:
    """Validate room name."""
    if not name or not name.strip():
        return False, "Room name cannot be empty"
    if len(name) < 1:
        return False, "Room name must be at least 1 character"
    if len(name) > 100:
        return False, "Room name too long (max 100 characters)"
    return True, "OK"


# ---- Rate limiting helpers ----

def parse_rate_limit(rate_str: str) -> int:
    """Parse a rate limit string like '100/h' or '10/m' into max requests."""
    rate_str = rate_str.strip().lower()
    match = re.match(r"(\d+)\s*/([smhd])", rate_str)
    if not match:
        raise ValueError(f"Invalid rate limit format: {rate_str}")

    count = int(match.group(1))
    unit = match.group(2)
    multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    return count * multipliers.get(unit, 1)
