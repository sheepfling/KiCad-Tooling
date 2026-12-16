"""Review mapped IC supply-pin coverage without inferring capacitor requirements."""

from .design_lint_ic_decoupling_coverage_evidence import (
    IcDecouplingCoverageCandidate,
    IcDecouplingCoverageEvidence,
)
from .design_lint_types import Candidate
from .ic_decoupling_coverage import unmapped_ic_decoupling_pins
from .ic_decoupling_models import IcDecouplingMap
from .netlist_contract_models import NetlistContract


def ic_decoupling_coverage_candidates(
    observed: NetlistContract, mapping: IcDecouplingMap | None
) -> tuple[Candidate, ...]:
    """Report each named supply pin without a mapped requirement or reviewed exclusion."""
    if mapping is None:
        return ()
    return tuple(
        IcDecouplingCoverageCandidate.from_source(
            IcDecouplingCoverageEvidence(observed, mapping, pin)
        )
        for pin in unmapped_ic_decoupling_pins(observed, mapping)
    )
