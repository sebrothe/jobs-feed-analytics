import pandas as pd
import re
from typing import Dict, List, Sequence

_CAMEL_1 = re.compile(r"([A-Z]+)([A-Z][a-z])")
_CAMEL_2 = re.compile(r"([a-z])([A-Z])")

DICTS_IN_LIST_RE = r"\{[^{}]*\}"
PAIRS_IN_DICT_RE = r"'([^']+)'\s*:\s*('(?:[^'\\]|\\.)*'|[^,}]+)"


def _camel_to_snake(s: str) -> str:
    """Convert camelCase string to snake_case.

    Handles consecutive uppercase letters and preserves leading underscores.

    Args:
        s: Input string in camelCase format.

    Returns:
        str: String converted to snake_case.

    Examples:
        _camel_to_snake('firstName') -> 'first_name'
        _camel_to_snake('HTTPConnection') -> 'http_connection'
    """
    if not s:
        return s
    s = _CAMEL_1.sub(r"\1_\2", s)
    s = _CAMEL_2.sub(r"\1_\2", s)
    return s.lower()


def _standard_colnames(df_cols) -> list[str]:
    """Standardize DataFrame column names to snake_case with uniqueness.

    Converts column names (which may contain dots and dashes) to snake_case.
    Handles duplicate column names by appending numeric suffixes.

    Args:
        df_cols: Pandas Index or list of column names to standardize.

    Returns:
        list[str]: List of standardized column names.

    Examples:
        _standard_colnames(['firstName', 'last_name'])
        -> ['first_name', 'last_name']

        _standard_colnames(['id', 'id'])
        -> ['id', 'id_1']
    """
    if isinstance(df_cols, pd.Index):
        df_cols = df_cols.tolist()
    result: list[str] = []
    seen: set[str] = set()

    for col in df_cols:
        # snake-case the full column name and replace separators
        snake = _camel_to_snake(col).replace(".", "_").replace("-", "_")

        # ensure uniqueness by appending suffixes if needed
        if snake in seen:
            idx = 1
            new_name = f"{snake}_{idx}"
            while new_name in seen:
                idx += 1
                new_name = f"{snake}_{idx}"
            snake = new_name
        seen.add(snake)
        result.append(snake)

    return result


def _unnest_semistructured(str_val: str) -> List[Dict[str, str]]:
    """Parse a semistructured string representation of dictionaries in a list.

    Extracts dictionaries from a string representation (typically from API
    responses) and returns a list of dictionaries with string key-value pairs.

    Args:
        str_val: String containing dictionaries in list format.

    Returns:
        List[Dict[str, str]]: List of dictionaries extracted from string.

    Raises:
        ValueError: If input string is empty or None.
    """
    if not str_val:
        raise ValueError("Input string is empty or None")
    rows: List[Dict[str, str]] = []
    pat_list = re.findall(DICTS_IN_LIST_RE, str_val)
    if not pat_list:
        return rows
    for pat_dict in pat_list:
        row: Dict[str, str] = {}
        str_dict = re.findall(PAIRS_IN_DICT_RE, pat_dict)
        if not str_dict:
            continue
        for key, raw_val in str_dict:
            row[key] = raw_val.strip().strip("'")

        if row:
            rows.append(row)

    return rows


def _create_dim_table_from_semistructured(
    df: pd.DataFrame, nest: str, keys: Sequence[str]
) -> pd.DataFrame:
    """Create a dimension table from semistructured nested data.

    Unnests semistructured column data, creates a new DataFrame with
    the unnested records, and joins key columns from the original table.

    Args:
        df: Source DataFrame with nested/semistructured column.
        nest: Name of column containing semistructured data.
        keys: Sequence of column names to include as keys in output.

    Returns:
        pd.DataFrame: Dimension table with unnested records and key columns.

    Raises:
        ValueError: If any key column is missing from the DataFrame.
    """
    dim_dfs = []
    for _, row in df.iterrows():
        nested_str = row[nest]
        if not nested_str:
            continue
        unnested = _unnest_semistructured(nested_str)
        if not unnested:
            continue
        dim_df = pd.DataFrame(unnested)
        for key in keys:
            if key not in df.columns:
                raise ValueError(f"Key {key} not in DataFrame.")
            key_val = row[key]
            dim_df[key] = key_val
        dim_dfs.append(dim_df)
    dim_all_dfs = pd.concat(dim_dfs, ignore_index=True)
    dim_all_dfs["row_number"] = dim_all_dfs.index + 1
    missing_dfs = dim_all_dfs.replace("NULL", None).replace("", None)
    missing_dfs.columns = _standard_colnames(missing_dfs.columns)
    return missing_dfs
