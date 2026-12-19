"""Review near-identical native net names without joining electrical nets."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.schematic_net_name_collisions import (
    schematic_net_name_collision_candidates,
)
from tests.design_lint_fixtures import coach

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def net_name_collision_fixture() -> NetlistContract:
    return NetlistContract(
        components={f"U{i}": ComponentContract(value="Synthetic", footprint="") for i in (1, 2)},
        nets={"RETURN": ("U1.1",), "return": ("U2.1",)},
    )


def test_distinct_case_only_net_names_require_review() -> None:
    (finding,) = schematic_net_name_collision_candidates(net_name_collision_fixture())
    assert finding.rule_id == "schematic.net_name_spelling_collision"
    assert finding.evidence == {"net:RETURN": ("U1.1",), "net:return": ("U2.1",)}
    assert "intentional" in finding.message


def test_distinct_names_and_native_open_sentinels_are_quiet() -> None:
    observed = net_name_collision_fixture().model_copy(
        update={
            "nets": {
                "RETURN_A": ("U1.1",),
                "RETURN_B": ("U2.1",),
                "unconnected-(U1-Pad1)": ("U1.1",),
                "UNCONNECTED-(U1-PAD1)": ("U1.1",),
            }
        }
    )
    assert not schematic_net_name_collision_candidates(observed)


def test_collision_order_is_stable() -> None:
    observed = net_name_collision_fixture()
    reversed_nets = dict(reversed(tuple(observed.nets.items())))
    assert schematic_net_name_collision_candidates(observed) == (
        schematic_net_name_collision_candidates(observed.model_copy(update={"nets": reversed_nets}))
    )


@pytest.mark.parametrize("mode,status", (("review", "REVIEW"), ("block", "FAIL"), ("off", "PASS")))
def test_collision_policy_is_project_configurable(
    mode: Literal["review", "block", "off"], status: str
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.net_name_spelling_collision",
                mode=mode,
                reason="Synthetic project naming policy",
            ),
        )
    )
    report = evaluate("synthetic-net-names", coach(net_name_collision_fixture()), policy)
    finding = next(
        item for item in report.findings if item.rule_id == "schematic.net_name_spelling_collision"
    )
    assert finding.mode == mode
    assert finding.disposition == ("RULE_OFF" if mode == "off" else "OPEN")
    if mode != "off":
        assert report.status == status


def test_collision_ignore_reopens_when_membership_changes() -> None:
    observed = net_name_collision_fixture()
    report = evaluate("synthetic-net-names", coach(observed), DesignLintPolicy())
    finding = next(
        item for item in report.findings if item.rule_id == "schematic.net_name_spelling_collision"
    )
    policy = DesignLintPolicy(
        ignores=(
            DesignLintIgnore(
                rule_id=finding.rule_id,
                fingerprint=finding.fingerprint,
                reason="Reviewed intentional separation",
            ),
        )
    )
    ignored = evaluate("synthetic-net-names", coach(observed), policy)
    assert (
        next(item for item in ignored.findings if item.rule_id == finding.rule_id).disposition
        == "IGNORED"
    )
    changed = observed.model_copy(
        update={"nets": {"RETURN": ("U1.1", "U1.2"), "return": ("U2.1",)}}
    )
    reopened = evaluate("synthetic-net-names", coach(changed), policy)
    assert (
        next(item for item in reopened.findings if item.rule_id == finding.rule_id).disposition
        == "OPEN"
    )


def test_collision_retains_immutable_native_membership() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.schematic_net_name_collision_evidence import (
        NetNameCollisionCandidate,
        NetNameCollisionEvidence,
    )
    from kicad_tooling.hwrepo.schematic_net_name_collision_scan import NetNameCollisionScan

    observed = net_name_collision_fixture()
    (candidate,) = schematic_net_name_collision_candidates(observed)
    assert isinstance(candidate, NetNameCollisionCandidate)
    assert candidate.source_evidence.scan.observed.nets["RETURN"] == ("U1.1",)
    observed.nets["RETURN"] = ("U1.2",)
    assert candidate.source_evidence.scan.observed.nets["RETURN"] == ("U1.1",)
    with pytest.raises(ValueError, match="native evidence"):
        replace(candidate, evidence={"net:RETURN": ("U1.2",)})
    changed = net_name_collision_fixture().model_copy(update={"nets": {"RETURN": ("U1.1",)}})
    with pytest.raises(ValueError, match="current native"):
        NetNameCollisionEvidence(NetNameCollisionScan(changed), ("RETURN", "return"))


def test_collision_requires_complete_name_group() -> None:
    from kicad_tooling.hwrepo.schematic_net_name_collision_evidence import NetNameCollisionEvidence
    from kicad_tooling.hwrepo.schematic_net_name_collision_scan import NetNameCollisionScan

    observed = net_name_collision_fixture().model_copy(
        update={"nets": {"RETURN": ("U1.1",), "return": ("U2.1",), " RETURN ": ("U3.1",)}}
    )
    with pytest.raises(ValueError, match="complete native name group"):
        NetNameCollisionEvidence(NetNameCollisionScan(observed), ("RETURN", "return"))


def test_collision_free_scan_does_not_copy_native_inventory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import kicad_tooling.hwrepo.schematic_net_name_collisions as module

    def unexpected_snapshot(*args: object, **kwargs: object) -> None:
        raise AssertionError("No source snapshot is needed without a collision")

    monkeypatch.setattr(module, "NetNameCollisionScan", unexpected_snapshot)
    observed = net_name_collision_fixture().model_copy(update={"nets": {"DATA": ("U1.1",)}})
    assert schematic_net_name_collision_candidates(observed) == ()
