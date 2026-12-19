"""Review explicitly named native nets with one fitted physical pin."""

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .schematic_named_single_pin_evidence import NamedSinglePinCandidate, NamedSinglePinEvidence
from .schematic_named_single_pin_scan import NamedSinglePinScan


def schematic_named_single_pin_net_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on named singleton nets with reliable physical pin evidence."""
    scan = NamedSinglePinScan(observed)
    return tuple(
        NamedSinglePinCandidate.from_source_evidence(NamedSinglePinEvidence(scan, net, pin, symbol))
        for net, (pin, symbol) in scan.members.items()
    )
