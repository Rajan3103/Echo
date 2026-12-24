"""A local record of every tool call, one JSON object per line, with secrets hidden."""
import json
import re
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
from logging import LogRecord
from pathlib import Path
from typing import Any, Iterable, Optional
from urllib.parse import urlsplit

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "logs" / "actions.jsonl"
HIDDEN = "[hidden]"

_WORDS = r"(?:pass(?:word|code|phrase|wd)?|pwd|pin|otp|cvv|token|secret|credentials?|api[ _-]?key|access[ _-]?key|private[ _-]?key|auth(?:orization)?|session(?:id)?|sig(?:nature)?)"
_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL),
    re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*"),  # JWT
    re.compile(r"\b(?:sk|pk|rk)[-_][\w-]{8,}|\bgh[pousr]_\w{16,}|\bgithub_pat_\w+|\bxox[a-z]-[\w-]+|\bAKIA[A-Z0-9]{12,}|\bAIza[\w-]{20,}"),
    re.compile(r"\bbearer\s+\S+", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),  # card numbers
]
_LABELLED = re.compile(rf"(?<![A-Za-z])({_WORDS})(\s*(?:is|=|:)\s*|\s+)(\S+)", re.IGNORECASE)
_URL = re.compile(r"https?://[^\s\"']+", re.IGNORECASE)


def _bare_url(match: re.Match) -> str:
    """Query strings and fragments often carry tokens."""
    try:
        parts = urlsplit(match[0])
        host = parts.netloc.rsplit("@", 1)[-1]
    except ValueError:
        return HIDDEN
    return f"{parts.scheme}://{host}{parts.path}" + ("?" + HIDDEN if parts.query or parts.fragment else "")


def redact(value: Any, secrets: Iterable[str] = ()) -> Any:
    """Hides anything that looks like a secret, plus the given exact strings."""
    if isinstance(value, dict):
        return {redact(str(k), secrets): HIDDEN if re.fullmatch(_WORDS, str(k), re.IGNORECASE) else redact(v, secrets)
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, secrets) for v in value]
    if not isinstance(value, str):
        return value
    for secret in sorted(filter(None, secrets), key=len, reverse=True):
        value = value.replace(secret, HIDDEN)
    value = _URL.sub(_bare_url, value)
    for pattern in _PATTERNS:
        value = pattern.sub(HIDDEN, value)
    return _LABELLED.sub(rf"\1\2{HIDDEN}", value)


class ActionLog:
    def __init__(self, path: Path = DEFAULT_PATH, secrets: Iterable[str] = ()):
        self.path = path
        self._secrets = [s for s in secrets if s]  # e.g. the OpenAI key
        self._handler: Optional[RotatingFileHandler] = None
        self._warned = False

    def set_secrets(self, secrets: Iterable[str]) -> None:
        self._secrets = [s for s in secrets if s]

    def write(self, *, secret_values: Iterable[str] = (), **entry: Any) -> None:
        entry = redact(entry, [*self._secrets, *secret_values])
        line = json.dumps({"time": datetime.now().astimezone().isoformat(timespec="seconds"), **entry},
                          ensure_ascii=False, default=str)
        try:
            if self._handler is None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self._handler = RotatingFileHandler(self.path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
                self._handler.handleError = self._failed
            self._handler.emit(LogRecord("actions", 20, "", 0, line, None, None))
        except OSError:
            self._failed()

    def _failed(self, _record: Any = None) -> None:
        if not self._warned:
            self._warned = True
            print(f"Warning: the action log can't be written to {self.path}", file=sys.stderr)

    def close(self) -> None:
        if self._handler:
            self._handler.close()
            self._handler = None
