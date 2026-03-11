# Test Suite

This directory contains comprehensive unit tests for the `jobs-feed-analytics` project.

## Test Structure

- `test_timestamp.py` - Tests for timestamp utility functions
- `test_transform.py` - Tests for data transformation functions
- `test_api.py` - Tests for API client functions
- `test_database.py` - Tests for database functions
- `test_feed_ingestion.py` - Tests for feed ingestion pipeline functions
- `test_transformation_pipeline.py` - Tests for bronze→silver transformation (filter_bronze_table, extract_dimension_tables, bronze_to_silver)
- `conftest.py` - Shared fixtures and configuration

By default, `pytest` runs unit tests. Integration tests are opt-in: `pytest -m integration`.

## Running Tests

### Run all tests
```bash
pytest
```

### Run tests with coverage report
```bash
pytest --cov=src/job_skill_demand --cov-report=html
```

### Run specific test file
```bash
pytest tests/test_api.py
```

### Run tests matching a pattern
```bash
pytest -k "test_fetch" -v
```

### Run only unit tests
```bash
pytest -m unit
```

### Run tests with verbose output
```bash
pytest -v
```

### Run tests and stop on first failure
```bash
pytest -x
```

## Test Markers

Tests are marked with categories:
- `@pytest.mark.unit` - Unit tests (no external dependencies)
- `@pytest.mark.integration` - Integration tests requiring database
- `@pytest.mark.api` - Tests that make API calls
- `@pytest.mark.slow` - Slow running tests

## Test Coverage

Current test coverage includes:
- ✅ Timestamp utilities
- ✅ Data transformation functions
- ✅ API authentication and HTTP functions
- ✅ Database operations
- ✅ Feed ingestion pipeline logic
- ✅ Transformation pipeline (bronze→silver: active-only, latest-per-uuid)

## Fixtures

Reusable test fixtures are defined in `conftest.py`:
- `mock_connection` - Mock SQLAlchemy connection
- `sample_dataframe` - Sample pandas DataFrame
- `sample_metadata_df` - Sample metadata DataFrame
- `sample_entry_df` - Sample entry DataFrame

## Requirements

Install testing dependencies:
```bash
pip install pytest pytest-cov pytest-mock
```

Or using poetry:
```bash
poetry add --group dev pytest pytest-cov pytest-mock
```
