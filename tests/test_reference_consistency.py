"""Optional audit of an external archived release; no bundled result files."""
import os
from pathlib import Path
import pytest
from scripts.verify_results import audit


def test_archived_reference_outputs():
    external = os.environ.get("SATELLITE_SOCIOLOGY_REFERENCE_ROOT")
    if not external:
        pytest.skip("External reference archive not supplied")
    checks = audit(Path(external))
    assert len(checks) == 6
    assert all(item['status'] == 'PASS' for item in checks), checks
