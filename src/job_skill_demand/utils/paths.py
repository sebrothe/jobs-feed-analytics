from pathlib import Path


def _find_project_root(
    marker: str = "pyproject.toml",
) -> Path:
    p = Path(__file__).resolve()

    while not (p / marker).exists():
        if p == p.parent:
            raise FileNotFoundError(f"Could not find a '{marker}'")
        p = p.parent

    return p


def _project_relative_path(relative: str) -> Path:
    path = (_find_project_root() / relative).resolve()
    return path


def _find_db_path() -> Path:
    return _project_relative_path("data") / "warehouse.duckdb"


def _find_env_path(env_filename: str = ".env"):
    return _find_project_root() / env_filename


def _list_files_by_extension(directory: Path, extension: str) -> set[Path]:
    return set(directory.glob(f"*.{extension}"))
