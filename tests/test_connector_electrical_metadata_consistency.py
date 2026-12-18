"""Connector review and electrical contracts must agree on terminal metadata."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical_rating_metadata_consistency import (
    validate_rating_metadata_consistency,
)
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.electrical_contract_consistency_support import (
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("field", ("function", "electrical type", "symbol", "footprint", "part ID"))
@pytest.mark.parametrize("conflict", (False, True))
def test_connector_and_electrical_metadata_agree(field: str, conflict: bool) -> None:
    rule_fields = {
        "function": {"expected_pin_functions": {"J1.1": "TX"}},
        "electrical type": {"expected_pin_electrical_types": {"J1.1": "passive"}},
        "symbol": {"expected_component_symbols": {"J1": "Synthetic:Port"}},
        "footprint": {"expected_component_footprints": {"J1": "Synthetic:Header"}},
        "part ID": {"expected_component_part_ids": {"J1": "PART1"}},
    }
    review_fields = {
        "function": {"expected_pin_functions": {"1": "RX" if conflict else "TX"}},
        "electrical type": {
            "expected_pin_electrical_types": {"1": "input" if conflict else "passive"}
        },
        "symbol": {"expected_symbol": "Other:Port" if conflict else "Synthetic:Port"},
        "footprint": {"expected_footprint": "Other:Header" if conflict else "Synthetic:Header"},
        "part ID": {"expected_part_id": "PART2" if conflict else "PART1"},
    }
    rule = pin_relationship_rule("terminal", "assigned", ("J1.1",)).model_copy(
        update=rule_fields[field]
    )
    review = ConnectorInterfaceReview.model_validate(
        {
            "reference": "J1",
            "disposition": "interface",
            "basis": "Synthetic pinout",
            "interface_id": "uart",
            "pin_map": {"1": "1"},
            **review_fields[field],
        }
    )

    def validate() -> None:
        validate_rating_metadata_consistency(
            None, None, pin_connectivity_requirement(rule), connector_reviews=(review,)
        )

    if conflict:
        with pytest.raises(ValueError, match=f"Conflicting reviewed {field}"):
            validate()
    else:
        validate()


@pytest.mark.parametrize("conflict", (False, True))
def test_electrical_load_checks_project_connector_metadata(tmp_path: Path, conflict: bool) -> None:

    from kicad_tooling.hwrepo.contracts import write_model
    from kicad_tooling.hwrepo.electrical import load_analysis
    from tests.electrical_contract_consistency_support import (
        electrical_analysis_contract,
        grounding_requirement,
    )

    rule = pin_relationship_rule("terminal", "assigned", ("J1.1",)).model_copy(
        update={"expected_pin_functions": {"J1.1": "TX"}}
    )
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))), pin_connectivity_requirement(rule)
    ).model_copy(update={"project_id": "synthetic"})
    write_model(tmp_path / "electrical.json", contract)
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="uart",
        pin_map={"1": "1"},
        expected_pin_functions={"1": "RX" if conflict else "TX"},
    )
    from types import SimpleNamespace
    from typing import cast

    from kicad_tooling.hwrepo.project_models import ProjectConfig

    config = cast(
        ProjectConfig,
        SimpleNamespace(
            electrical="electrical.json",
            kind="schematic",
            project_id="synthetic",
            connector_reviews=(review,),
        ),
    )
    if conflict:
        with pytest.raises(ValueError, match="Conflicting reviewed function"):
            load_analysis(tmp_path, config)
    else:
        assert load_analysis(tmp_path, config) == contract


@pytest.mark.parametrize("conflict", (False, True))
def test_source_validation_checks_project_connector_metadata(
    tmp_path: Path, conflict: bool
) -> None:
    from unittest.mock import patch

    from kicad_tooling.hwrepo import project_source_access
    from tests.electrical_contract_consistency_support import (
        electrical_analysis_contract,
        grounding_requirement,
    )

    rule = pin_relationship_rule("terminal", "assigned", ("J1.1",)).model_copy(
        update={"expected_pin_functions": {"J1.1": "TX"}}
    )
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))), pin_connectivity_requirement(rule)
    ).model_copy(update={"project_id": "synthetic"})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="uart",
        pin_map={"1": "1"},
        expected_pin_functions={"1": "RX" if conflict else "TX"},
    )
    from types import SimpleNamespace

    with patch(
        "kicad_tooling.hwrepo.project_source_access.read_model",
        return_value=SimpleNamespace(connector_reviews=(review,)),
    ):
        if conflict:
            with pytest.raises(ValueError, match="Conflicting reviewed function"):
                project_source_access._validate_electrical(  # pyright: ignore[reportPrivateUsage]
                    tmp_path, tmp_path, "synthetic", contract.model_dump_json()
                )
        else:
            project_source_access._validate_electrical(  # pyright: ignore[reportPrivateUsage]
                tmp_path, tmp_path, "synthetic", contract.model_dump_json()
            )
