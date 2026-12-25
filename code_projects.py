import json
from pathlib import Path

from paths import resolve_confined_dir, slugify

ALLOWED_KINDS = {"web_game", "python_cli", "web_app", "library"}


def create_code_project(base_dir: Path, name: str, kind: str = "web_game") -> Path:
    """Crée un squelette de projet code confiné dans `base_dir`."""
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"Type de projet non supporté : {kind!r} (attendu : {sorted(ALLOWED_KINDS)})")

    slug = slugify(name)
    project_dir = resolve_confined_dir(base_dir, slug)
    (project_dir / "src").mkdir(parents=True, exist_ok=True)

    meta = {"name": name.strip() or slug, "slug": slug, "kind": kind}
    meta_path = resolve_confined_dir(project_dir, "project.json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return project_dir


def write_code_file(project_dir: Path, rel_path: str | Path, content: str) -> Path:
    """Écrit un fichier source dans `project_dir` après vérification de confinement."""
    target = resolve_confined_dir(project_dir, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def read_code_file(project_dir: Path, rel_path: str | Path) -> str:
    """Lit un fichier source confiné dans `project_dir`."""
    target = resolve_confined_dir(project_dir, rel_path)
    return target.read_text(encoding="utf-8")
