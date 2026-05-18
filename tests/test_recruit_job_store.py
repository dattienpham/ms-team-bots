"""Tests for job_store — JD CRUD."""
import pytest
from agents.recruitbot import job_store


@pytest.fixture(autouse=True)
def reset_store():
    job_store.clear_all()
    yield
    job_store.clear_all()


class TestAddAndGet:
    def test_add_returns_record(self):
        r = job_store.add_job("BE-001", "Senior Backend Engineer", "JD content here")
        assert r["job_id"] == "BE-001"
        assert r["title"] == "Senior Backend Engineer"
        assert r["jd_text"] == "JD content here"
        assert "created_at" in r

    def test_get_returns_stored_record(self):
        job_store.add_job("BE-001", "Senior Backend", "JD")
        r = job_store.get_job("BE-001")
        assert r is not None
        assert r["job_id"] == "BE-001"

    def test_get_missing_returns_none(self):
        assert job_store.get_job("NONEXISTENT") is None

    def test_add_overwrites_existing(self):
        job_store.add_job("BE-001", "Old Title", "Old JD")
        job_store.add_job("BE-001", "New Title", "New JD")
        assert job_store.get_job("BE-001")["title"] == "New Title"


class TestListJobs:
    def test_list_empty(self):
        assert job_store.list_jobs() == []

    def test_list_returns_all(self):
        job_store.add_job("A", "Role A", "JD A")
        job_store.add_job("B", "Role B", "JD B")
        ids = {r["job_id"] for r in job_store.list_jobs()}
        assert ids == {"A", "B"}


class TestRemoveJob:
    def test_remove_existing(self):
        job_store.add_job("X", "Role", "JD")
        assert job_store.remove_job("X") is True
        assert job_store.get_job("X") is None

    def test_remove_missing_returns_false(self):
        assert job_store.remove_job("NONEXISTENT") is False


class TestFilePersistence:
    def test_saves_and_loads_from_file(self, tmp_path, monkeypatch):
        monkeypatch.setenv("JOB_STORE_DIR", str(tmp_path))
        job_store.add_job("P-001", "PM Role", "JD content")
        # Clear memory + reload from file
        job_store.clear_all()
        job_store._load_from_file()
        assert job_store.get_job("P-001")["title"] == "PM Role"

    def test_atomic_write_leaves_no_tmp_files(self, tmp_path, monkeypatch):
        monkeypatch.setenv("JOB_STORE_DIR", str(tmp_path))
        job_store.add_job("A-001", "Dev", "JD")
        tmp_files = list(tmp_path.glob("*.tmp"))
        assert tmp_files == [], f"Leftover tmp files: {tmp_files}"

    def test_atomic_write_jobs_json_is_valid(self, tmp_path, monkeypatch):
        import json
        monkeypatch.setenv("JOB_STORE_DIR", str(tmp_path))
        job_store.add_job("X-001", "Role X", "JD X")
        jobs_file = tmp_path / "jobs.json"
        assert jobs_file.exists()
        data = json.loads(jobs_file.read_text(encoding="utf-8"))
        assert isinstance(data, list)
        assert data[0]["job_id"] == "X-001"
