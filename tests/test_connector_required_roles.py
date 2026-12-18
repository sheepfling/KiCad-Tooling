"""Require explicit roles for reviewed connector mappings when opted in."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    interface_record,
    inventory_review,
    observed_connector,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def _evaluate(*, required: bool, classify: bool):
    observed = observed_connector()
    interface = interface_record()
    pins = tuple(
        pin.model_copy(update={"role": "return" if classify else None}) for pin in interface.pins
    )
    interface = interface.model_copy(update={"pins": pins})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="debug-port",
        pin_map={"1": "1", "2": "2"},
        unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
        require_mapped_roles=required,
    )
    return observed, evaluate(
        observed,
        ("debug-port",),
        (review,),
        interfaces={"debug-port": interface},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )


@pytest.mark.parametrize(
    ("required", "classify", "status"),
    ((False, False, "COMPLETE"), (True, False, "INCOMPLETE"), (True, True, "COMPLETE")),
)
def test_explicit_role_requirement(required: bool, classify: bool, status: str) -> None:
    observed, coverage = _evaluate(required=required, classify=classify)
    assert coverage.status == status
    assert bool(source_matched_connector_pin_evidence(observed, coverage)) == (status == "COMPLETE")
    if status == "INCOMPLETE":
        assert any("require explicit roles" in issue for issue in coverage.entries[0].issues)


def test_not_applicable_cannot_require_roles() -> None:
    with pytest.raises(ValidationError, match="Not-applicable review"):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="not_applicable",
            basis="Synthetic exclusion",
            require_mapped_roles=True,
        )
