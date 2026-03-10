from pathlib import Path
import os


def _find_project_root(marker: str = "pyproject.toml") -> Path:
    """Find the project root directory by searching for a marker file.

    First checks for PROJECT_ROOT environment variable. If not set, searches
    upwards from the current file's directory for the specified marker file.

    Args:
        marker: Filename to search for as project root indicator.
            Defaults to "pyproject.toml".

    Returns:
        Path: Absolute path to the project root directory.

    Raises:
        ValueError: If marker file cannot be found in current or parent
            directories.

    Examples:
        >>> root = _find_project_root()
        >>> root.name
        'jobs-feed-analytics'
    """
    env_root = os.getenv("PROJECT_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve()

    p = Path(__file__).resolve()
    for parent in (p, *p.parents):
        if (parent / marker).exists():
            return parent.resolve()

    raise ValueError("Could not find project root.")


def _validate_path(path: Path) -> Path:
    """Validate that a path exists with detailed error messages.

    Provides better error messages than pathlib's Path.exists() by showing
    exactly which directory component doesn't exist and under which parent.

    Args:
        path: Path to validate. Can be absolute or relative.

    Returns:
        Path: The resolved absolute path if it exists.

    Raises:
        FileNotFoundError: If any component of the path doesn't
            exist, with details about which part is missing.

    Examples:
        >>> _validate_path(Path("src/job_skill_demand"))
        PosixPath('/home/user/project/src/job_skill_demand')

        >>> _validate_path(Path("nonexistent/dir"))
        FileNotFoundError: 'nonexistent' could not be found in
            '/home/user/project'
    """
    cwd = Path.cwd().resolve()
    path = Path(path)
    if not path.is_absolute():
        path = (cwd / path).resolve()
    else:
        path = path.resolve()
    try:
        rel = path.relative_to(cwd)
        base = cwd
    except ValueError:
        a_parts = cwd.parts
        b_parts = path.parts
        common = []
        for ap, bp in zip(a_parts, b_parts):
            if ap != bp:
                break
            common.append(ap)
        base = Path(*common) if common else Path(path.anchor)
        rel = path.relative_to(base)

    current = base
    for part in rel.parts:
        current = current / part
        print(current)
        if not current.exists():
            raise FileNotFoundError(
                f"'{part}' could not be found in '{current.parent}'"
            )
    return path


def _list_files_by_extension(directory: Path, extension: str) -> set[Path]:
    """List all files with a specific extension in a directory.

    Recursively searches the directory for files matching the given extension.
    Returns absolute paths to all matching files.

    Args:
        directory: Directory path to search in.
        extension: File extension to match (without the dot).

    Returns:
        set[Path]: Set of absolute paths to files with the specified extension.

    Examples:
        >>> files = _list_files_by_extension(Path("src"), "py")
        >>> len(files) > 0
        True
    """
    return set(directory.glob(f"*.{extension}"))
