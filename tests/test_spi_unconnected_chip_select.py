"""Fault, control, policy, and stability tests for SPI chip-select coverage."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintFinding, DesignLintReport
from kicad_tooling.hwrepo.design_lint_unconnected_interface_candidate_evidence import (
    UnconnectedInterfaceCandidate,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.spi_unconnected_chip_select import (
    unconnected_spi_chip_select_function_pins,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.spi_unconnected_chip_select import (
    spi_unconnected_chip_select_netlist,
)

RULE_ID = "bus.spi_unconnected_chip_select"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(source: NetlistContract, mode: str | None = None) -> DesignLintReport:
    overrides = (
        ()
        if mode is None
        else (
            DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Exercise SPI select policy"),
        )
    )
    return evaluate("synthetic-spi-chip-select", coach(source), DesignLintPolicy(rules=overrides))


def _findings(source: NetlistContract, mode: str | None = None) -> tuple[DesignLintFinding, ...]:
    return tuple(item for item in _report(source, mode).findings if item.rule_id == RULE_ID)


def test_open_select_on_active_same_channel_has_peer_and_source_evidence() -> None:
    (finding,) = _findings(spi_unconnected_chip_select_netlist())
    assert finding.subject == "U1.1: SPI1_NSS"
    assert finding.evidence == {
        "U1.1": (),
        "active_peer_pins": ("U1.2", "U1.3"),
        "function": ("SPI1_NSS",),
        "spi_channel": ("index1",),
    }
    assert "does not establish SPI use or PCB routing" in finding.message


@pytest.mark.parametrize(
    "source",
    (
        pytest.param(
            spi_unconnected_chip_select_netlist(open_pins=("U1.1", "U1.2", "U1.3", "U1.4")),
            id="all-channels-open",
        ),
        pytest.param(
            spi_unconnected_chip_select_netlist(
                open_pins=("U1.1", "U1.2", "U1.3"),
                functions={"U1.1": "SPI1_NSS", "U1.2": "SPI1_SCK", "U1.3": "SPI0_MOSI"},
                nets={"SPI0_DATA": ("U1.3",)},
                pin_numbers={"U1": ("1", "2", "3")},
            ),
            id="other-channel-active",
        ),
        pytest.param(
            spi_unconnected_chip_select_netlist(dnp_components=("U1",)),
            id="dnp",
        ),
        pytest.param(
            spi_unconnected_chip_select_netlist(pin_numbers={"U1": ("2", "3", "4")}),
            id="select-missing-from-inventory",
        ),
        pytest.param(
            spi_unconnected_chip_select_netlist(
                open_pins=(),
                nets={"SPI1_SELECT_A": ("U1.1",), "SPI1_SELECT_B": ("U1.1", "U1.2")},
            ),
            id="select-multi-assigned",
        ),
        pytest.param(spi_unconnected_chip_select_netlist(open_pins=()), id="select-connected"),
    ),
)
def test_inactive_or_unsupported_shapes_are_quiet(source: NetlistContract) -> None:
    assert _findings(source) == ()


def test_candidate_source_is_revalidated_and_ordering_is_stable() -> None:
    source = spi_unconnected_chip_select_netlist()
    (candidate,) = unconnected_spi_chip_select_function_pins(source)
    source.nets["SPI1_CLOCK"] = ()
    with pytest.raises(ValueError, match="no longer matches its native netlist"):
        candidate.assert_current()

    original = spi_unconnected_chip_select_netlist()
    reordered = original.model_copy(
        update={
            "components": dict(reversed(tuple(original.components.items()))),
            "nets": dict(reversed(tuple(original.nets.items()))),
            "pin_functions": dict(reversed(tuple(original.pin_functions.items()))),
            "component_pin_numbers": dict(reversed(tuple(original.component_pin_numbers.items()))),
        }
    )
    assert tuple((item.subject, item.fingerprint) for item in _findings(original)) == tuple(
        (item.subject, item.fingerprint) for item in _findings(reordered)
    )


def test_review_block_off_and_exact_ignore_are_project_configurable() -> None:
    default = _findings(spi_unconnected_chip_select_netlist())[0]
    assert default.mode == "review"
    assert len(_findings(spi_unconnected_chip_select_netlist(), "review")) == 1
    assert _report(spi_unconnected_chip_select_netlist(), "block").status == "FAIL"
    assert _findings(spi_unconnected_chip_select_netlist(), "off")[0].disposition == "RULE_OFF"

    ignored = evaluate(
        "synthetic-spi-chip-select",
        coach(spi_unconnected_chip_select_netlist()),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint(
                        UnconnectedInterfaceCandidate.from_source_evidence(
                            source_evidence=unconnected_spi_chip_select_function_pins(
                                spi_unconnected_chip_select_netlist()
                            )[0],
                            subject=default.subject,
                            message=default.message,
                        )
                    ),
                    reason="Reviewed unused SPI select",
                ),
            ),
        ),
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
