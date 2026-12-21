import tomllib
from pathlib import Path


def test_flet_builds_bundle_the_gui_extra():
    project_file = Path(__file__).resolve().parents[1] / "pyproject.toml"
    config = tomllib.loads(project_file.read_text(encoding="utf-8"))
    gui = config["project"]["optional-dependencies"]["gui"]
    for platform in ("windows", "macos", "android"):
        assert sorted(config["tool"]["flet"][platform]["dependencies"]) == sorted(gui)
