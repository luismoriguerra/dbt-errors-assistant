"""
Unit tests for API routes using FastAPI TestClient with mocked database.
"""

import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from db.session import get_db


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return MagicMock()


@pytest.fixture
def client(mock_db):
    """FastAPI TestClient with the DB dependency overridden to a mock."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: mock_db
    yield TestClient(app)
    app.dependency_overrides.clear()


# ===================================================================
# GET /health
# ===================================================================


class TestHealthEndpoint:
    """Tests for the health check endpoint."""

    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


# ===================================================================
# POST /api/upload-logs
# ===================================================================


class TestUploadLogs:
    """Tests for the upload-logs endpoint."""

    def test_rejects_invalid_file_extension(self, client):
        file = io.BytesIO(b"some content")
        response = client.post(
            "/api/upload-logs",
            files={"file": ("test.csv", file, "text/csv")},
        )
        assert response.status_code == 400
        assert "Invalid file type" in response.json()["detail"]

    def test_rejects_oversized_file(self, client):
        # Create a file that exceeds the limit (default 50MB)
        with patch("api.routes.MAX_UPLOAD_BYTES", 100):
            file = io.BytesIO(b"x" * 200)
            response = client.post(
                "/api/upload-logs",
                files={"file": ("test.log", file, "text/plain")},
            )
            assert response.status_code == 413
            assert "too large" in response.json()["detail"]

    def test_accepts_log_file(self, client, mock_db):
        log_content = (
            "12:00:00  Running with dbt=1.7.0\n"
            "Done. PASS=10 WARN=0 ERROR=0 SKIP=0 TOTAL=10\n"
        )
        file = io.BytesIO(log_content.encode("utf-8"))

        with patch("api.routes.store_run", return_value=1) as mock_store:
            response = client.post(
                "/api/upload-logs",
                files={"file": ("build.log", file, "text/plain")},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["run_id"] == 1
            assert data["log_file"] == "build.log"
            mock_store.assert_called_once()

    def test_accepts_txt_file(self, client, mock_db):
        file = io.BytesIO(b"12:00:00  Running with dbt=1.7.0\n")
        with patch("api.routes.store_run", return_value=2):
            response = client.post(
                "/api/upload-logs",
                files={"file": ("output.txt", file, "text/plain")},
            )
            assert response.status_code == 200

    def test_accepts_json_file(self, client, mock_db):
        file = io.BytesIO(b'{"log": "data"}')
        with patch("api.routes.store_run", return_value=3):
            response = client.post(
                "/api/upload-logs",
                files={"file": ("output.json", file, "application/json")},
            )
            assert response.status_code == 200

    def test_handles_parse_error(self, client, mock_db):
        file = io.BytesIO(b"some content")
        with patch(
            "api.routes.parse_log_content",
            side_effect=ValueError("bad format"),
        ):
            response = client.post(
                "/api/upload-logs",
                files={"file": ("test.log", file, "text/plain")},
            )
            assert response.status_code == 422
            assert "Failed to parse" in response.json()["detail"]

    def test_handles_non_utf8_content(self, client, mock_db):
        """Non-UTF-8 bytes should not crash -- they are replaced."""
        file = io.BytesIO(b"\xff\xfe Invalid bytes")
        with patch("api.routes.store_run", return_value=4):
            response = client.post(
                "/api/upload-logs",
                files={"file": ("test.log", file, "text/plain")},
            )
            # Should not crash (either 200 or 422 from parser, not 500)
            assert response.status_code in (200, 422)


# ===================================================================
# GET /api/runs
# ===================================================================


class TestListRuns:
    """Tests for the list runs endpoint."""

    def test_returns_empty_list(self, client):
        with (
            patch("api.routes.get_runs", return_value=[]),
            patch("api.routes.get_runs_total", return_value=0),
        ):
            response = client.get("/api/runs")
            assert response.status_code == 200
            data = response.json()
            assert data["runs"] == []
            assert data["total"] == 0

    def test_returns_runs(self, client):
        mock_runs = [
            {
                "run_id": 1,
                "log_file": "build.log",
                "run_timestamp": "12:00:00",
                "dbt_target": "prod",
                "total_models": 10,
                "total_tests": 25,
                "total_pass": 20,
                "total_fail": 5,
                "total_warn": 0,
                "total_error": 5,
                "total_skip": 0,
                "execution_secs": 120.5,
                "imported_at": "2024-01-15T10:30:00",
            }
        ]
        with (
            patch("api.routes.get_runs", return_value=mock_runs),
            patch("api.routes.get_runs_total", return_value=1),
        ):
            response = client.get("/api/runs")
            assert response.status_code == 200
            data = response.json()
            assert len(data["runs"]) == 1
            assert data["runs"][0]["run_id"] == 1
            assert data["total"] == 1

    def test_pagination_params_forwarded(self, client):
        with (
            patch("api.routes.get_runs", return_value=[]) as mock_get,
            patch("api.routes.get_runs_total", return_value=0),
        ):
            client.get("/api/runs?skip=10&limit=5")
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args
            # The function receives db, skip, limit as positional/keyword args
            assert call_kwargs[1]["skip"] == 10 or call_kwargs[0][1] == 10


# ===================================================================
# GET /api/runs/{run_id}
# ===================================================================


class TestGetRunDetail:
    """Tests for the run detail endpoint."""

    def test_returns_404_for_missing_run(self, client):
        with patch("api.routes.get_run", return_value=None):
            response = client.get("/api/runs/999")
            assert response.status_code == 404
            assert "not found" in response.json()["detail"]

    def test_returns_run_detail(self, client):
        mock_run = {
            "run_id": 1,
            "log_file": "build.log",
            "run_timestamp": "12:00:00",
            "dbt_target": "prod",
            "total_models": 10,
            "total_tests": 25,
            "total_pass": 20,
            "total_fail": 5,
            "total_warn": 0,
            "total_error": 5,
            "total_skip": 0,
            "execution_secs": 120.5,
            "imported_at": "2024-01-15T10:30:00",
            "summary": {
                "by_type": [{"label": "not_null", "count": 3, "total_failing_rows": 0}],
                "by_layer": [{"label": "silver", "count": 2, "total_failing_rows": 5}],
                "by_domain": [{"label": "fact", "count": 1, "total_failing_rows": 3}],
            },
        }
        with patch("api.routes.get_run", return_value=mock_run):
            response = client.get("/api/runs/1")
            assert response.status_code == 200
            data = response.json()
            assert data["run_id"] == 1
            assert "summary" in data
            assert len(data["summary"]["by_type"]) == 1


# ===================================================================
# GET /api/runs/{run_id}/errors
# ===================================================================


class TestGetRunErrors:
    """Tests for the run errors endpoint."""

    def test_returns_404_for_missing_run(self, client):
        with patch("api.routes.run_exists", return_value=False):
            response = client.get("/api/runs/999/errors")
            assert response.status_code == 404

    def test_returns_errors(self, client):
        mock_errors = [
            {
                "result_id": 1,
                "test_name": "not_null_users_id",
                "status": "FAIL",
                "failure_count": 10,
                "duration_secs": 0.5,
                "test_type": "not_null",
                "data_layer": "silver",
                "domain": "fact",
                "model_name": "users",
                "sequence_num": 5,
                "timestamp": "12:00:05",
                "error_detail": {
                    "source_file": "models/silver/fact/schema.yml",
                    "failure_config": "configured to fail if != 0",
                    "compiled_sql": "SELECT * FROM ...",
                    "error_message": "Got 10 results",
                },
            }
        ]
        with (
            patch("api.routes.run_exists", return_value=True),
            patch("api.routes.get_run_errors", return_value=mock_errors),
        ):
            response = client.get("/api/runs/1/errors")
            assert response.status_code == 200
            data = response.json()
            assert data["run_id"] == 1
            assert len(data["errors"]) == 1
            assert data["errors"][0]["error_detail"]["compiled_sql"] == "SELECT * FROM ..."

    def test_filters_forwarded(self, client):
        with (
            patch("api.routes.run_exists", return_value=True),
            patch("api.routes.get_run_errors", return_value=[]) as mock_errors,
        ):
            client.get(
                "/api/runs/1/errors?status=FAIL&test_type=not_null&data_layer=silver&domain=fact"
            )
            mock_errors.assert_called_once()
            call_kwargs = mock_errors.call_args[1]
            assert call_kwargs["status"] == "FAIL"
            assert call_kwargs["test_type"] == "not_null"
            assert call_kwargs["data_layer"] == "silver"
            assert call_kwargs["domain"] == "fact"

    def test_returns_empty_errors(self, client):
        with (
            patch("api.routes.run_exists", return_value=True),
            patch("api.routes.get_run_errors", return_value=[]),
        ):
            response = client.get("/api/runs/1/errors")
            assert response.status_code == 200
            data = response.json()
            assert data["errors"] == []
            assert data["total"] == 0
