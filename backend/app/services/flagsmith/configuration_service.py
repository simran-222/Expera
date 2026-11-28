"""Orchestrate contract-bound Flagsmith configuration inspection."""

from app.services.flagsmith.configuration_planner import (
    FlagsmithConfigurationPlanner,
)
from app.services.flagsmith.configuration_inspector import (
    ConfigurationInspector,
)


class ConfigurationService:
    """Prepare and inspect contract-bound configuration."""

    def prepare(self, contract) -> dict:
        return FlagsmithConfigurationPlanner.prepare(contract)

    def inspect(self, contract, observed_configuration: dict) -> dict:
        plan = self.prepare(contract)
        inspection = ConfigurationInspector.inspect(
            plan, observed_configuration
        )
        return {
            "configuration_plan": plan,
            "inspection": inspection,
            "ready_for_integrity_investigation": (
                inspection["inspection_status"] == "passed"
            ),
        }

    def inspect_live(self, contract, management_client) -> dict:
        """Inspect bounded live feature state without overstating evidence."""
        plan = self.prepare(contract)
        binding = contract.flagsmith_binding

        features = management_client.list_features(binding.project_id)
        matches = [
            feature for feature in features.items
            if feature.name == binding.feature_name
        ]

        observed = {}
        evidence = {
            "feature_match_count": len(matches),
            "project_id": binding.project_id,
            "environment_id": binding.environment_id,
        }

        if len(matches) == 1:
            feature = matches[0]
            observed["feature"] = feature.name

            states = management_client.get_allowed_environment_feature_states(
                binding.project_id, binding.environment_id
            )
            state_matches = [
                state for state in states.items
                if (
                    state.feature == feature.id
                    or (
                        isinstance(state.feature, dict)
                        and state.feature.get("id") == feature.id
                    )
                )
            ]

            evidence["environment_state_match_count"] = len(state_matches)

            if len(state_matches) == 1:
                observed["enabled"] = state_matches[0].enabled

        inspection = ConfigurationInspector.inspect(plan, observed)

        return {
            "configuration_plan": plan,
            "inspection": inspection,
            "observations": observed,
            "evidence_metadata": evidence,
            "observation_source": "flagsmith_management_api",
            "read_only": True,
            "ready_for_integrity_investigation": (
                inspection["inspection_status"] == "passed"
            ),
        }
