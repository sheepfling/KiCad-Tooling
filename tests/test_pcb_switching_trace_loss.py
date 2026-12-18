"""Uniform DC trace-loss bounds use resolved native widths and lengths."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_switching_loop_review import pcb_switching_loop_entries
from kicad_tooling.hwrepo.pcb_switching_trace_loss import SwitchingTraceLossScope
from tests.design_lint_fixtures.pcb_switching_loop import routed_mapping, routed_snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _scope(drop: float) -> SwitchingTraceLossScope:
    return SwitchingTraceLossScope(
        maximum_current_a=1,
        minimum_finished_thickness_um=35,
        maximum_resistivity_nanoohm_m=20,
        maximum_drop_v=drop,
        basis="Synthetic uniform copper and current",
    )


def test_trace_loss_uses_series_widths_and_length() -> None:
    scope = _scope(0.001)
    assert scope.satisfied((999_999,), (1_000_000,))
    assert not scope.satisfied((999_999,), (100_000,))
    assert not scope.satisfied((999_999, 999_999), (1_000_000, 100_000))
    assert not scope.satisfied((1,), ())
    assert scope.resistance_bound((-1,), (1,)) is None
    assert (
        scope.measurement_text((999_999,), (1_000_000,))
        == "0.000571429 ohm, 0.000571429 V, 0.000571429 W"
    )


@pytest.mark.parametrize(("drop", "failed"), [(1, False), (0.000001, True)])
def test_resolved_trace_loss_is_reviewed(drop: float, failed: bool) -> None:
    spec = routed_mapping()
    requirement = spec.requirements[0]
    edge = requirement.route_edges[0].model_copy(update={"trace_loss_scope": _scope(drop)})
    requirement = requirement.model_copy(
        update={"route_edges": (edge, *requirement.route_edges[1:])}
    )
    spec = spec.model_copy(update={"requirements": (requirement,)})
    entry = pcb_switching_loop_entries(spec, routed_snapshot())[0]
    assert entry.route_edges[0].track_widths_nm
    assert any("exceeds the reviewed uniform DC loss" in issue for issue in entry.issues) == failed


def test_loss_scope_requires_limit() -> None:
    with pytest.raises(ValidationError):
        SwitchingTraceLossScope.model_validate({**_scope(1).model_dump(), "maximum_drop_v": None})


def test_fabrication_width_loss_reduces_conducting_area() -> None:
    base = _scope(0.001)
    narrowed = SwitchingTraceLossScope.model_validate(
        {
            **base.model_dump(),
            "maximum_width_loss_nm": 500_000,
            "width_loss_basis": "Synthetic total width loss",
        }
    )
    assert base.satisfied((999_999,), (1_000_000,))
    assert not narrowed.satisfied((999_999,), (1_000_000,))
    assert narrowed.resistance_bound((1,), (500_000,)) is None
    with pytest.raises(ValidationError):
        SwitchingTraceLossScope.model_validate({**base.model_dump(), "maximum_width_loss_nm": 1})


def test_reviewed_current_density_boundary() -> None:
    scope = SwitchingTraceLossScope.model_validate(
        {
            **_scope(1).model_dump(),
            "maximum_current_density_a_per_mm2": 100,
            "current_density_basis": "Synthetic uniform DC limit",
        }
    )
    # 1 mm × 35 µm = 0.035 mm², giving 3.5 A at 100 A/mm².
    assert scope.model_copy(update={"maximum_current_a": 3.5}).satisfied((1,), (1_000_000,))
    assert not scope.model_copy(update={"maximum_current_a": 3.500001}).satisfied(
        (1,), (1_000_000,)
    )
    with pytest.raises(ValidationError):
        SwitchingTraceLossScope.model_validate(
            {**scope.model_dump(), "current_density_basis": None}
        )


def test_combined_screen_reports_density_and_loss_bounds() -> None:
    scope = SwitchingTraceLossScope.model_validate(
        {
            **_scope(1).model_dump(),
            "maximum_current_density_a_per_mm2": 100,
            "current_density_basis": "Synthetic uniform DC limit",
        }
    )
    report = scope.measurement_text((999_999,), (1_000_000,))
    assert report == "28.5714 A/mm², 0.000571429 ohm, 0.000571429 V, 0.000571429 W"
    assert scope.measurement_text((0,), (1_000_000,)) == "unavailable"


@pytest.mark.design_lint
def test_density_only_scope_requires_basis_and_checks_finished_width() -> None:
    data = {
        **_scope(1).model_dump(),
        "maximum_drop_v": None,
        "maximum_current_density_a_per_mm2": 100,
        "current_density_basis": "Synthetic reviewed density limit",
        "maximum_current_a": 3.5,
    }
    scope = SwitchingTraceLossScope.model_validate(data)
    assert scope.satisfied((1_000_000,), (1_000_000,))
    assert not scope.satisfied((1_000_000,), (999_999,))
    with pytest.raises(ValidationError):
        SwitchingTraceLossScope.model_validate({**data, "current_density_basis": None})
    with pytest.raises(ValidationError):
        SwitchingTraceLossScope.model_validate({**data, "maximum_current_density_a_per_mm2": None})


@pytest.mark.parametrize(("current", "failed"), [(0.875, False), (0.875001, True)])
def test_density_only_scope_reaches_switching_loop_review(current: float, failed: bool) -> None:
    spec = routed_mapping()
    requirement = spec.requirements[0]
    scope = SwitchingTraceLossScope(
        maximum_current_a=current,
        minimum_finished_thickness_um=35,
        maximum_current_density_a_per_mm2=100,
        current_density_basis="Synthetic reviewed density limit",
        basis="Synthetic uniform copper and current",
    )
    edge = requirement.route_edges[0].model_copy(update={"trace_loss_scope": scope})
    requirement = requirement.model_copy(
        update={"route_edges": (edge, *requirement.route_edges[1:])}
    )
    spec = spec.model_copy(update={"requirements": (requirement,)})
    entry = pcb_switching_loop_entries(spec, routed_snapshot())[0]
    assert any("exceeds the reviewed uniform DC loss" in issue for issue in entry.issues) == failed


def test_density_only_needs_no_resistivity_but_loss_limits_do() -> None:
    data = {
        "maximum_current_a": 3.5,
        "minimum_finished_thickness_um": 35,
        "maximum_current_density_a_per_mm2": 100,
        "current_density_basis": "Synthetic reviewed density limit",
        "basis": "Synthetic finished copper",
    }
    scope = SwitchingTraceLossScope.model_validate(data)
    assert scope.satisfied((1,), (1_000_000,))
    assert not scope.satisfied((1,), (999_999,))
    assert scope.measurement_text((1,), (1_000_000,)) == "100 A/mm²"
    assert scope.measurement_text((), ()) == "unavailable"
    for limit in ("maximum_drop_v", "maximum_loss_w"):
        with pytest.raises(ValidationError, match="requires maximum resistivity"):
            SwitchingTraceLossScope.model_validate({**data, limit: 1})
