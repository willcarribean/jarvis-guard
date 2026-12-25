import json
import pytest

from audit import AuditLogger, Outcome
from paths import resolve_confined_dir, slugify
from policy import PolicyRegistry, RiskLevel
from safety import ConfirmationManager


def test_slugify_basic():
    assert slugify("Mon Projet ! 2026") == "mon-projet-2026"
    assert slugify("   ///   ") == "untitled"


def test_resolve_confined_dir_allows_child(tmp_path):
    res = resolve_confined_dir(tmp_path, "sub/file.txt")
    assert res == (tmp_path / "sub" / "file.txt").resolve()


def test_resolve_confined_dir_blocks_traversal(tmp_path):
    with pytest.raises(ValueError, match="hors zone autorisée"):
        resolve_confined_dir(tmp_path, "../outside.txt")


def test_resolve_confined_dir_blocks_escape_symlink(tmp_path):
    outside = tmp_path.parent / "escape_target"
    outside.mkdir(exist_ok=True)
    link = tmp_path / "bad_link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Création de symlink non autorisée sur ce système")

    with pytest.raises(ValueError, match="hors zone autorisée"):
        resolve_confined_dir(tmp_path, link / "secret.txt")


def test_policy_defaults_and_unknown_is_n3():
    pol = PolicyRegistry()
    assert pol.level_for("read_trusted") is RiskLevel.N1
    assert pol.level_for("write_code_file") is RiskLevel.N2
    assert pol.level_for("isolate_offline") is RiskLevel.N3
    assert pol.level_for("action_inconnue") is RiskLevel.N3


def test_confirmation_n1_allowed_without_callback(tmp_path):
    log = tmp_path / "audit.jsonl"
    mgr = ConfirmationManager(AuditLogger(log), PolicyRegistry())
    assert mgr.authorize("read_trusted", "notes.txt") is True
    entries = [json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines()]
    assert entries[-1]["outcome"] == Outcome.ALLOWED


def test_confirmation_n2_denied_without_callback(tmp_path):
    log = tmp_path / "audit.jsonl"
    mgr = ConfirmationManager(AuditLogger(log), PolicyRegistry())
    assert mgr.authorize("write_code_file", "app.py") is False
    entries = [json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines()]
    assert entries[-1]["outcome"] == Outcome.DENIED


def test_confirmation_n2_uses_callback(tmp_path):
    log = tmp_path / "audit.jsonl"
    seen = []

    def cb(target, level, reason):
        seen.append((target, level, reason))
        return True

    mgr = ConfirmationManager(AuditLogger(log), PolicyRegistry(), confirm_callback=cb)
    assert mgr.authorize("write_code_file", "src/index.html", "création jeu") is True
    assert seen == [("src/index.html", RiskLevel.N2, "création jeu")]


def test_audit_failure_increments_counter(tmp_path):
    bad_path = tmp_path / "dir_as_file"
    bad_path.mkdir()
    audit = AuditLogger(bad_path)
    assert audit.log("test", Outcome.ALLOWED) is False
    assert audit.failures == 1
