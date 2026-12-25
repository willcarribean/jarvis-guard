import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from paths import resolve_confined_dir


@dataclass(frozen=True)
class SanctuaryEntry:
    ts: str
    category: str
    status: str
    note: str = ""


class SanctuaryTracker:
    """Suivi local (JSONL) des états et événements du sanctuaire Oui-Oui."""

    def __init__(self, base_dir: Path, filename: str = "sanctuary_log.jsonl"):
        self._base_dir = Path(base_dir)
        self._log_path = resolve_confined_dir(self._base_dir, filename)

    @property
    def log_path(self) -> Path:
        return self._log_path

    def record(self, category: str, status: str, note: str = "") -> SanctuaryEntry:
        entry = SanctuaryEntry(
            ts=datetime.now(UTC).isoformat(),
            category=category.strip() or "general",
            status=status.strip() or "ok",
            note=note.strip(),
        )
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with self._log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry

    def read_all(self) -> list[SanctuaryEntry]:
        if not self._log_path.is_file():
            return []
        entries: list[SanctuaryEntry] = []
        for line in self._log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            data = json.loads(line)
            entries.append(
                SanctuaryEntry(
                    ts=data["ts"],
                    category=data["category"],
                    status=data["status"],
                    note=data.get("note", ""),
                )
            )
        return entries

    def latest_by_category(self) -> dict[str, SanctuaryEntry]:
        latest: dict[str, SanctuaryEntry] = {}
        for entry in self.read_all():
            latest[entry.category] = entry
        return latest
