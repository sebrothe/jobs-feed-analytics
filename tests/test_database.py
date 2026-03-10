"""Tests for database functions."""

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from job_skill_demand.functions.database import (
    _validate_df,
    _register_temp_table,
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


class TestRegisterTempTable:
    @patch("job_skill_demand.functions.database.text")
    def test_register_temp_table_success(self, mock_text):
        mock_con = MagicMock()
        mock_con.execute.return_value = None

        df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})

        _register_temp_table(mock_con, df)

        mock_text.assert_called_once()
        mock_con.execute.assert_called_once()
