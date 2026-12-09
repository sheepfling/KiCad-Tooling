"""Review asymmetric, supported USB 2.0 D+/D- series paths."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .resistor_paths import resistance_ohms
from .usb_peer_map_identity import usb_data_interface_matches_endpoint_group
from .usb_peer_reference_types import (
    UsbPeerDataSeriesResistor,
    UsbPeerReferencePathCoverage,
    UsbPeerReferenceScan,
)

_RULE_ID: DesignLintRuleId = "bus.usb_data_pair_series_path_asymmetry"
_Asymmetry = Literal["series_topology", "nominal_resistance"]


@dataclass(frozen=True, slots=True)
class UsbDataSeriesPathAsymmetryEvidence:
    """One recognized path and its authored USB map, bound to the parent scan."""

    scan: UsbPeerReferenceScan
    path: UsbPeerReferencePathCoverage
    data_path: UsbDataPathCandidateInputs
    asymmetry: _Asymmetry

    def __post_init__(self) -> None:
        if not any(item is self.path for item in self.scan.coverage.path_entries):
            raise ValueError("USB path evidence must belong to its source scan")


def _path_asymmetry(path: UsbPeerReferencePathCoverage) -> _Asymmetry | None:
    link = path.data_link
    if (
        link.connector_signal_family != "USB 2.0 data"
        or link.phy_signal_family != "USB 2.0 data"
        or link.positive_inline_component is not None
        or link.negative_inline_component is not None
    ):
        return None
    positive = link.positive_series_resistor
    negative = link.negative_series_resistor
    if (positive is None) != (negative is None):
        return "series_topology"
    if positive is None or negative is None:
        return None
    positive_ohms = resistance_ohms(positive.value)
    negative_ohms = resistance_ohms(negative.value)
    if positive_ohms is not None and negative_ohms is not None and positive_ohms != negative_ohms:
        return "nominal_resistance"
    return None


def _has_authored_endpoint_map(
    path: UsbPeerReferencePathCoverage,
    data_path: UsbDataPathCandidateInputs,
) -> bool:
    authored_map = data_path.authored_map
    if authored_map is None:
        return False
    return any(
        usb_data_interface_matches_endpoint_group(
            interface,
            connector_reference=path.connector_reference,
            phy_reference=path.phy_reference,
            port_groups=frozenset({path.data_link.port_group}),
        )
        for interface in authored_map.interfaces
    )


def _line_observation(
    label: str,
    connector_pins: tuple[str, ...],
    phy_pins: tuple[str, ...],
    connector_net: str,
    phy_net: str,
    resistor: UsbPeerDataSeriesResistor | None,
) -> str:
    pins = f"{', '.join(connector_pins)} / {', '.join(phy_pins)}"
    if resistor is None:
        return f"{label}: direct {pins}={connector_net}"
    return (
        f"{label}: {pins}={connector_net} to {phy_net} through "
        f"{resistor.reference} ({resistor.symbol}, {resistor.value})"
    )


def _project_evidence(
    source: UsbDataSeriesPathAsymmetryEvidence,
) -> CandidateEvidenceProjection:
    path = source.path
    link = path.data_link
    evidence = {
        "connector": (path.connector_reference,),
        "phy": (path.phy_reference,),
        "USB_D+_path": (
            _line_observation(
                "D+",
                link.connector_positive_pins,
                link.phy_positive_pins,
                link.connector_positive_net,
                link.phy_positive_net,
                link.positive_series_resistor,
            ),
        ),
        "USB_D-_path": (
            _line_observation(
                "D-",
                link.connector_negative_pins,
                link.phy_negative_pins,
                link.connector_negative_net,
                link.phy_negative_net,
                link.negative_series_resistor,
            ),
        ),
        "asymmetry_kind": (source.asymmetry,),
    }
    if link.port_group is not None:
        evidence["USB_port_group"] = (link.port_group,)
    if source.data_path.map_sha256 is not None:
        evidence["USB_data_map_sha256"] = (source.data_path.map_sha256,)
    return CandidateEvidenceProjection(rule_id=_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class UsbDataSeriesPathAsymmetryCandidate(Candidate):
    """Finding whose report fields are projected from exact typed scan evidence."""

    source_evidence: UsbDataSeriesPathAsymmetryEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source: UsbDataSeriesPathAsymmetryEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbDataSeriesPathAsymmetryCandidate:
        projection = _project_evidence(source)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = _project_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB series-path fields must match their typed source projection")


def usb_data_pair_series_path_asymmetry_candidates(
    scan: UsbPeerReferenceScan,
    data_path: UsbDataPathCandidateInputs,
) -> tuple[Candidate, ...]:
    """Prompt when recognized USB 2.0 D+ and D- paths differ without an endpoint map."""
    candidates: list[Candidate] = []
    for path in scan.coverage.path_entries:
        asymmetry = _path_asymmetry(path)
        if asymmetry is None or _has_authored_endpoint_map(path, data_path):
            continue
        source = UsbDataSeriesPathAsymmetryEvidence(
            scan=scan,
            path=path,
            data_path=data_path,
            asymmetry=asymmetry,
        )
        port = f" (port {path.data_link.port_group})" if path.data_link.port_group else ""
        difference = (
            "different recognized series-resistor topology"
            if asymmetry == "series_topology"
            else "different parseable nominal series-resistor values"
        )
        candidates.append(
            UsbDataSeriesPathAsymmetryCandidate.from_source_evidence(
                source,
                subject=(
                    f"{path.connector_reference} / {path.phy_reference}: "
                    f"USB 2.0 D+/D- series paths differ{port}"
                ),
                message=(
                    f"The supported USB 2.0 data pair has {difference}. Review whether the "
                    "difference is intentional against the PHY-specific design requirements. "
                    "This check does not prescribe external resistors or establish signal integrity."
                ),
            )
        )
    return tuple(candidates)
