import pytest

from audit import AuditLogger
from policy import PolicyRegistry
from safety import ConfirmationManager
from tools import JarvisTools


def test_tools_odds_and_story(tmp_path):
    audit = AuditLogger(tmp_path / "audit.jsonl")
    policy = PolicyRegistry()
    safety = ConfirmationManager(audit, policy, confirm_callback=lambda t, l, r: True)
    jarvis = JarvisTools(tmp_path, audit=audit, policy=policy, safety=safety)

    summary = jarvis.analyze_odds(2.5, 0.5)
    assert summary.edge == pytest.approx(0.1)

    story_dir = jarvis.new_story("Test Story", genre="sci-fi")
    assert story_dir is not None and story_dir.is_dir()

    ch = jarvis.add_chapter(story_dir, "Chapitre 1", "# Hello")
    assert ch is not None and ch.is_file()
    assert jarvis.get_chapters(story_dir) == [ch]


def test_tools_code_write_denied_without_callback(tmp_path):
    jarvis = JarvisTools(tmp_path)  # aucun callback -> N2 refusé par défaut
    proj = jarvis.new_code_project("Demo", kind="web_game")
    assert proj is not None  # create_project est N1

    result = jarvis.save_code_file(proj, "src/index.html", "<h1>No</h1>")
    assert result is None  # write_code_file est N2 -> refusé
