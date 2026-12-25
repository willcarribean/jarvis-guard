from pathlib import Path

from assets_tools import list_assets, save_asset_bytes
from audit import AuditLogger, Outcome
from code_projects import create_code_project, read_code_file, write_code_file
from odds_math import OddsSummary, summarize_odds
from policy import PolicyRegistry
from safety import ConfirmationManager
from story_projects import create_story_project, list_chapters, write_chapter


class JarvisTools:
    """Façade unifiée reliant les outils métier au socle sécurité (audit, policy, safety)."""

    def __init__(
        self,
        workspace_dir: Path,
        *,
        audit: AuditLogger | None = None,
        policy: PolicyRegistry | None = None,
        safety: ConfirmationManager | None = None,
    ):
        self.workspace_dir = Path(workspace_dir)
        self.audit = audit or AuditLogger(self.workspace_dir / "data" / "audit.jsonl")
        self.policy = policy or PolicyRegistry()
        self.safety = safety or ConfirmationManager(self.audit, self.policy)

    # --- Math / Cotes ---
    def analyze_odds(self, odds: float, estimated_prob: float) -> OddsSummary:
        summary = summarize_odds(odds, estimated_prob)
        self.audit.log("odds_summary", Outcome.ALLOWED, odds=odds, prob=estimated_prob)
        return summary

    # --- Projets de récits ---
    def new_story(self, title: str, genre: str = "fiction") -> Path | None:
        if not self.safety.authorize("create_project", title, reason="création projet récit"):
            return None
        return create_story_project(self.workspace_dir / "stories", title, genre=genre)

    def add_chapter(self, project_dir: Path, chapter_name: str, content: str) -> Path | None:
        target = f"{project_dir.name}/chapters/{chapter_name}"
        if not self.safety.authorize("write_code_file", target, reason="écriture chapitre"):
            return None
        return write_chapter(project_dir, chapter_name, content)

    def get_chapters(self, project_dir: Path) -> list[Path]:
        if not self.safety.authorize("read_trusted", str(project_dir), reason="lecture chapitres"):
            return []
        return list_chapters(project_dir)

    # --- Projets de code ---
    def new_code_project(self, name: str, kind: str = "web_game") -> Path | None:
        if not self.safety.authorize("create_project", name, reason=f"création projet {kind}"):
            return None
        return create_code_project(self.workspace_dir / "projects", name, kind=kind)

    def save_code_file(self, project_dir: Path, rel_path: str, content: str) -> Path | None:
        target = f"{project_dir.name}/{rel_path}"
        if not self.safety.authorize("write_code_file", target, reason="écriture fichier code"):
            return None
        return write_code_file(project_dir, rel_path, content)

    def load_code_file(self, project_dir: Path, rel_path: str) -> str | None:
        if not self.safety.authorize("read_trusted", f"{project_dir.name}/{rel_path}", reason="lecture code"):
            return None
        return read_code_file(project_dir, rel_path)

    # --- Assets ---
    def save_asset(self, kind: str, filename: str, data: bytes) -> Path | None:
        if not self.safety.authorize("write_code_file", f"assets/{kind}/{filename}", reason="sauvegarde asset"):
            return None
        return save_asset_bytes(self.workspace_dir / "assets", kind, filename, data)

    def get_assets(self, kind: str | None = None) -> list[Path]:
        if not self.safety.authorize("read_trusted", f"assets/{kind or '*'}", reason="liste assets"):
            return []
        return list_assets(self.workspace_dir / "assets", kind=kind)
