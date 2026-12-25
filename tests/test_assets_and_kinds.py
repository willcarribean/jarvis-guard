import pytest

from assets_tools import list_assets, resolve_asset_path, save_asset_bytes


def test_save_and_list_asset(tmp_path):
    p = save_asset_bytes(tmp_path, "image", "Hero Sprite!.PNG", b"\x89PNG")
    assert p.name == "hero-sprite.png"
    assert list_assets(tmp_path, "image") == [p]


def test_invalid_asset_kind_raises(tmp_path):
    with pytest.raises(ValueError, match="Type d'asset inconnu"):
        resolve_asset_path(tmp_path, "executable", "run.exe")


def test_asset_name_sanitized_no_traversal(tmp_path):
    p = resolve_asset_path(tmp_path, "data", "../../secret.json")
    assert p.is_relative_to(tmp_path.resolve())
    assert p.parent.name == "data"
