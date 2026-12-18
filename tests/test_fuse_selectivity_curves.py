"""Reviewed interval coverage and energy separation for series fuses."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_models import FuseClearingCurveInterval
from kicad_tooling.hwrepo.fuse_selectivity_curves import selectivity_curve_checks
from kicad_tooling.hwrepo.fuse_selectivity_models import FusePreArcingInterval, FuseSelectivity
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _spec(downstream, upstream):
    return FuseSelectivity.model_validate(
        {
            **selectivity().model_dump(),
            "downstream_intervals": tuple(
                FuseClearingCurveInterval(
                    minimum_current_a=a,
                    maximum_current_a=b,
                    maximum_total_clearing_a2s=e,
                    basis="Synthetic clearing bound",
                )
                for a, b, e in downstream
            ),
            "upstream_intervals": tuple(
                FusePreArcingInterval(
                    minimum_current_a=a,
                    maximum_current_a=b,
                    minimum_pre_arcing_a2s=e,
                    basis="Synthetic pre-arcing bound",
                )
                for a, b, e in upstream
            ),
        }
    )


@pytest.mark.parametrize(
    ("downstream", "upstream", "statuses"),
    [
        (((100, 300, 8), (300, 500, 20)), ((100, 300, 10), (300, 500, 21)), ("PASS", "FAIL")),
        (((100, 299, 8), (300, 500, 9)), ((100, 500, 10),), ("FAIL", "NOT_APPLICABLE")),
        (((100, 500, 8),), ((101, 500, 10),), ("FAIL", "NOT_APPLICABLE")),
        (((100, 200, 8), (201, 500, 9)), ((100, 500, 10),), ("FAIL", "NOT_APPLICABLE")),
        (((100, 299, 8), (299, 500, 9)), ((100, 300, 10), (300, 500, 11)), ("PASS", "PASS")),
        (((100, 500, 10),), ((100, 500, 10),), ("PASS", "FAIL")),
    ],
)
def test_interval_boundaries(downstream, upstream, statuses):
    spec = _spec(downstream, upstream)
    assert tuple(c.status for c in selectivity_curve_checks(spec, "test", True))[:2] == statuses
    assert all(c.status == "NOT_APPLICABLE" for c in selectivity_curve_checks(spec, "test", False))


def test_both_curves_and_ordered_intervals_are_required():
    with pytest.raises(ValidationError, match="both downstream and upstream"):
        _spec(((100, 500, 8),), ())
    with pytest.raises(ValidationError, match="ordered"):
        _spec(((100, 500, 8),), ((500, 100, 10),))


def test_legacy_configuration_has_no_interval_checks():
    assert not selectivity_curve_checks(selectivity(), "test", True)


@pytest.mark.parametrize(
    ("downstream", "upstream", "expected"),
    (
        (((100, 500, 10),), ((100, 500, 11),), "PASS"),
        (((100, 500, 10.1),), ((100, 500, 11),), "FAIL"),
        (((100, 500, 10),), ((100, 500, 10.9),), "FAIL"),
        (((100, 500, 9), (501, 600, 99)), ((100, 500, 12),), "PASS"),
    ),
)
def test_interval_bounds_agree_with_aggregate(downstream, upstream, expected):
    checks = selectivity_curve_checks(_spec(downstream, upstream), "test", True)
    assert (
        next(c for c in checks if c.id.endswith("/fuse-selectivity-curve-consistency")).status
        == expected
    )


def test_configured_curves_reach_electrical_checks():
    spec = _spec(((100, 250, 8), (251, 500, 9)), ((100, 500, 10),))
    rating = fuse_rating().model_copy(update={"selectivity": spec})
    checks = component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    assert (
        next(c for c in checks if c.id.endswith("/fuse-selectivity-curve-coverage")).status
        == "FAIL"
    )
    assert (
        next(c for c in checks if c.id.endswith("/fuse-selectivity-curve-energy")).status
        == "NOT_APPLICABLE"
    )
