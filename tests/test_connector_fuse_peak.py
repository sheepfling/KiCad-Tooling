"""Connector peak withstand requires a verified fuse clearing bound."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_fuse_peak import connector_fuse_peak_check
from kicad_tooling.hwrepo.connector_fuse_peak_models import ConnectorFusePeakLimit
from kicad_tooling.hwrepo.fuse_clearing_peak_models import FuseClearingPeak
from tests.test_connector_fuse_withstand import coordinated_contacts, fuse_requirements, withstand

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def peak_fixture(limit: float):
    spec = fuse_requirements()
    fuse = spec.requirements[0]
    rating = fuse.fuse_interrupting
    assert rating is not None and rating.clearing is not None
    clearing = rating.clearing.model_copy(
        update={
            "peak": FuseClearingPeak(
                maximum_peak_current_a=100,
                basis="Synthetic let-through",
                conditions_basis="Synthetic fault",
            )
        }
    )
    fuse = fuse.model_copy(
        update={"fuse_interrupting": rating.model_copy(update={"clearing": clearing})}
    )
    contact = withstand().model_copy(
        update={
            "peak_limit": ConnectorFusePeakLimit(
                maximum_contact_peak_current_a=limit, basis="Synthetic contact peak"
            )
        }
    )
    return contact, spec.model_copy(update={"requirements": (fuse,)})


@pytest.mark.parametrize(("limit", "expected"), [(100, "PASS"), (99, "FAIL")])
def test_connector_fuse_peak(limit: float, expected: str) -> None:
    contact, fuse = peak_fixture(limit)
    result = connector_fuse_peak_check(contact, fuse, "peak", withstand_verified=True)
    assert result is not None and result.status == expected
    result = connector_fuse_peak_check(contact, fuse, "peak", withstand_verified=False)
    assert result is not None and result.status == "FAIL"


def test_peak_requires_fuse_peak_evidence() -> None:
    contact, _ = peak_fixture(100)
    result = connector_fuse_peak_check(
        contact, fuse_requirements(), "peak", withstand_verified=True
    )
    assert result is not None and result.status == "FAIL"


def test_peak_integrates_with_verified_native_path() -> None:
    contact, fuse = peak_fixture(100)
    spec, observed = coordinated_contacts()
    requirement = spec.requirements[0]
    item = requirement.contacts[0].model_copy(update={"fuse_withstand": contact})
    checks = connector_contact_rating_checks(
        spec.model_copy(
            update={"requirements": (requirement.model_copy(update={"contacts": (item,)}),)}
        ),
        observed,
        fuse,
    )
    assert next(c for c in checks if c.id.endswith("/fuse-peak")).status == "PASS"
