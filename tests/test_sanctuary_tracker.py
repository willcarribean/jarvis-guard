import pytest

from sanctuary_tracker import SanctuaryTracker


def test_record_and_read_entries(tmp_path):
    tracker = SanctuaryTracker(tmp_path)
    e1 = tracker.record("oui-oui", "stable", "démarrage initial")
    e2 = tracker.record("reseau", "offline", "mode isolation")
    e3 = tracker.record("oui-oui", "vigilance", "test capteur")

    all_entries = tracker.read_all()
    assert len(all_entries) == 3
    assert all_entries[0] == e1

    latest = tracker.latest_by_category()
    assert latest["oui-oui"] == e3
    assert latest["reseau"] == e2


def test_tracker_blocks_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="hors zone autorisée"):
        SanctuaryTracker(tmp_path, filename="../escape.jsonl")
