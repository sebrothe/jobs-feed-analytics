import pandas as pd
import re
from typing import Dict, List, Sequence

_CAMEL_1 = re.compile(r"([A-Z]+)([A-Z][a-z])")
_CAMEL_2 = re.compile(r"([a-z])([A-Z])")

DICTS_IN_LIST_RE = r"\{[^{}]*\}"
PAIRS_IN_DICT_RE = r"'([^']+)'\s*:\s*('(?:[^'\\]|\\.)*'|[^,}]+)"


def _camel_to_snake(s: str) -> str:
    if not s:
        return s
    s = _CAMEL_1.sub(r"\1_\2", s)
    s = _CAMEL_2.sub(r"\1_\2", s)
    return s.lower()


def _standard_colnames(df_cols) -> list[str]:
    if isinstance(df_cols, pd.Index):
        df_cols = df_cols.tolist()
    return [
        _camel_to_snake(col.split(".", 1)[-1]).replace(".", "_").replace("-", "_")
        for col in df_cols
    ]


def _unnest_semistructured(str_val: str) -> List[Dict[str, str]]:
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
    return standard_colnames(missing_dfs)


# def latest_fetched_entries(df: pd.DataFrame) -> pd.DataFrame:
#     df = df.sort_values(
#         by=["uuid", "_fetched_at"], ascending=[True, False]
#     ).drop_duplicates(subset=["uuid"], keep="first")
#     return df


# def _aggregate_gold_table(df: pd.DataFrame) -> pd.DataFrame:
#     df["positioncount"] = (
#         pd.to_numeric(df["positioncount"], errors="coerce").fillna(0).astype(int)
#     )
#     df["published"] = pd.to_datetime(df["published"], errors="coerce").dt.strftime(
#         "%Y-%m-%d"
#     )
#     return (
#         df.groupby("published")
#         .agg(
#             total_vacancies=pd.NamedAgg(column="positioncount", aggfunc="sum"),
#             total_job_postings=pd.NamedAgg(column="uuid", aggfunc="nunique"),
#         )
#         .reset_index()
#         .sort_values("published", ascending=True)
#     )
