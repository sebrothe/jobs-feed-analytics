"""Tests for data transformation functions."""

import pandas as pd
import pytest

from job_skill_demand.functions.transform import (
    _standard_colnames,
    _camel_to_snake,
    _unnest_semistructured,
    _create_dim_table_from_semistructured,
)


class TestStandardColnames:
    """Tests for _standard_colnames function."""

    def test_simple_camel_case_conversion(self):
        """Test basic camelCase to snake_case conversion."""
        cols = ["businessName", "municipalCode"]
        result = _standard_colnames(cols)
        assert "business_name" in result
        assert "municipal_code" in result

    def test_already_snake_case_unchanged(self):
        """Test that snake_case columns remain unchanged."""
        cols = ["business_name", "municipal_code"]
        result = _standard_colnames(cols)
        assert "business_name" in result
        assert "municipal_code" in result

    def test_nested_column_names(self):
        """Test conversion of nested column names with dots."""
        cols = [
            "_feed_entry.uuid",
            "_feed_entry.businessName",
            "ad_content.employer.name",
        ]
        result = _standard_colnames(cols)
        assert "_feed_entry_uuid" in result
        assert "_feed_entry_business_name" in result
        assert "ad_content_employer_name" in result

    def test_duplicate_column_handling(self):
        """Test handling of duplicate column names with suffixes."""
        cols = ["title", "title"]
        result = _standard_colnames(cols)
        assert "title" in result
        assert "title_1" in result
        assert result.count("title") == 1

    def test_leading_underscore_preserved(self):
        """Test that leading underscores are preserved."""
        cols = ["_feed_entry.status", "_data"]
        result = _standard_colnames(cols)
        assert "_feed_entry_status" in result
        assert "_data" in result

    def test_uppercase_conversion(self):
        """Test conversion of uppercase letters."""
        cols = ["firstName", "lastName", "emailAddress"]
        result = _standard_colnames(cols)
        assert "first_name" in result
        assert "last_name" in result
        assert "email_address" in result

    def test_empty_list(self):
        """Test that empty list returns empty list."""
        result = _standard_colnames([])
        assert result == []

    def test_single_word_lowercase(self):
        """Test that single lowercase words remain unchanged."""
        cols = ["id", "url", "status"]
        result = _standard_colnames(cols)
        assert "id" in result
        assert "url" in result
        assert "status" in result


class TestCamelToSnake:
    """Tests for _camel_to_snake helper."""

    def test_camel_to_snake_basic(self):
        assert _camel_to_snake("firstName") == "first_name"

    def test_camel_to_snake_acronyms(self):
        assert _camel_to_snake("HTTPConnection") == "http_connection"

    def test_camel_to_snake_empty(self):
        assert _camel_to_snake("") == ""


class TestUnnestSemistructured:
    """Tests for _unnest_semistructured."""

    def test_unnest_simple_list_of_dicts(self):
        raw = '[{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]'
        result = _unnest_semistructured(raw)
        assert isinstance(result, list)
        assert result[0]["a"] == 1
        assert result[1]["b"] == "y"


class TestCreateDimTableFromSemistructured:
    """Tests for _create_dim_table_from_semistructured."""

    def test_create_dim_table_happy_path(self):
        nested = '[{"key": "v1", "value": "x"}, {"key": "v2", "value": "NULL"}]'
        df = pd.DataFrame(
            {
                "id": [1],
                "nested_col": [nested],
                "other": ["ignored"],
            }
        )

        result = _create_dim_table_from_semistructured(
            df, nest="nested_col", keys=["id"]
        )

        # Two rows from nested list
        assert len(result) == 2
        # Key column carried over
        assert "id" in result.columns
        assert set(result["id"]) == {1}
        # NULL and empty strings normalized
        assert result["value"].isna().sum() == 1

    def test_create_dim_table_missing_nest_column_raises(self):
        df = pd.DataFrame({"id": [1]})

        with pytest.raises(ValueError, match="Column 'nested_col' not found"):
            _create_dim_table_from_semistructured(df, nest="nested_col", keys=["id"])

    def test_create_dim_table_missing_key_columns_raises(self):
        nested = '[{"a": 1}]'
        df = pd.DataFrame({"nested_col": [nested]})

        with pytest.raises(ValueError, match="Missing key columns"):
            _create_dim_table_from_semistructured(df, nest="nested_col", keys=["id"])
