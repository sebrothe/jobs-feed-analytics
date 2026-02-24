from pathlib import Path
import pandas as pd
import json
import logging
from typing import Any


from job_skill_demand.utils.console import _progress


logger = logging.getLogger(__name__)


def _list_files(
    folder: Path,
    file_ext: str = ".json",
    include_pat: str = "*",
    exclude_suffix: str | None = None,
) -> list[Path]:
    files = sorted(
        file
        for file in folder.glob(f"{include_pat}{file_ext}")
        if exclude_suffix is None
        or not file.name.endswith(f"{exclude_suffix}{file_ext}")
    )
    if not files:
        raise FileNotFoundError(
            f"No files with pattern {include_pat}{file_ext} found in {folder}."
        )
    return files


def _json_files_to_dataframe(
    json_files: list[Path], normalize_kwargs: dict[str, Any] | None = None
) -> pd.DataFrame:
    len_files = len(json_files)
    dfs = []
    for i, path in enumerate(json_files, start=1):
        payload = json.loads(path.read_text(encoding="utf-8"))
        normalized_payload = pd.json_normalize(payload, **(normalize_kwargs or {}))
        dfs.append(normalized_payload)
        pct = round(i * 100 / len_files, 1)
        _progress(msg=f"Loaded {i}/{len_files} ({pct} %)")
    _progress(msg="Converting to DataFrame...")
    df = pd.concat(dfs, ignore_index=True)

    final_message = f"Created DataFrame with {len(df)} rows."
    _progress(msg=final_message)
    logger.info(final_message)
    return df
