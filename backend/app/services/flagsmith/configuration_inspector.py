"""Compare planned configuration requirements with observed configuration."""

from typing import Any


class ConfigurationInspector:
    """Inspect observed configuration against prepared requirements."""

    @staticmethod
    def inspect(
        configuration_plan: dict,
        observed_configuration: dict,
    ) -> dict:
        if not isinstance(configuration_plan, dict):
            raise ValueError("configuration_plan must be a dictionary.")
        if not isinstance(observed_configuration, dict):
            raise ValueError("observed_configuration must be a dictionary.")

        items = configuration_plan.get("items", [])
        if not isinstance(items, list):
            raise ValueError("configuration_plan items must be a list.")

        results = []

        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Each configuration item must be a dictionary.")
            if "key" not in item or "expected_value" not in item:
                raise ValueError("Each configuration item requires key and expected_value.")

            key = item["key"]
            expected = item["expected_value"]

            if key not in observed_configuration:
                results.append(
                    {
                        "key": key,
                        "category": item["category"],
                        "expected": expected,
                        "observed": None,
                        "status": "unverified",
                        "reason": "No observation supplied for this requirement.",
                    }
                )
                continue

            observed = observed_configuration[key]

            results.append(
                {
                    "key": key,
                    "category": item["category"],
                    "expected": expected,
                    "observed": observed,
                    "status": (
                        "pass" if observed == expected else "fail"
                    ),
                    "reason": (
                        "Observed value matches the requirement."
                        if observed == expected
                        else "Observed value differs from the requirement."
                    ),
                }
            )

        failed = [r for r in results if r["status"] == "fail"]
        unverified = [r for r in results if r["status"] == "unverified"]

        return {
            "contract_id": configuration_plan.get("contract_id"),
            "inspection_status": (
                "issues_found"
                if failed
                else "unverified"
                if unverified
                else "passed"
            ),
            "total_checks": len(results),
            "passed": sum(r["status"] == "pass" for r in results),
            "failed": len(failed),
            "unverified": len(unverified),
            "results": results,
        }
