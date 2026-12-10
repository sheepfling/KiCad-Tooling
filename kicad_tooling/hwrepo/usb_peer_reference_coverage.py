"""Source-bound applicability coverage for USB peer-reference checks."""

from __future__ import annotations

from typing import Literal

from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_rule_types import DesignLintRuleMode
from .usb_data_path_models import UsbDataPathMap, usb_data_path_map_sha256
from .usb_peer_reference_candidate_models import (
    UsbPeerReferenceCandidatePathKey,
    UsbPeerReferenceCandidateSource,
    usb_peer_reference_candidate_path_identity,
    usb_peer_reference_candidate_source,
)
from .usb_peer_reference_decision import usb_peer_reference_policy_state
from .usb_peer_reference_models import (
    UsbPeerDataInlineComponentCoverage,
    UsbPeerDataLineCoverage,
    UsbPeerDataPathCoverage,
    UsbPeerDataProtectionShuntCoverage,
    UsbPeerDataProtectionShuntPinCoverage,
    UsbPeerDataSeriesResistorCoverage,
    UsbPeerDataShuntBranchCoverage,
    UsbPeerEndpointGroupCoverage,
    UsbPeerReferenceCoverageReport,
    UsbPeerReferencePathCoverageEntry,
    UsbPeerReferencePinCoverage,
)
from .usb_peer_reference_types import (
    UsbPeerDataInlineComponent,
    UsbPeerDataSeriesResistor,
    UsbPeerDataShuntBranch,
    UsbPeerReferencePathCoverage,
    UsbPeerReferenceScan,
    UsbPeerSignalFamily,
    UsbPeerUnsupportedMultiPinPath,
)
from .usb_peer_unsupported_models import UsbPeerUnsupportedMultiPinPathCoverage


def _usb_peer_reference_path_entry(
    item: UsbPeerReferencePathCoverage,
) -> UsbPeerReferencePathCoverageEntry:
    """Serialize one matched USB peer path as source-bound coverage evidence."""

    def data_line(
        connector_pins: tuple[str, ...],
        phy_pins: tuple[str, ...],
        connector_net: str,
        phy_net: str,
        series_resistor: UsbPeerDataSeriesResistor | None,
        inline_component: UsbPeerDataInlineComponent | None,
        shunt_branches: tuple[UsbPeerDataShuntBranch, ...],
    ) -> UsbPeerDataLineCoverage:
        resistor = (
            None
            if series_resistor is None
            else UsbPeerDataSeriesResistorCoverage(
                reference=series_resistor.reference,
                symbol=series_resistor.symbol,
                footprint=series_resistor.footprint,
                value=series_resistor.value,
                connector_pin=series_resistor.connector_pin,
                phy_pin=series_resistor.phy_pin,
                connector_net=series_resistor.connector_net,
                phy_net=series_resistor.phy_net,
            )
        )
        inline = (
            None
            if inline_component is None
            else UsbPeerDataInlineComponentCoverage(
                reference=inline_component.reference,
                symbol=inline_component.symbol,
                footprint=inline_component.footprint,
                connector_pin=inline_component.connector_pin,
                phy_pin=inline_component.phy_pin,
                connector_net=inline_component.connector_net,
                phy_net=inline_component.phy_net,
                pin_assignments=inline_component.pin_assignments,
            )
        )
        return UsbPeerDataLineCoverage(
            connector_pins=connector_pins,
            phy_pins=phy_pins,
            connector_net=connector_net,
            phy_net=phy_net,
            series_resistor=resistor,
            inline_component=inline,
            shunt_branches=tuple(
                UsbPeerDataShuntBranchCoverage(
                    data_pin=branch.data_pin,
                    reference_pin=branch.reference_pin,
                    symbol=branch.symbol,
                    data_net=branch.data_net,
                    reference_net=branch.reference_net,
                )
                for branch in shunt_branches
            ),
        )

    link = item.data_link
    return UsbPeerReferencePathCoverageEntry(
        connector_reference=item.connector_reference,
        phy_reference=item.phy_reference,
        connector_symbol=item.connector_symbol,
        phy_symbol=item.phy_symbol,
        connector_footprint=item.connector_footprint,
        phy_footprint=item.phy_footprint,
        connector_reference_net=item.connector_reference_net,
        phy_reference_net=item.phy_reference_net,
        connector_reference_pins=tuple(
            UsbPeerReferencePinCoverage(
                pin=pin.pin,
                function=pin.function,
                electrical_type=pin.electrical_type,
                net=pin.net,
            )
            for pin in item.connector_reference_pins
        ),
        phy_reference_pins=tuple(
            UsbPeerReferencePinCoverage(
                pin=pin.pin,
                function=pin.function,
                electrical_type=pin.electrical_type,
                net=pin.net,
            )
            for pin in item.phy_reference_pins
        ),
        reference_disposition=item.reference_disposition,
        data_path=UsbPeerDataPathCoverage(
            positive=data_line(
                link.connector_positive_pins,
                link.phy_positive_pins,
                link.connector_positive_net,
                link.phy_positive_net,
                link.positive_series_resistor,
                link.positive_inline_component,
                link.positive_shunt_branches,
            ),
            negative=data_line(
                link.connector_negative_pins,
                link.phy_negative_pins,
                link.connector_negative_net,
                link.phy_negative_net,
                link.negative_series_resistor,
                link.negative_inline_component,
                link.negative_shunt_branches,
            ),
            port_group=link.port_group,
            connector_signal_family=link.connector_signal_family,
            phy_signal_family=link.phy_signal_family,
            protection_shunts=tuple(
                UsbPeerDataProtectionShuntCoverage(
                    reference=shunt.reference,
                    symbol=shunt.symbol,
                    footprint=shunt.footprint,
                    data_pins=tuple(
                        UsbPeerDataProtectionShuntPinCoverage(
                            line=pin.line,
                            pin=pin.pin,
                            net=pin.net,
                        )
                        for pin in shunt.data_pins
                    ),
                    pin_assignments=shunt.pin_assignments,
                )
                for shunt in link.protection_shunts
            ),
        ),
    )


def _unsupported_multi_pin_path_entry(
    item: UsbPeerUnsupportedMultiPinPath,
) -> UsbPeerUnsupportedMultiPinPathCoverage:
    """Serialize one coverage-only, unmapped multi-pin data-path candidate."""
    return UsbPeerUnsupportedMultiPinPathCoverage(
        connector_reference=item.connector_reference,
        phy_reference=item.phy_reference,
        connector_reference_net=item.connector_reference_net,
        phy_reference_net=item.phy_reference_net,
        component_reference=item.component_reference,
        component_symbol=item.component_symbol,
        component_footprint=item.component_footprint,
        component_pin_count=item.component_pin_count,
        port_group=item.port_group,
        topology=item.topology,
        positive_connector_net=item.positive_connector_net,
        positive_phy_net=item.positive_phy_net,
        positive_connector_component_pins=item.positive_connector_component_pins,
        positive_phy_component_pins=item.positive_phy_component_pins,
        negative_connector_net=item.negative_connector_net,
        negative_phy_net=item.negative_phy_net,
        negative_connector_component_pins=item.negative_connector_component_pins,
        negative_phy_component_pins=item.negative_phy_component_pins,
    )


def _candidate_path_identity(
    *,
    connector_reference: str,
    phy_reference: str,
    connector_reference_net: str,
    phy_reference_net: str,
    connector_signal_family: UsbPeerSignalFamily,
    phy_signal_family: UsbPeerSignalFamily,
    port_group: str | None,
) -> tuple[str, str, str, str, str, str, str | None]:
    """Return the shared stable key for a live review and its retained path row."""
    return usb_peer_reference_candidate_path_identity(
        connector_reference=connector_reference,
        phy_reference=phy_reference,
        connector_reference_net=connector_reference_net,
        phy_reference_net=phy_reference_net,
        connector_signal_family=connector_signal_family,
        phy_signal_family=phy_signal_family,
        port_group=port_group,
    )


def usb_peer_reference_coverage(
    scan: UsbPeerReferenceScan,
    rule_modes: DesignLintRuleModeIndex,
    netlist_sha256: str,
    usb_data_path_map: UsbDataPathMap | None,
) -> UsbPeerReferenceCoverageReport:
    """Bind USB heuristic applicability counts to the native source and policy."""
    rule_id: Literal["bus.usb_peer_reference_review"] = "bus.usb_peer_reference_review"
    return usb_peer_reference_coverage_for_mode(
        scan,
        rule_modes.mode_for(rule_id),
        netlist_sha256,
        usb_data_path_map,
    )


def usb_peer_reference_coverage_for_mode(
    scan: UsbPeerReferenceScan,
    mode: DesignLintRuleMode,
    netlist_sha256: str,
    usb_data_path_map: UsbDataPathMap | None,
) -> UsbPeerReferenceCoverageReport:
    """Rebuild source coverage when replay already has the admitted rule mode."""
    rule_id: Literal["bus.usb_peer_reference_review"] = "bus.usb_peer_reference_review"
    item = scan.coverage
    recognized_group_count = item.recognized_connector_group_count + item.recognized_phy_group_count
    status: Literal["NO_USB_ENDPOINTS", "INCOMPLETE", "NO_SUPPORTED_PEER_PATHS", "EVALUATED"] = (
        "NO_USB_ENDPOINTS"
        if recognized_group_count == 0
        else "INCOMPLETE"
        if item.incomplete_group_count > 0
        else "NO_SUPPORTED_PEER_PATHS"
        if item.supported_data_path_count == 0
        else "EVALUATED"
    )
    map_sha256 = usb_data_path_map_sha256(usb_data_path_map)
    path_entries = tuple(_usb_peer_reference_path_entry(entry) for entry in item.path_entries)
    reviews_by_path = {
        _candidate_path_identity(
            connector_reference=review.connector_reference,
            phy_reference=review.phy_reference,
            connector_reference_net=review.connector_reference_net,
            phy_reference_net=review.phy_reference_net,
            connector_signal_family=review.data_link.connector_signal_family,
            phy_signal_family=review.data_link.phy_signal_family,
            port_group=review.data_link.port_group,
        ): review
        for review in scan.reviews
    }
    candidate_sources: list[UsbPeerReferenceCandidateSource] = []
    for path in path_entries:
        if path.reference_disposition != "SEPARATE_REFERENCE_REVIEW":
            continue
        identity = _candidate_path_identity(
            connector_reference=path.connector_reference,
            phy_reference=path.phy_reference,
            connector_reference_net=path.connector_reference_net,
            phy_reference_net=path.phy_reference_net,
            connector_signal_family=path.data_path.connector_signal_family,
            phy_signal_family=path.data_path.phy_signal_family,
            port_group=path.data_path.port_group,
        )
        review = reviews_by_path.get(identity)
        if review is None:
            raise ValueError("USB candidate review must match a retained path row")
        path_key = UsbPeerReferenceCandidatePathKey(
            connector_reference=path.connector_reference,
            phy_reference=path.phy_reference,
            connector_reference_net=path.connector_reference_net,
            phy_reference_net=path.phy_reference_net,
            connector_signal_family=path.data_path.connector_signal_family,
            phy_signal_family=path.data_path.phy_signal_family,
            port_group=path.data_path.port_group,
        )
        candidate_sources.append(
            usb_peer_reference_candidate_source(
                path=path_key,
                review=review,
                reference_policy_state=usb_peer_reference_policy_state(
                    review,
                    usb_data_path_map,
                ),
            )
        )
    return UsbPeerReferenceCoverageReport(
        rule_id=rule_id,
        status=status,
        mode=mode,
        netlist_sha256=netlist_sha256,
        usb_data_path_map_sha256=map_sha256,
        endpoint_groups=tuple(
            UsbPeerEndpointGroupCoverage(
                endpoint_role=entry.endpoint_role,
                reference=entry.reference,
                port_group=entry.port_group,
                disposition=entry.disposition,
                signal_family=entry.signal_family,
            )
            for entry in item.endpoint_groups
        ),
        path_entries=path_entries,
        recognized_connector_group_count=item.recognized_connector_group_count,
        supported_connector_group_count=item.supported_connector_group_count,
        recognized_phy_group_count=item.recognized_phy_group_count,
        supported_phy_group_count=item.supported_phy_group_count,
        dnp_group_count=item.dnp_group_count,
        incomplete_group_count=item.incomplete_group_count,
        supported_data_path_count=item.supported_data_path_count,
        common_reference_path_count=item.common_reference_path_count,
        separate_reference_path_count=item.separate_reference_path_count,
        mapped_separate_reference_path_count=item.mapped_separate_reference_path_count,
        candidate_group_count=item.review_candidate_group_count,
        candidate_sources=tuple(candidate_sources),
        unsupported_multi_pin_paths=tuple(
            _unsupported_multi_pin_path_entry(candidate)
            for candidate in item.unsupported_multi_pin_paths
        ),
    )
