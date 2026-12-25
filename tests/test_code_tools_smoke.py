import pytest

from code_projects import create_code_project, read_code_file, write_code_file
from story_projects import create_story_project, list_chapters, write_chapter


def test_code_project_lifecycle(tmp_path):
    proj = create_code_project(tmp_path, "Snake Demo", kind="web_game")
    assert (proj / "project.json").is_file()

    f = write_code_file(proj, "src/index.html", "<h1>Snake</h1>")
    assert f.is_file()
    assert read_code_file(proj, "src/index.html") == "<h1>Snake</h1>"


def test_code_project_blocks_traversal(tmp_path):
    proj = create_code_project(tmp_path, "Safe App", kind="python_cli")
    with pytest.raises(ValueError, match="hors zone autorisée"):
        write_code_file(proj, "../escape.py", "print('nope')")


def test_story_project_lifecycle(tmp_path):
    proj = create_story_project(tmp_path, "Le Lézard", genre="sci-fi")
    ch = write_chapter(proj, "Chapitre 1", "# Début\n")
    assert ch.is_file()
    assert list_chapters(proj) == [ch]
