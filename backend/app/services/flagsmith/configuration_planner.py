"""Structured Flagsmith configuration preparation for EXPERA."""

from dataclasses import dataclass
from typing import Any


@dataclass
class ConfigurationItem:
    key: str
    category: str
    description: str
    expected_value: Any
    status: str = "pending"
    evidence: str | None = None


class FlagsmithConfigurationPlanner:
    """Prepare a bounded configuration plan from a validated contract."""

    @staticmethod
    def prepare(contract: Any) -> dict:
        binding = contract.flagsmith_binding
        experiment = contract.experiment_definition

        items = [
            ConfigurationItem(
                key="feature",
                category="feature",
                description="Confirm the contract-bound feature exists.",
                expected_value=binding.feature_name,
            ),
            ConfigurationItem(
                key="project",
                category="project",
                description="Confirm the feature belongs to the bound project.",
                expected_value=binding.project_id,
            ),
            ConfigurationItem(
                key="environment",
                category="environment",
                description="Confirm the target environment matches the contract.",
                expected_value=binding.environment_id,
            ),
            ConfigurationItem(
                key="enabled",
                category="feature_state",
                description="Confirm the required feature state.",
                expected_value=contract.integrity_expectations.require_flag_enabled_in_environment,
            ),
            ConfigurationItem(
                key="experiment",
                category="experiment",
                description="Confirm the experiment definition and variants.",
                expected_value=experiment.model_dump(mode="json"),
            ),
        ]

        return {
            "contract_id": contract.contract_id,
            "project_id": binding.project_id,
            "environment_id": binding.environment_id,
            "feature_name": binding.feature_name,
            "configuration_status": "prepared_not_applied",
            "items": [item.__dict__ for item in items],
            "notice": (
                "Configuration preparation only. "
                "No external Flagsmith configuration was modified."
            ),
        }
