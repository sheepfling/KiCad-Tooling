"""Keep connector evidence replay in its focused owner."""

import inspect
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import connector_coverage, connector_coverage_replay

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def test_connector_replay_has_one_owner_and_compatibility_export() -> None:
    replay = connector_coverage_replay.source_matched_connector_pin_evidence
    assert connector_coverage.source_matched_connector_pin_evidence is replay
    assert replay.__module__ == connector_coverage_replay.__name__
    for module in (connector_coverage, connector_coverage_replay):
        source = inspect.getsourcefile(module)
        assert source is not None
        assert len(Path(source).read_text().splitlines()) < 500
