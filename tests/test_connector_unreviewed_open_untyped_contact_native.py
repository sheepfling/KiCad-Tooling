"""Exact-version native fault/control for open free and unspecified contacts."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInventoryReview
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_open_untyped_contact import (
    RULE_ID,
    unreviewed_open_untyped_contact_candidates,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned connector native fixtures run in package acceptance",
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_untyped_open_contact_faults_and_assigned_controls_are_source_bound(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path / project,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == image
    log = HostedLog(root, f"native-open-untyped-contact-{project}")
    cases = (
        "untyped-free-open",
        "untyped-free-assigned",
        "untyped-unspecified-open",
        "untyped-unspecified-assigned",
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        config.image,
        log,
        case_names=cases,
        stage_prefix="connector-open-untyped-contact-fixture",
    )

    assert context.cases == cases
    assert_native_fixture_mounts(
        root,
        (context.scratch / "native.command.json").relative_to(root).as_posix(),
    )
    for case in context.cases:
        assert context.source_hashes[case]
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
        observed = context.observed_contracts[case, "first"]
        electrical_type = "free" if "free" in case else "unspecified"
        assert observed.component_symbols == {"J1": "Lint:PassiveContactConnector"}
        assert observed.component_pin_numbers == {"J1": ("1", "2")}
        assert observed.pin_functions == {"J1.1": "UART_TX", "J1.2": "GND"}
        assert observed.pin_electrical_types == {
            "J1.1": electrical_type,
            "J1.2": "passive",
        }
        coverage = evaluate_connector_coverage(
            observed,
            (),
            (),
            inventory_review=ConnectorInventoryReview(
                basis="Synthetic native lane reviewed the connector inventory"
            ),
        )
        findings = unreviewed_open_untyped_contact_candidates(
            observed,
            coverage,
            context.netlist_hashes[case, "first"],
        )
        if case.endswith("open"):
            assert [item.subject for item in findings] == [
                f"J1.1: open {electrical_type} connector contact is not in connector review"
            ]
            assert findings[0].evidence["native_netlist_sha256"] == (
                context.netlist_hashes[case, "first"],
            )
            assert findings[0].evidence["assigned_nets"] == ()
        else:
            assert findings == ()
