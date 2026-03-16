from importlib import resources


def _read_sql(name: str) -> str:
    """Read SQL query from a file in the sql resources directory.

    Loads a SQL file from src/job_skill_demand/sql/ using importlib resources.
    This allows SQL files to be packaged with the Python package.

    Args:
        name: Name of the SQL file (e.g., 'select_entries_to_fetch.sql').

    Returns:
        str: Contents of the SQL file.

    Raises:
        FileNotFoundError: If the SQL file does not exist.
    """
    return (
        resources.files("job_skill_demand.sql")
        .joinpath(name)
        .read_text(encoding="utf-8")
    )
