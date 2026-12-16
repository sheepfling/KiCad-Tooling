"""Verify RC capacitor function binding against pinned native exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_component_lint import component_lint_fixture_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_rc_filters import rc_filter_map

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]

FIXTURES = {
    "control": "rc-capacitor-functions-native/control.kicad_sch",
    "fault": "rc-capacitor-functions-native/fault.kicad_sch",
}
HASHES = {
    "control": "9b448db4bca6f72efbc9e2f5b025c6b17db8aea34f3511697a8c87ef5b973ce8",
    "fault": "e0fa9a08ae6600e7dc943d47dd6b5865e0a9f25a3038cfa64f9afa3236c3b756",
}


@pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch")
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RC_FILTER_FIXTURES") != "1",
    reason="native RC fixtures run in the pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_rc_capacitor_functions(tmp_path: Path, version: str) -> None:
    for case, relative in FIXTURES.items():
        source = Path(__file__).parent / "fixtures/design_lint" / relative
        assert hashlib.sha256(source.read_bytes()).hexdigest() == HASHES[case]
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "expected_capacitor_symbol": "Device:C_Polarized",
            "expected_capacitor_footprint": "Synthetic:0603",
            "expected_capacitor_signal_function": "+",
            "expected_capacitor_reference_function": "-",
            "expected_resistor_part_id": "RES-SYNTHETIC",
            "expected_capacitor_part_id": "CAP-SYNTHETIC",
        }
    )
    policy = DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)}))
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, policy, project_id="controller", kicad_version=version, image=image
    )
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=HostedLog(root, f"native-rc-functions-{version}"),
        fixture_prefix="rc-functions-fixture",
        project_id_prefix="synthetic-rc-functions",
        rule_id="filter.rc_corner_mismatch",
        fixtures=FIXTURES,
        expected_subjects={
            "control": None,
            "fault": "sensor-input: mapped first-order RC low-pass filter",
        },
        policy=policy,
    )
    for case, status, functions in (
        ("control", "COMPLETE", ("+", "-")),
        ("fault", "INCOMPLETE", ("-", "+")),
    ):
        (entry,) = reports[case].rc_filter_coverage.entries
        assert entry.status == status
        assert (entry.capacitor_signal_function, entry.capacitor_reference_function) == functions
