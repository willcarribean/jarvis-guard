from pathlib import Path

from paths import resolve_confined_dir, slugify

ALLOWED_ASSET_KINDS = {"image", "audio", "font", "data", "other"}


def resolve_asset_path(base_dir: Path, kind: str, filename: str) -> Path:
    """Calcule un chemin d'asset confiné sous `base_dir/<kind>/<slug>`."""
    if kind not in ALLOWED_ASSET_KINDS:
        raise ValueError(f"Type d'asset inconnu : {kind!r} (attendu : {sorted(ALLOWED_ASSET_KINDS)})")

    raw = Path(filename)
    stem = slugify(raw.stem)
    suffix = raw.suffix.lower()
    if suffix and not suffix[1:].isalnum():
        raise ValueError(f"Extension d'asset invalide : {suffix!r}")

    return resolve_confined_dir(base_dir, Path(kind) / f"{stem}{suffix}")


def save_asset_bytes(base_dir: Path, kind: str, filename: str, data: bytes) -> Path:
    """Enregistre un asset binaire dans sa sous-catégorie confinée."""
    target = resolve_asset_path(base_dir, kind, filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


def list_assets(base_dir: Path, kind: str | None = None) -> list[Path]:
    """Liste les assets existants (optionnellement filtrés par `kind`)."""
    root = resolve_confined_dir(base_dir, kind) if kind else resolve_confined_dir(base_dir, ".")
    if not root.exists():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file())
