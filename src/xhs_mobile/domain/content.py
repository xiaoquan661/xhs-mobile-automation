from __future__ import annotations

import hashlib
import unicodedata


def normalize_comment(value: str) -> str:
    return unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n")).strip()


def content_fingerprint(value: str) -> str:
    normalized = normalize_comment(value)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
