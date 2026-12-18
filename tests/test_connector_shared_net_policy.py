"""Reviewed connector groups must admit a common net."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


def _requirement(
    interface: str, role: str, group: str | None, allowed: tuple[str, ...]
) -> ConnectorReturnDistributionRequirement:
    return ConnectorReturnDistributionRequirement.model_validate(
        {
            "id": interface,
            "interface_id": interface,
            "minimum_signal_pin_count": 1,
            "maximum_signal_to_return_ratio": 1,
            "basis": "Synthetic reviewed group",
            f"minimum_connected_{role}_pins": 1,
            f"require_common_{role}_net": True,
            f"require_shared_{role}_net": True,
            **({"include_below_scope_in_shared_return": True} if role == "return" else {}),
            f"shared_{role}_group": group,
            f"allowed_{role}_nets": allowed,
        }
    )


@pytest.mark.parametrize("role", ["return", "supply"])
@pytest.mark.parametrize("overlap", [False, True])
def test_group_requires_intersecting_allowed_nets(role: str, overlap: bool) -> None:
    requirements = (
        _requirement("first", role, "shared", ("A", "B")),
        _requirement("second", role, "SHARED", ("B" if overlap else "C",)),
    )
    if overlap:
        assert ConnectorReturnDistributionMap(requirements=requirements)
    else:
        with pytest.raises(ValidationError, match="incompatible reviewed nets"):
            ConnectorReturnDistributionMap(requirements=requirements)


@pytest.mark.parametrize("role", ["return", "supply"])
def test_group_and_interface_names_have_separate_scopes(role: str) -> None:
    requirements = (
        _requirement("first", role, "second", ("A",)),
        _requirement("second", role, None, ("B",)),
    )
    assert ConnectorReturnDistributionMap(requirements=requirements)


@pytest.mark.parametrize("role", ["return", "supply"])
def test_exact_assignments_constrain_shared_group(role: str) -> None:
    first = _requirement("first", role, "shared", ("A", "B"))
    second = _requirement("second", role, "shared", ("A", "B"))
    requirements = tuple(
        ConnectorReturnDistributionRequirement.model_validate(
            {**item.model_dump(), f"required_{role}_pin_nets": {"1": net}}
        )
        for item, net in ((first, "A"), (second, "B"))
    )
    with pytest.raises(ValidationError, match="incompatible reviewed nets"):
        ConnectorReturnDistributionMap(requirements=requirements)


def test_optional_below_scope_return_does_not_constrain_group() -> None:
    first = _requirement("first", "return", "shared", ("A",))
    second = _requirement("second", "return", "shared", ("B",)).model_copy(
        update={"include_below_scope_in_shared_return": False}
    )
    assert ConnectorReturnDistributionMap(requirements=(first, second))
