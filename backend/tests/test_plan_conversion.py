"""Regression tests for atomic plan-to-contract conversion."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.database import create_connection
from app.main import create_app


def create_test_client(tmp_path: Path, monkeypatch):
    """Create an application using an isolated temporary database."""

    db_path = str(tmp_path / "plan_conversion.db")
    isolated = Settings(
        _env_file=None,
        database_path=db_path,
        flagsmith_project_id=1,
        flagsmith_environment_id="env-test",
    )

    monkeypatch.setattr("app.main.get_settings", lambda: isolated)
    monkeypatch.setattr("app.db.database.get_settings", lambda: isolated)
    get_settings.cache_clear()

    application = create_app()
    application.dependency_overrides[get_settings] = lambda: isolated

    return TestClient(application), db_path


def valid_plan_payload():
    """Return valid experiment planning input."""

    return {
        "experiment_name": "Checkout redesign",
        "description": "Test checkout conversion",
        "hypothesis": "A simpler checkout increases conversions.",
        "project_id": 1,
        "environment_id": "env-test",
        "feature_name": "checkout_redesign",
        "control_variant": "original_checkout",
        "treatment_variant": "redesigned_checkout",
        "control_allocation": 50,
        "treatment_allocation": 50,
        "primary_metric_name": "Checkout completion",
        "metric_event_name": "checkout_completed",
        "metric_definition": "Completed checkout count",
        "expected_measurement_behavior": "Completion events increase.",
        "owner": "test-owner",
    }


def test_plan_conversion_creates_contract_and_marks_plan_converted(
    tmp_path, monkeypatch
):
    """A successful conversion persists both the contract and converted plan."""

    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        create_response = client.post(
            "/api/plans",
            json=valid_plan_payload(),
        )
        assert create_response.status_code == 201

        plan_id = create_response.json()["plan_id"]

        response = client.post(f"/api/plans/{plan_id}/convert")
        assert response.status_code == 200

        data = response.json()
        assert data["already_converted"] is False
        assert data["plan"]["lifecycle_state"] == "CONVERTED"
        assert data["plan"]["contract_id"] == data["contract"]["contract_id"]

        conn = create_connection(db_path)
        try:
            contracts = conn.execute(
                "SELECT COUNT(*) FROM integrity_contracts"
            ).fetchone()[0]
            plan_row = conn.execute(
                "SELECT lifecycle_state, contract_id FROM experiment_plans "
                "WHERE plan_id = ?",
                (plan_id,),
            ).fetchone()

            assert contracts == 1
            assert plan_row["lifecycle_state"] == "CONVERTED"
            assert plan_row["contract_id"] == data["contract"]["contract_id"]
        finally:
            conn.close()


def test_repeated_plan_conversion_is_idempotent(tmp_path, monkeypatch):
    """Repeated conversion returns the existing contract."""

    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        create_response = client.post(
            "/api/plans",
            json=valid_plan_payload(),
        )
        assert create_response.status_code == 201

        plan_id = create_response.json()["plan_id"]
        endpoint = f"/api/plans/{plan_id}/convert"

        first = client.post(endpoint)
        second = client.post(endpoint)

        assert first.status_code == 200
        assert second.status_code == 200
        assert second.json()["already_converted"] is True
        assert (
            first.json()["contract"]["contract_id"]
            == second.json()["contract"]["contract_id"]
        )

        conn = create_connection(db_path)
        try:
            contracts = conn.execute(
                "SELECT COUNT(*) FROM integrity_contracts"
            ).fetchone()[0]
            assert contracts == 1
        finally:
            conn.close()


def test_failed_plan_update_rolls_back_contract_creation(
    tmp_path, monkeypatch
):
    """A failed second write must not leave a partially converted plan."""

    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        create_response = client.post(
            "/api/plans",
            json=valid_plan_payload(),
        )
        assert create_response.status_code == 201

        plan_id = create_response.json()["plan_id"]

        def fail_update(self, plan, *, commit=True):
            raise sqlite3.IntegrityError("Simulated conversion failure")

        monkeypatch.setattr(
            "app.services.planning.repository.ExperimentPlanRepository.update",
            fail_update,
        )

        response = client.post(f"/api/plans/{plan_id}/convert")
        assert response.status_code == 500

        conn = create_connection(db_path)
        try:
            contracts = conn.execute(
                "SELECT COUNT(*) FROM integrity_contracts"
            ).fetchone()[0]
            plan_row = conn.execute(
                "SELECT lifecycle_state, contract_id FROM experiment_plans "
                "WHERE plan_id = ?",
                (plan_id,),
            ).fetchone()

            assert contracts == 0
            assert plan_row["lifecycle_state"] == "VALID"
            assert plan_row["contract_id"] is None
        finally:
            conn.close()
