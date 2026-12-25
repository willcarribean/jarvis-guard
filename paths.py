import re
from pathlib import Path


def slugify(name: str) -> str:
    """Transforme un nom libre en identifiant de fichier/dossier sûr."""
    cleaned = name.strip().lower()
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-_")
    return cleaned or "untitled"


def resolve_confined_dir(base_dir: Path, target: str | Path) -> Path:
    """Résout un chemin et vérifie qu'il reste strictement confiné dans `base_dir`.

    Lève ValueError en cas de traversal (`..`) ou de lien symbolique sortant.
    """
    base = Path(base_dir).expanduser().resolve(strict=False)
    candidate = Path(target)
    if not candidate.is_absolute():
        candidate = base / candidate
    resolved = candidate.expanduser().resolve(strict=False)

    if not resolved.is_relative_to(base):
        raise ValueError(
            f"Chemin hors zone autorisée : {resolved} (base : {base})"
        )
    return resolved
