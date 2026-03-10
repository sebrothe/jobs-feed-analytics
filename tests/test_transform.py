"""Tests for data transformation functions."""

from job_skill_demand.functions.transform import _standard_colnames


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
