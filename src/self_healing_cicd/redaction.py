from __future__ import annotations

import re

_ASSIGNMENT_SECRET = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|token|password|passwd|secret|client[_-]?secret)"
    r"(\s*[:=]\s*)(\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;]+)"
)
_BEARER_SECRET = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]+")
_PROVIDER_SECRET = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})\b"
)
_TRUNCATION_MARKER = "[earlier log content truncated]\\n"


def sanitize_log(text: str, *, max_chars: int = 12_000) -> str:
    if max_chars <= len(_TRUNCATION_MARKER):
        raise ValueError("max_chars is too small to include the truncation marker")

    sanitized = _BEARER_SECRET.sub(r"\1 [REDACTED]", text)
    sanitized = _ASSIGNMENT_SECRET.sub(r"\1\2[REDACTED]", sanitized)
    sanitized = _PROVIDER_SECRET.sub("[REDACTED]", sanitized)

    if len(sanitized) <= max_chars:
        return sanitized

    tail_length = max_chars - len(_TRUNCATION_MARKER)
    return _TRUNCATION_MARKER + sanitized[-tail_length:]