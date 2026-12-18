"""Direct connector coverage must not resolve duplicate reviews by input order."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    interface_record,
    inventory_review,
    observed_connector,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("reference", ("J1", "j1"))
def test_duplicate_review_is_incomplete_in_either_order(reference: str) -> None:
    mapped = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="debug-port",
        pin_map={"1": "1", "2": "2"},
        unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
    )
    excluded = ConnectorInterfaceReview(
        reference=reference, disposition="not_applicable", basis="Synthetic exclusion"
    )
    observed = observed_connector()
    for reviews in ((mapped, excluded), (excluded, mapped)):
        report = evaluate(
            observed,
            ("debug-port",),
            reviews,
            interfaces={"debug-port": interface_record()},
            interface_catalog_sha256="9" * 64,
            inventory_review=inventory_review(),
        )
        assert report.status == "INCOMPLETE"
        assert all(
            entry.status == "INCOMPLETE"
            for entry in report.entries
            if entry.reference.casefold() == "j1"
        )
        assert not source_matched_connector_pin_evidence(observed, report)


def test_duplicate_coverage_entries_cannot_supply_evidence() -> None:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="debug-port",
        pin_map={"1": "1", "2": "2"},
        unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
    )
    observed = observed_connector()
    report = evaluate(
        observed,
        ("debug-port",),
        (review,),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )
    assert source_matched_connector_pin_evidence(observed, report)
    duplicate = report.entries[0].model_copy(update={"reference": "j1"})
    for entries in ((report.entries[0], duplicate), (duplicate, report.entries[0])):
        assert not source_matched_connector_pin_evidence(
            observed, report.model_copy(update={"entries": entries})
        )
