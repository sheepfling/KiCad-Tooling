"""Test bounded net-label spelling review."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.schematic_net_label_typos import schematic_net_label_typo_candidates

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def _source(*names: str) -> NetlistContract:
    return NetlistContract(
        components={}, nets={name: (f"U{i}.1",) for i, name in enumerate(names, 1)}
    )


def test_one_letter_and_transposition_are_reviewed() -> None:
    for names in (("UART_TX", "UART_TY"), ("DATA_READY", "DATA_REDAY")):
        (finding,) = schematic_net_label_typo_candidates(_source(*names))
        assert finding.rule_id == "schematic.net_label_typo"
        assert set(finding.evidence) == {f"net:{name}" for name in names}


@pytest.mark.parametrize(
    "names",
    (
        ("UART_TX1", "UART_TX2"),
        ("/A/DATA_READY", "/B/DATA_REDAY"),
        ("/DATA_READY", "DATA_REDAY"),
        ("DATA_A", "data_a"),
        ("A1", "B1"),
        ("Net-(U1-Pin)", "Net-(U2-Pin)"),
        ("DATA_READY", "DATA_VALID"),
    ),
)
def test_distinct_or_unsupported_labels_are_quiet(names: tuple[str, str]) -> None:
    assert not schematic_net_label_typo_candidates(_source(*names))


def test_typo_order_is_stable() -> None:
    source = _source("DATA_READY", "DATA_REDAY", "OTHER")
    reverse = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert schematic_net_label_typo_candidates(source) == schematic_net_label_typo_candidates(
        reverse
    )


def test_typo_evidence_is_immutable_and_rejects_changed_projection() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.schematic_net_label_typo_evidence import NetLabelTypoCandidate

    observed = _source("DATA_READY", "DATA_REDAY")
    (candidate,) = schematic_net_label_typo_candidates(observed)
    assert isinstance(candidate, NetLabelTypoCandidate)
    observed.nets["DATA_READY"] = ("U3.1",)
    assert candidate.source_evidence.source.observed.nets["DATA_READY"] == ("U1.1",)
    with pytest.raises(ValueError, match="native evidence"):
        replace(candidate, evidence={"net:DATA_READY": ("U3.1",)})
