"""Read-only live connectivity smoke test for Flagsmith Management and Edge APIs."""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.flagsmith import run_smoke_test  # noqa: E402
from app.core.config import get_settings  # noqa: E402


def main() -> int:
    """Execute sanitized read-only Flagsmith connectivity checks."""
    get_settings.cache_clear()
    report = run_smoke_test()
    print(json.dumps(report, indent=2))
    mgmt_ok = report["management"]["connected"]
    edge_ok = report["edge"]["connected"]
    if not report["management"]["configured"] and not report["edge"]["configured"]:
        return 2
    if (report["management"]["configured"] and not mgmt_ok) or (
        report["edge"]["configured"] and not edge_ok
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
