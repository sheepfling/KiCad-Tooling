"""Source-binding regressions for typed SPI same-net candidate variants."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo.design_lint_spi_same_net_candidate_evidence import (
    SpiClockDataSameNetEvidence,
    SpiClockSelectSameNetEvidence,
    SpiDataRolesSameNetEvidence,
    SpiSameNetCandidate,
)
from kicad_tooling.hwrepo.spi_clock_data_same_net import (
    spi_clock_control_data_same_net_candidates,
)
from kicad_tooling.hwrepo.spi_control_same_net import spi_clock_chip_select_same_net_candidates
from kicad_tooling.hwrepo.spi_role_assignments import spi_role_assignment_groups
from kicad_tooling.hwrepo.spi_same_net import spi_data_input_output_same_net_candidates
from tests.design_lint_fixtures.spi_clock_control_same_net import (
    spi_clock_chip_select_same_net_netlist,
    spi_clock_control_same_net_netlist,
)
from tests.design_lint_fixtures.spi_data_same_net import spi_data_same_net_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.spi_data_input_output_same_net"


def test_each_spi_same_net_variant_retains_its_current_native_source() -> None:
    candidates = (
        spi_data_input_output_same_net_candidates(spi_data_same_net_netlist())[0],
        spi_clock_control_data_same_net_candidates(spi_clock_control_same_net_netlist())[0],
        spi_clock_chip_select_same_net_candidates(spi_clock_chip_select_same_net_netlist())[0],
    )
    expected_types = (
        SpiDataRolesSameNetEvidence,
        SpiClockDataSameNetEvidence,
        SpiClockSelectSameNetEvidence,
    )

    for candidate, expected_type in zip(candidates, expected_types, strict=True):
        assert isinstance(candidate, SpiSameNetCandidate)
        assert isinstance(candidate.source_evidence, expected_type)
        assert candidate.evidence
        assert isinstance(candidate.source_evidence.group.roles, MappingProxyType)
        with pytest.raises(ValueError, match="current native netlist"):
            replace(
                candidate.source_evidence,
                observed=candidate.source_evidence.observed.model_copy(update={"nets": {}}),
            )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_spi_data_source_rejects_case_variant_native_net_names() -> None:
    observed = spi_data_same_net_netlist()
    nets = {"SPI_DATA": ("U1.1",), "spi_data": ("U1.2",)}
    split_nets = observed.model_copy(update={"nets": nets})
    group = spi_role_assignment_groups(split_nets)[0]

    with pytest.raises(ValueError, match="same native net"):
        SpiDataRolesSameNetEvidence(
            observed=split_nets,
            group=group,
            input_data=group.roles["data_input"][0],
            output_data=group.roles["data_output"][0],
            net="SPI_DATA",
        )
