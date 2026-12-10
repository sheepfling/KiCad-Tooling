"""Review fitted SPI device inputs that share one chip-select net."""

from __future__ import annotations

from .design_lint_spi_shared_chip_select_candidate_evidence import (
    SPI_SHARED_CHIP_SELECT_RULE_ID,
    SpiSharedChipSelectCandidate,
    SpiSharedChipSelectEvidence,
    spi_shared_chip_select_net_assignments,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID = SPI_SHARED_CHIP_SELECT_RULE_ID


def spi_chip_select_inputs_share_net_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[SpiSharedChipSelectCandidate, ...]:
    """Find multiple fitted IC chip-select inputs assigned to one exact net.

    Only native input-typed pins with bounded SPI chip-select functions count.
    Driver pins are retained only to suppress groups that already contain two
    native output pins, which ERC can classify independently.
    """
    findings: list[SpiSharedChipSelectCandidate] = []
    for assignments in spi_shared_chip_select_net_assignments(observed):
        if len(assignments.display_names) != 1 or len(assignments.output_pin_keys) >= 2:
            continue
        by_reference: dict[str, list[str]] = {}
        for endpoint in assignments.input_endpoints:
            by_reference.setdefault(endpoint.reference.casefold(), []).append(endpoint.reference)
        if len(by_reference) < 2 or any(len(items) != 1 for items in by_reference.values()):
            continue

        net = assignments.display_names[0]
        source = SpiSharedChipSelectEvidence(
            observed=observed,
            netlist_sha256=netlist_sha256,
            assignments=assignments,
            net=net,
        )
        findings.append(SpiSharedChipSelectCandidate.from_source_evidence(source))
    return tuple(findings)
