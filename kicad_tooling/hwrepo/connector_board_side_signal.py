"""Review mapped signal contacts lacking a fitted board-side endpoint."""

from dataclasses import dataclass

from .connector_board_side_contacts import unbacked_connector_contacts
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID = "connector.signal_board_side_endpoint_missing"


@dataclass(frozen=True, slots=True)
class SignalBoardSideEvidence:
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    contact: ConnectorMappedPinEvidence

    def __post_init__(self) -> None:
        if self.contact not in unbacked_connector_contacts(
            self.observed, self.coverage, ("signal",)
        ):
            raise ValueError("Signal board-side evidence must match current source")


def project_signal_board_side(source: SignalBoardSideEvidence) -> CandidateEvidenceProjection:
    contact = source.contact
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "contact": (contact.component_pin,),
            "role": ("signal",),
            "net": contact.nets,
            "interface_pin": (contact.interface_pin_number,),
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
            "native_peers": tuple(
                sorted(set(source.observed.nets[contact.nets[0]]) - {contact.component_pin})
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class SignalBoardSideCandidate(Candidate):
    source_evidence: SignalBoardSideEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_signal_board_side(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Signal board-side candidate must match source evidence")


def connector_signal_board_side_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[SignalBoardSideCandidate, ...]:
    """Prompt for mapped signal contacts without a known fitted board endpoint."""
    if coverage is None:
        return ()
    result: list[SignalBoardSideCandidate] = []
    for contact in unbacked_connector_contacts(observed, coverage, ("signal",)):
        source = SignalBoardSideEvidence(observed, coverage, contact)
        projection = project_signal_board_side(source)
        result.append(
            SignalBoardSideCandidate(
                rule_id=RULE_ID,
                subject=f"{contact.component_pin}: no fitted board-side signal endpoint",
                message=(
                    "The mapped signal has no fitted non-connector endpoint on its native net. "
                    "Review external pass-through, test access, or a missing board connection."
                ),
                evidence=projection.evidence,
                source_evidence=source,
            )
        )
    return tuple(result)
