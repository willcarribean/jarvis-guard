import json
from dataclasses import dataclass
from datetime import datetime, UTC
from enum import StrEnum
from pathlib import Path
from threading import Lock


class Outcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"
    ERROR = "error"


@dataclass(frozen=True)
class ResolutionIssue:
    path: str
    reason: str


class AuditLogger:
    """Journalisation JSONL append-only non-levante avec compteur d'échecs."""

    def __init__(self, path: Path | None = None):
        self._path = Path(path) if path else None
        self._lock = Lock()
        self._failures = 0

    @property
    def failures(self) -> int:
        with self._lock:
            return self._failures

    def log(self, action: str, outcome: Outcome, **details: object) -> bool:
        if self._path is None:
            return True
        record = {
            "ts": datetime.now(UTC).isoformat(),
            "action": action,
            "outcome": outcome,
            **details,
        }
        with self._lock:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                return True
            except OSError:
                self._failures += 1
                return False
