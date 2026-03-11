"""Tests for path utilities."""

from pathlib import Path
import os

import pytest

from job_skill_demand.utils.paths import (
    _find_project_root,
    _validate_path,
    _list_files_by_extension,
)


class TestFindProjectRoot:
    def test_find_project_root_uses_env_var(self, tmp_path, monkeypatch):
        marker_root = tmp_path / "proj"
        marker_root.mkdir()
        monkeypatch.setenv("PROJECT_ROOT", str(marker_root))

        root = _find_project_root()

        assert root == marker_root.resolve()

    def test_find_project_root_walks_up_for_marker(self):
        root = _find_project_root()
        assert (root / "pyproject.toml").exists()

    def test_find_project_root_raises_when_marker_missing(self, tmp_path, monkeypatch):
        # Use an unlikely marker name to avoid collisions
        monkeypatch.delenv("PROJECT_ROOT", raising=False)
        # Ensure search starts from within a directory tree without that marker
        monkeypatch.chdir(tmp_path)

        with pytest.raises(ValueError):
            _find_project_root(marker="___definitely_no_such_marker___.marker")


class TestValidatePath:
    def test_validate_path_existing_relative(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        subdir = tmp_path / "sub" / "child"
        subdir.mkdir(parents=True)

        result = _validate_path(Path("sub/child"))

        assert result == subdir.resolve()

    def test_validate_path_missing_component_raises(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)

        with pytest.raises(FileNotFoundError) as exc:
            _validate_path(Path("does_not_exist/child"))

        assert "does_not_exist" in str(exc.value)


class TestListFilesByExtension:
    def test_list_files_by_extension_filters_correctly(self, tmp_path):
        (tmp_path / "a.sql").write_text("SELECT 1;")
        (tmp_path / "b.sql").write_text("SELECT 2;")
        (tmp_path / "c.txt").write_text("ignore")

        result = _list_files_by_extension(tmp_path, "sql")

        names = {p.name for p in result}
        assert names == {"a.sql", "b.sql"}

