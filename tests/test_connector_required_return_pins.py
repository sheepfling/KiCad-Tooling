"""Reviewed exact return-contact assignments, including split domains."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures.connector_return_distribution import distribution_map, observed_link
from tests.test_connector_return_distribution import lint_report

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("fault", ("none", "wrong-net", "open", "ambiguous"))
def test_exact_required_return_contact_nets(fault):
    roles = ("signal", "return", "return", "shield")
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(
        update={"required_return_pin_nets": {"2": "NET_02", "3": "NET_03"}}
    )
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = observed_link(roles)
    nets = dict(observed.nets)
    if fault in ("wrong-net", "open"):
        nets.pop("NET_03")
        if fault == "wrong-net":
            nets["WRONG"] = ("J1.3",)
    elif fault == "ambiguous":
        nets["OTHER"] = ("J1.3",)
    observed = observed.model_copy(update={"nets": nets})
    report = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=mapping),
        observed_override=observed,
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.status == (
        "COMPLETE" if fault == "none" else "INCOMPLETE" if fault == "ambiguous" else "OUT_OF_RANGE"
    )
    findings = [f for f in report.findings if f.rule_id == "connector.return_distribution"]
    assert len(findings) == int(fault != "none")
    if fault == "ambiguous":
        assert entry.issues
    elif findings:
        assert "J1.3" in findings[0].evidence["return_pin_net_mismatches"][0]


def test_required_return_pin_must_be_classified_as_return():
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(
        update={"required_return_pin_nets": {"1": "NET_01"}}
    )
    report = lint_report(
        ("signal", "return"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        ),
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.status == "INCOMPLETE"
    assert "not a return" in entry.issues[0]


def test_required_return_nets_must_match_allowed_nets():
    with pytest.raises(ValidationError):
        ConnectorReturnDistributionRequirement(
            id="test",
            interface_id="test",
            minimum_signal_pin_count=1,
            maximum_signal_to_return_ratio=2,
            minimum_connected_return_pins=1,
            allowed_return_nets=("GND",),
            required_return_pin_nets={"2": "OTHER"},
            basis="Synthetic reviewed pinout",
        )


def test_reloaded_required_return_evidence_cannot_hide_a_split():
    from kicad_tooling.hwrepo.connector_return_distribution_models import (
        ConnectorReturnDistributionEntry,
    )

    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(
        update={"required_return_pin_nets": {"2": "COMMON", "3": "COMMON"}}
    )
    report = lint_report(
        ("signal", "return", "return"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        ),
    )
    (entry,) = report.connector_return_distribution.entries
    data = entry.model_dump()
    assert ConnectorReturnDistributionEntry.model_validate(data) == entry
    with pytest.raises(ValidationError, match="mismatches must match"):
        ConnectorReturnDistributionEntry.model_validate({**data, "return_pin_net_mismatches": ()})
    with pytest.raises(ValidationError, match="evidence must cover"):
        ConnectorReturnDistributionEntry.model_validate(
            {**data, "required_return_observed_nets": {}}
        )
