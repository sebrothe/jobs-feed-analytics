"""Tests for utility functions."""

from unittest.mock import patch, MagicMock
from job_skill_demand.utils.sql_resources import _read_sql


class TestReadSql:
    def test_read_sql_file_success(self):
        mock_resource = MagicMock()
        mock_resource.joinpath.return_value.read_text.return_value = (
            "SELECT * FROM table WHERE id = :id"
        )

        with patch(
            "job_skill_demand.utils.sql_resources.resources.files",
            return_value=mock_resource,
        ):
            result = _read_sql("test_query.sql")

        assert result == "SELECT * FROM table WHERE id = :id"
        mock_resource.joinpath.assert_called_once_with("test_query.sql")

    def test_read_sql_multiple_files(self):
        contents = {
            "query1.sql": "SELECT * FROM table1",
            "query2.sql": "SELECT * FROM table2",
        }

        def joinpath_side_effect(name):
            mock_file = MagicMock()
            mock_file.read_text.return_value = contents[name]
            return mock_file

        mock_resource = MagicMock()
        mock_resource.joinpath.side_effect = joinpath_side_effect

        with patch(
            "job_skill_demand.utils.sql_resources.resources.files",
            return_value=mock_resource,
        ):
            for filename, content in contents.items():
                result = _read_sql(filename)
                assert result == content


class TestImportsAndModules:
    """Tests for module imports and structure."""

    def test_api_module_imports(self):
        """Test that API module imports successfully."""
        from job_skill_demand.functions import api

        assert hasattr(api, "_fetch_api_token")
        assert hasattr(api, "_load_api_token")
        assert hasattr(api, "_construct_auth_headers")
        assert hasattr(api, "_fetch_feed_url")

    def test_database_module_imports(self):
        """Test that database module imports successfully."""
        from job_skill_demand.functions import database

        assert hasattr(database, "_validate_df")
        assert hasattr(database, "_register_temp_table")
        assert hasattr(database, "_execute_sql_merge")

    def test_transform_module_imports(self):
        """Test that transform module imports successfully."""
        from job_skill_demand.functions import transform

        assert hasattr(transform, "_standard_colnames")

    def test_timestamp_module_imports(self):
        """Test that timestamp module imports successfully."""
        from job_skill_demand.utils import timestamp

        assert hasattr(timestamp, "_to_rfc1123")

    def test_feed_ingestion_module_imports(self):
        """Test that feed ingestion module imports successfully."""
        from job_skill_demand.pipeline import feed_ingestion

        assert hasattr(feed_ingestion, "ingest_feed_pages")
        assert hasattr(feed_ingestion, "ingest_feed_entries")
        assert hasattr(feed_ingestion, "latest_metadata_from_db")
