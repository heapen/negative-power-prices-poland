"""Tests of the behaviour without data."""
import pytest

from src import database


@pytest.fixture
def empty_project(tmp_path, monkeypatch):
    """Use an empty folder instead of the real data and database."""
    monkeypatch.setattr(database, "CLEAN_DIR", tmp_path)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "project.db")
    return tmp_path


def test_missing_csv_leaves_no_empty_database(empty_project):
    with pytest.raises(FileNotFoundError):
        database.create_database()
    assert not (empty_project / "project.db").exists()


def test_query_without_database_does_not_create_it(empty_project):
    with pytest.raises(FileNotFoundError):
        database.run_query("SELECT 1")
    assert not (empty_project / "project.db").exists()
