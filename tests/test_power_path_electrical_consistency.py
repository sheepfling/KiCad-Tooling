"""Mapped paths and electrical contracts must agree on exact pin assignments."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.power_path_electrical_consistency import (
    validate_power_path_electrical_consistency,
)
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("conflict", (False, True))
def test_path_and_grounding_assignments_agree(conflict: bool) -> None:
    mapping = power_path_map()
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER" if conflict else "VIN", ("J1.1",))),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U3.1",))),
    )
    if conflict:
        with pytest.raises(ValueError, match="grounding requirements conflict"):
            validate_power_path_electrical_consistency(mapping, contract)
    else:
        validate_power_path_electrical_consistency(mapping, contract)


@pytest.mark.parametrize("conflict", (False, True))
def test_path_respects_unconnected_pin_rules(conflict: bool) -> None:
    rule = pin_relationship_rule("terminal", "unconnected", ("FB1.1" if conflict else "U3.1",))
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))), pin_connectivity_requirement(rule)
    )
    if conflict:
        with pytest.raises(ValueError, match="required unconnected"):
            validate_power_path_electrical_consistency(power_path_map(), contract)
    else:
        validate_power_path_electrical_consistency(power_path_map(), contract)


@pytest.mark.parametrize("conflict", (False, True))
def test_loading_electrical_contract_checks_project_path_policy(
    tmp_path: Path, conflict: bool
) -> None:
    from types import SimpleNamespace
    from typing import cast

    from kicad_tooling.hwrepo.contracts import write_model
    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from kicad_tooling.hwrepo.electrical import load_analysis
    from kicad_tooling.hwrepo.project_models import ProjectConfig

    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER" if conflict else "VIN", ("J1.1",))),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U3.1",))),
    )
    write_model(tmp_path / "electrical.json", contract)
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            electrical="electrical.json",
            kind="schematic",
            project_id=contract.project_id,
            connector_reviews=(),
            design_lint=DesignLintPolicy(power_path_map=power_path_map()),
        ),
    )
    if conflict:
        with pytest.raises(ValueError, match="grounding requirements conflict"):
            load_analysis(tmp_path, config)
    else:
        assert load_analysis(tmp_path, config) == contract


@pytest.mark.parametrize("conflict", (False, True))
def test_source_edit_checks_selected_power_path_policy(tmp_path: Path, conflict: bool) -> None:
    from types import SimpleNamespace
    from unittest.mock import patch

    from kicad_tooling.hwrepo import project_source_access
    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from kicad_tooling.hwrepo.project_models import ProjectKind

    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER" if conflict else "VIN", ("J1.1",))),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U3.1",))),
    )
    manifest = SimpleNamespace(
        checks="tests/contract.json", connector_reviews=(), shared_inputs=(), kind=ProjectKind.PCB
    )
    checks = SimpleNamespace(design_lint=DesignLintPolicy(power_path_map=power_path_map()))
    with patch(
        "kicad_tooling.hwrepo.project_source_access.read_model", side_effect=(manifest, checks)
    ):
        if conflict:
            with pytest.raises(ValueError, match="grounding requirements conflict"):
                project_source_access._validate_electrical(  # pyright: ignore[reportPrivateUsage]
                    tmp_path, tmp_path, contract.project_id, contract.model_dump_json()
                )
        else:
            project_source_access._validate_electrical(  # pyright: ignore[reportPrivateUsage]
                tmp_path, tmp_path, contract.project_id, contract.model_dump_json()
            )


@pytest.mark.parametrize("open_contact", (False, True))
def test_path_cannot_use_reviewed_open_connector_contact(open_contact: bool) -> None:
    from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview

    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="power",
        pin_map={"1": "1"},
        unconnected_pin_reasons={"1": "Unused"} if open_contact else {},
    )
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U3.1",))),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U4.1",))),
    )
    if open_contact:
        with pytest.raises(ValueError, match="Unconnected"):
            validate_power_path_electrical_consistency(power_path_map(), contract, (review,))
    else:
        validate_power_path_electrical_consistency(power_path_map(), contract, (review,))
