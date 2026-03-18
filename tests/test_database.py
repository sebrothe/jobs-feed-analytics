"""Tests for database functions."""

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from job_skill_demand.functions.database import (
    _validate_df,
    _register_temp_table,
    _delete_table,
    _insert_df,
    _execute_sql_merge,
    _execute_stored_sql,
)


class TestValidateDf:
    """Tests for _validate_df function."""

    @patch("job_skill_demand.functions.database._execute_stored_sql")
    def test_validate_df_success(self, mock_execute):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("id",), ("name",)]
        mock_execute.return_value = mock_result

        result = _validate_df(mock_con, "test_schema", "test_table", df)

        assert isinstance(result, list)
        assert result == ["id", "name"]

    @patch("job_skill_demand.functions.database._execute_stored_sql")
    def test_validate_df_missing_columns(self, mock_execute):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1, 2]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("id",), ("name",)]
        mock_execute.return_value = mock_result

        with pytest.raises(ValueError, match="missing required columns"):
            _validate_df(mock_con, "test_schema", "test_table", df)

    @patch("job_skill_demand.functions.database._execute_stored_sql")
    def test_validate_df_extra_columns_warns(self, mock_execute, caplog):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("id",)]
        mock_execute.return_value = mock_result

        result = _validate_df(mock_con, "test_schema", "test_table", df)

        assert result == ["id"]
        assert "extra columns" in caplog.text

    @patch("job_skill_demand.functions.database._execute_stored_sql")
    def test_validate_df_strict_extra_columns_raises(self, mock_execute):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("id",)]
        mock_execute.return_value = mock_result

        with pytest.raises(ValueError, match="extra columns not in"):
            _validate_df(
                mock_con,
                "test_schema",
                "test_table",
                df,
                strict_extra_columns=True,
            )

    def test_validate_df_empty_returns_empty_list(self, caplog):
        """Empty DataFrame should short-circuit without querying schema."""
        mock_con = MagicMock()
        df = pd.DataFrame()

        result = _validate_df(mock_con, "schema", "table", df)

        assert result == []
        assert "No data to write into" in caplog.text


class TestRegisterTempTable:
    @patch("job_skill_demand.functions.database.text")
    def test_register_temp_table_success(self, mock_text):
        mock_con = MagicMock()
        mock_con.execute.return_value = None

        df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})

        _register_temp_table(mock_con, df)

        mock_text.assert_called_once()
        mock_con.execute.assert_called_once()


class TestDeleteTable:
    """Tests for _delete_table behavior."""

    @patch("job_skill_demand.functions.database.pd.read_sql_query")
    @patch("job_skill_demand.functions.database.text")
    def test_delete_table_with_rows_deletes(self, mock_text, mock_read_sql):
        mock_con = MagicMock()
        mock_read_sql.return_value = pd.DataFrame({"nobs": [5]})

        _delete_table(mock_con, "schema", "table")

        mock_read_sql.assert_called_once()
        mock_text.assert_called_once()
        mock_con.execute.assert_called_once()

    @patch("job_skill_demand.functions.database.pd.read_sql_query")
    @patch("job_skill_demand.functions.database.text")
    def test_delete_table_empty_table_no_delete(self, mock_text, mock_read_sql):
        mock_con = MagicMock()
        mock_read_sql.return_value = pd.DataFrame({"nobs": [0]})

        _delete_table(mock_con, "schema", "table")

        mock_read_sql.assert_called_once()
        mock_con.execute.assert_not_called()


class TestInsertDf:
    """Tests for _insert_df helper."""

    @patch("job_skill_demand.functions.database._register_temp_table")
    @patch("job_skill_demand.functions.database._delete_table")
    @patch("job_skill_demand.functions.database._validate_df")
    @patch("job_skill_demand.functions.database.text")
    def test_insert_df_full_refresh(
        self, mock_text, mock_validate, mock_delete, mock_register
    ):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1], "name": ["a"]})
        mock_validate.return_value = ["id", "name"]

        _insert_df(mock_con, df, "schema", "table", full_refresh=True)

        mock_validate.assert_called_once()
        mock_delete.assert_called_once()
        mock_register.assert_called_once()
        mock_text.assert_called_once()
        mock_con.execute.assert_called_once()

    @patch("job_skill_demand.functions.database._register_temp_table")
    @patch("job_skill_demand.functions.database._delete_table")
    @patch("job_skill_demand.functions.database._validate_df")
    @patch("job_skill_demand.functions.database.text")
    def test_insert_df_without_full_refresh(
        self, mock_text, mock_validate, mock_delete, mock_register
    ):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1], "name": ["a"]})
        mock_validate.return_value = ["id", "name"]

        _insert_df(mock_con, df, "schema", "table", full_refresh=False)

        mock_validate.assert_called_once()
        mock_delete.assert_not_called()
        mock_register.assert_called_once()
        mock_text.assert_called_once()
        mock_con.execute.assert_called_once()


class TestExecuteSqlHelpers:
    """Tests for SQL execution helpers."""

    @patch("job_skill_demand.functions.database._read_sql")
    @patch("job_skill_demand.functions.database.text")
    def test_execute_stored_sql_passes_sql_and_params(self, mock_text, mock_read_sql):
        mock_con = MagicMock()
        mock_read_sql.return_value = "SELECT 1 WHERE id = :id"
        mock_text.return_value = "compiled-sql"

        _execute_stored_sql(mock_con, "query.sql", {"id": 123})

        mock_read_sql.assert_called_once_with("query.sql")
        mock_text.assert_called_once()
        mock_con.execute.assert_called_once_with("compiled-sql", {"id": 123})

    @patch("job_skill_demand.functions.database._register_temp_table")
    @patch("job_skill_demand.functions.database._read_sql")
    @patch("job_skill_demand.functions.database.text")
    def test_execute_sql_merge_replaces_placeholders(
        self, mock_text, mock_read_sql, mock_register
    ):
        mock_con = MagicMock()
        df = pd.DataFrame({"id": [1]})
        mock_read_sql.return_value = "INSERT INTO :schema.:table (id) VALUES (1);"

        _execute_sql_merge(
            mock_con,
            "merge.sql",
            df,
            temp_schema_name="temp_schema",
            temp_table_name="temp_table",
        )

        mock_register.assert_called_once()
        mock_text.assert_called_once()
        # Ensure placeholder replacement happened
        sql_arg = mock_text.call_args[0][0]
        assert ":schema" not in sql_arg
        assert ":table" not in sql_arg
        assert '"temp_schema"' in sql_arg
        assert '"temp_table"' in sql_arg
        mock_con.execute.assert_called_once()
