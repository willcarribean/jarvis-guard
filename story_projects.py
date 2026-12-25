import json
from pathlib import Path

from paths import resolve_confined_dir, slugify


def create_story_project(base_dir: Path, title: str, *, genre: str = "fiction") -> Path:
    """Crée un dossier de projet récit confiné dans `base_dir`."""
    slug = slugify(title)
    project_dir = resolve_confined_dir(base_dir, slug)
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "chapters").mkdir(exist_ok=True)

    meta = {"title": title.strip() or slug, "slug": slug, "genre": genre}
    meta_path = resolve_confined_dir(project_dir, "story.json")
    if not meta_path.exists():
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return project_dir


def write_chapter(project_dir: Path, chapter_name: str, content: str) -> Path:
    """Écrit un chapitre Markdown dans `chapters/` en restant confiné."""
    safe_name = slugify(chapter_name)
    target = resolve_confined_dir(project_dir, Path("chapters") / f"{safe_name}.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def list_chapters(project_dir: Path) -> list[Path]:
    """Liste les chapitres triés par nom."""
    chapters_dir = resolve_confined_dir(project_dir, "chapters")
    if not chapters_dir.is_dir():
        return []
    return sorted(p for p in chapters_dir.glob("*.md") if p.is_file())
