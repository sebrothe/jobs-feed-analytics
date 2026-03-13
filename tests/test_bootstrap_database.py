"""Tests for database bootstrap pipeline."""

from unittest.mock import patch, MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from job_skill_demand.pipeline.bootstrap_database import bootstrap_database


@patch("job_skill_demand.pipeline.bootstrap_database.resources.files")
@patch("job_skill_demand.pipeline.bootstrap_database.text")
def test_bootstrap_database_creates_schemas_and_executes_ddls(mock_text, mock_files):
    con = MagicMock()

    ddl = MagicMock()
    ddl.is_file.return_value = True
    ddl.name = "table.sql"
    ddl.read_text.return_value = "CREATE TABLE test (id INT);"

    mock_files.return_value.iterdir.return_value = [ddl]

    bootstrap_database(con)

    # Called once per layer
    assert mock_files.call_count == 3
    # At least one execute per layer for schema creation + DDL
    assert con.execute.call_count >= 6


@patch("job_skill_demand.pipeline.bootstrap_database.resources.files")
@patch("job_skill_demand.pipeline.bootstrap_database.text")
def test_bootstrap_database_raises_on_ddl_error(mock_text, mock_files):
    con = MagicMock()

    ddl = MagicMock()
    ddl.is_file.return_value = True
    ddl.name = "bad_table.sql"
    ddl.read_text.return_value = "BAD SQL"

    mock_files.return_value.iterdir.return_value = [ddl]

    # Let schema creation succeed, but raise SQLAlchemyError when compiling DDL SQL
    def text_side_effect(sql):
        if sql == "BAD SQL":
            raise SQLAlchemyError("DDL failed")
        return MagicMock()

    mock_text.side_effect = text_side_effect

    with pytest.raises(RuntimeError, match="Failed executing DDL file"):
        bootstrap_database(con)


@patch("job_skill_demand.pipeline.bootstrap_database.resources.files")
@patch("job_skill_demand.pipeline.bootstrap_database.text")
def test_bootstrap_database_handles_no_ddl_files(mock_text, mock_files):
    con = MagicMock()

    # No DDL files returned for any layer
    mock_files.return_value.iterdir.return_value = []

    bootstrap_database(con)

    # One CREATE SCHEMA per layer, no DDL executions
    # We don't assert exact SQL text since it's built inside the function
    assert con.execute.call_count == 3


@patch("job_skill_demand.pipeline.bootstrap_database.resources.files")
@patch("job_skill_demand.pipeline.bootstrap_database.text")
def test_bootstrap_database_ignores_non_sql_and_handles_partial_failure(
    mock_text, mock_files
):
    con = MagicMock()

    ddl_ok = MagicMock()
    ddl_ok.is_file.return_value = True
    ddl_ok.name = "ok_table.sql"
    ddl_ok.read_text.return_value = "CREATE TABLE ok (id INT);"

    ddl_bad = MagicMock()
    ddl_bad.is_file.return_value = True
    ddl_bad.name = "bad_table.sql"
    ddl_bad.read_text.return_value = "BAD SQL"

    non_sql = MagicMock()
    non_sql.is_file.return_value = True
    non_sql.name = "readme.txt"

    # Same listing for each layer is fine; we're testing behavior, not exact counts
    mock_files.return_value.iterdir.return_value = [ddl_ok, ddl_bad, non_sql]

    def text_side_effect(sql):
        if sql == "BAD SQL":
            raise SQLAlchemyError("DDL failed")
        return MagicMock()

    mock_text.side_effect = text_side_effect

    with pytest.raises(RuntimeError, match="Failed executing DDL file 'bad_table'"):
        bootstrap_database(con)
