"""SQLite repository for Experiment Integrity Contracts and validations."""

from datetime import datetime, timezone
import json
import sqlite3
from uuid import uuid4

from app.services.contracts.models import (
    ContractCreate,
    ContractLifecycleState,
    ContractRecord,
    ContractUpdate,
    ContractValidationResult,
    ValidationCheckResult,
    ValidationReadinessState,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ContractRepository:
    """Data-access layer for integrity_contracts and contract_validations tables."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @staticmethod
    def _row_to_contract(row: sqlite3.Row) -> ContractRecord:
        payload = json.loads(row["payload_json"])
        return ContractRecord(
            contract_id=row["contract_id"],
            experiment_name=row["experiment_name"],
            description=row["description"],
            version=row["version"],
            lifecycle_state=ContractLifecycleState(row["lifecycle_state"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            flagsmith_binding=payload["flagsmith_binding"],
            experiment_definition=payload["experiment_definition"],
            metrics=payload["metrics"],
            integrity_expectations=payload["integrity_expectations"],
        )

    @staticmethod
    def _row_to_validation(row: sqlite3.Row) -> ContractValidationResult:
        checks = [
            ValidationCheckResult.model_validate(item)
            for item in json.loads(row["checks_json"])
        ]
        flag_exists_raw = row["flag_exists_in_flagsmith"]
        flag_exists = None if flag_exists_raw is None else bool(flag_exists_raw)
        return ContractValidationResult(
            validation_id=row["validation_id"],
            contract_id=row["contract_id"],
            contract_version=row["contract_version"],
            readiness_state=ValidationReadinessState(row["readiness_state"]),
            validation_mode=row["validation_mode"],
            flagsmith_live_available=bool(row["flagsmith_live_available"]),
            flag_exists_in_flagsmith=flag_exists,
            validated_at=row["validated_at"],
            summary=row["summary"],
            checks=checks,
        )

    def create(
        self, data: ContractCreate, *, commit: bool = True
    ) -> ContractRecord:
        """Persist a new contract at version 1."""
        contract_id = str(uuid4())
        now = _utc_now_iso()
        payload_json = json.dumps(
            {
                "flagsmith_binding": data.flagsmith_binding.model_dump(),
                "experiment_definition": data.experiment_definition.model_dump(),
                "metrics": data.metrics.model_dump(),
                "integrity_expectations": data.integrity_expectations.model_dump(),
            }
        )
        self._conn.execute(
            """
            INSERT INTO integrity_contracts (
                contract_id, experiment_name, description, version,
                lifecycle_state, project_id, environment_id, feature_name,
                payload_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contract_id,
                data.experiment_name,
                data.description,
                1,
                data.lifecycle_state.value,
                data.flagsmith_binding.project_id,
                data.flagsmith_binding.environment_id,
                data.flagsmith_binding.feature_name,
                payload_json,
                now,
                now,
            ),
        )
        if commit:
            self._conn.commit()
        created = self.get_by_id(contract_id)
        assert created is not None
        return created

    def get_by_id(self, contract_id: str) -> ContractRecord | None:
        """Retrieve a contract by ID, or None if missing."""
        row = self._conn.execute(
            "SELECT * FROM integrity_contracts WHERE contract_id = ?",
            (contract_id,),
        ).fetchone()
        return self._row_to_contract(row) if row else None

    def find_by_feature(
        self, project_id: int, environment_id: str, feature_name: str
    ) -> ContractRecord | None:
        """Find the most recently updated contract matching a Flagsmith binding."""
        row = self._conn.execute(
            """
            SELECT * FROM integrity_contracts
            WHERE project_id = ? AND environment_id = ? AND feature_name = ?
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (project_id, environment_id, feature_name),
        ).fetchone()
        return self._row_to_contract(row) if row else None

    def list_all(self) -> list[ContractRecord]:
        """List all persisted contracts ordered by most recently updated."""
        rows = self._conn.execute(
            "SELECT * FROM integrity_contracts ORDER BY updated_at DESC"
        ).fetchall()
        return [self._row_to_contract(row) for row in rows]

    def update(self, contract_id: str, data: ContractUpdate) -> ContractRecord | None:
        """Update an existing contract and increment its version."""
        existing = self.get_by_id(contract_id)
        if existing is None:
            return None

        now = _utc_now_iso()
        new_version = existing.version + 1
        payload_json = json.dumps(
            {
                "flagsmith_binding": data.flagsmith_binding.model_dump(),
                "experiment_definition": data.experiment_definition.model_dump(),
                "metrics": data.metrics.model_dump(),
                "integrity_expectations": data.integrity_expectations.model_dump(),
            }
        )
        self._conn.execute(
            """
            UPDATE integrity_contracts
            SET experiment_name = ?,
                description = ?,
                version = ?,
                lifecycle_state = ?,
                project_id = ?,
                environment_id = ?,
                feature_name = ?,
                payload_json = ?,
                updated_at = ?
            WHERE contract_id = ?
            """,
            (
                data.experiment_name,
                data.description,
                new_version,
                data.lifecycle_state.value,
                data.flagsmith_binding.project_id,
                data.flagsmith_binding.environment_id,
                data.flagsmith_binding.feature_name,
                payload_json,
                now,
                contract_id,
            ),
        )
        self._conn.commit()
        return self.get_by_id(contract_id)

    def save_validation(
        self, result: ContractValidationResult
    ) -> ContractValidationResult:
        """Persist a contract validation result."""
        flag_exists_int: int | None = None
        if result.flag_exists_in_flagsmith is not None:
            flag_exists_int = 1 if result.flag_exists_in_flagsmith else 0

        self._conn.execute(
            """
            INSERT INTO contract_validations (
                validation_id, contract_id, contract_version, readiness_state,
                validation_mode, flagsmith_live_available, flag_exists_in_flagsmith,
                summary, checks_json, validated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.validation_id,
                result.contract_id,
                result.contract_version,
                result.readiness_state.value,
                result.validation_mode,
                1 if result.flagsmith_live_available else 0,
                flag_exists_int,
                result.summary,
                json.dumps([c.model_dump() for c in result.checks]),
                result.validated_at,
            ),
        )
        self._conn.commit()
        return result

    def list_validations(self, contract_id: str) -> list[ContractValidationResult]:
        """List all validation results for a contract, newest first."""
        rows = self._conn.execute(
            """
            SELECT * FROM contract_validations
            WHERE contract_id = ?
            ORDER BY validated_at DESC
            """,
            (contract_id,),
        ).fetchall()
        return [self._row_to_validation(row) for row in rows]

    def get_latest_validation(
        self, contract_id: str
    ) -> ContractValidationResult | None:
        """Retrieve the most recent validation result for a contract."""
        row = self._conn.execute(
            """
            SELECT * FROM contract_validations
            WHERE contract_id = ?
            ORDER BY validated_at DESC
            LIMIT 1
            """,
            (contract_id,),
        ).fetchone()
        return self._row_to_validation(row) if row else None
