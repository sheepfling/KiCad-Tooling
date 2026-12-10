"""Keep prepared authored-map and mode inputs bound to the request."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
)
from kicad_tooling.hwrepo.connector_stateful_contact_models import (
    ConnectorStatefulContactMap,
    ConnectorStatefulContactPair,
    ConnectorStatefulContactRequirement,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleMap,
    PcbDifferentialPairRuleRequirement,
    PcbDrcMinMaxRequirement,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.schematic_geometry_no_connect_types import (
    SchematicNoConnectMarker,
)
from kicad_tooling.hwrepo.schematic_geometry_types import SchematicGeometryScan
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport
from tests.design_lint_fixtures.i2c_addresses import address_map, responder
from tests.design_lint_fixtures.power_input_paths import power_path_map
from tests.usb_data_path_support import usb_data_map

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def _prepared(
    policy: DesignLintPolicy,
    *,
    schematic_geometry: SchematicGeometryScan | None = None,
) -> DesignLintEvaluationPreparation:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-policy-project",
        project_kind=ProjectKind.SCHEMATIC,
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256="a" * 64,
    )
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=policy,
            component_map_coverage=ComponentMapCoverageInputs(),
            schematic_geometry=schematic_geometry,
        )
    )
    assert result.prepared is not None
    return result.prepared


def _stateful_contact_map() -> ConnectorStatefulContactMap:
    return ConnectorStatefulContactMap(
        basis="Synthetic connector contact review",
        requirements=(
            ConnectorStatefulContactRequirement(
                id="j1-plug-switch",
                reference="J1",
                expected_symbol="Synthetic:Connector",
                expected_value="J1",
                expected_footprint="Synthetic:Connector",
                expected_part_id="SYNTHETIC-CONTACT",
                native_pin_numbers=("J1.1", "J1.2"),
                contact_pairs=(
                    ConnectorStatefulContactPair(
                        id="plug-detect",
                        first_pin="J1.1",
                        second_pin="J1.2",
                        closed_when="plug_inserted",
                        source_basis="Synthetic contact drawing",
                    ),
                ),
            ),
        ),
    )


def _differential_pair_map() -> PcbDifferentialPairRuleMap:
    return PcbDifferentialPairRuleMap(
        basis="Synthetic PCB differential-pair review",
        requirements=(
            PcbDifferentialPairRuleRequirement(
                id="usb-pair",
                basis="Synthetic layout requirement",
                positive_net="USB_P",
                negative_net="USB_N",
                pair_selector="USB_",
                track_width=PcbDrcMinMaxRequirement(min_nm=100_000),
            ),
        ),
    )


def test_prepared_power_candidates_cannot_replace_an_authored_power_map() -> None:
    authored = power_path_map()
    prepared = _prepared(DesignLintPolicy(power_path_map=authored))
    detached = replace(
        prepared.candidate_inputs.power,
        power_path_map=authored.model_copy(update={"basis": "Different reviewed basis"}),
    )

    with pytest.raises(ValueError, match="power candidates must match the admitted policy maps"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, power=detached),
        )


def test_prepared_bus_candidates_cannot_replace_the_authored_i2c_map() -> None:
    authored = address_map(responder("U1", address=0x50, strap=False))
    prepared = _prepared(DesignLintPolicy(i2c_address_map=authored))
    detached_address = address_map(responder("U1", address=0x51, strap=False))
    detached = replace(
        prepared.candidate_inputs.bus.i2c_address,
        address_map=detached_address,
    )
    detached_bus = replace(prepared.candidate_inputs.bus, i2c_address=detached)

    with pytest.raises(ValueError, match="bus candidates must match the admitted policy maps"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, bus=detached_bus),
        )


def test_prepared_bus_candidates_cannot_replace_the_authored_pair_rule_map() -> None:
    authored = _differential_pair_map()
    prepared = _prepared(DesignLintPolicy(pcb_differential_pair_rule_map=authored))
    detached_bus = replace(
        prepared.candidate_inputs.bus,
        pcb_differential_pair_rule_map=authored.model_copy(
            update={"basis": "Different reviewed basis"}
        ),
    )

    with pytest.raises(ValueError, match="bus candidates must match the admitted policy maps"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, bus=detached_bus),
        )


def test_prepared_usb_candidates_cannot_replace_the_authored_data_path_map() -> None:
    prepared = _prepared(DesignLintPolicy(usb_data_path_map=usb_data_map()))
    detached = replace(
        prepared.candidate_inputs.usb_data_path,
        authored_map=usb_data_map("direct"),
        map_sha256=None,
    )

    with pytest.raises(
        ValueError, match="USB data-path candidates must match the admitted policy map"
    ):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, usb_data_path=detached),
        )


def test_prepared_connector_review_mode_cannot_drift_from_rule_modes() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = replace(
        prepared.candidate_inputs.connector,
        power_output_review_enabled=not prepared.candidate_inputs.connector.power_output_review_enabled,
    )

    with pytest.raises(ValueError, match="connector candidates must match the admitted rule mode"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, connector=detached),
        )


def test_prepared_connector_candidates_cannot_replace_authored_contacts() -> None:
    authored = _stateful_contact_map()
    prepared = _prepared(DesignLintPolicy(connector_stateful_contact_map=authored))
    detached = replace(
        prepared.candidate_inputs.connector,
        stateful_contact_map=authored.model_copy(update={"basis": "Different review basis"}),
    )

    with pytest.raises(ValueError, match="connector candidates must match the admitted policy map"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, connector=detached),
        )


def test_prepared_component_review_mode_cannot_drift_from_rule_modes() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = replace(
        prepared.candidate_inputs.component,
        peer_power_output_review_enabled=(
            not prepared.candidate_inputs.component.peer_power_output_review_enabled
        ),
    )

    with pytest.raises(ValueError, match="component candidates must match the admitted rule mode"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, component=detached),
        )


def test_prepared_control_candidates_cannot_replace_resolved_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = replace(
        prepared.candidate_inputs.control,
        input_bias_coverage=ControlInputBiasHeuristicCoverage(
            status="BLOCKED",
            issue="Detached control coverage",
        ),
    )

    with pytest.raises(ValueError, match="Control candidates must use the resolved"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, control=detached),
        )


def test_prepared_mapped_candidates_cannot_replace_resolved_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    external_protection = prepared.candidate_inputs.mapped.external_protection
    assert external_protection is not None
    detached = replace(
        prepared.candidate_inputs.mapped,
        external_protection=external_protection.model_copy(
            update={"scope": "Detached mapped coverage"}
        ),
    )

    with pytest.raises(ValueError, match="Mapped candidates must use resolved coverage"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, mapped=detached),
        )


def test_prepared_schematic_geometry_cannot_be_detached_from_the_request() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached_scan = SchematicGeometryScan(
        status="UNSUPPORTED",
        source_path="detached.kicad_sch",
        source_sha256="b" * 64,
        kicad_version="10.0.6",
        schematic_version=None,
    )

    with pytest.raises(
        ValueError, match="Schematic geometry candidates must use the request's scan"
    ):
        replace(
            prepared,
            candidate_inputs=replace(
                prepared.candidate_inputs,
                schematic_geometry=detached_scan,
            ),
        )


def test_prepared_connector_no_connect_markers_cannot_detach_from_source_projection() -> None:
    scan = SchematicGeometryScan(
        status="UNSUPPORTED",
        source_path="design.kicad_sch",
        source_sha256="a" * 64,
        kicad_version="10.0.6",
        schematic_version=None,
    )
    prepared = _prepared(DesignLintPolicy(), schematic_geometry=scan)
    detached_marker = SchematicNoConnectMarker(
        marker_uuid="00000000-0000-4000-8000-000000000001",
        point_mm=(1.0, 2.0),
        source_path=scan.source_path,
        source_sha256=scan.source_sha256,
        sheet_instance_path="/",
        matched_pins=(),
    )
    detached_connector = replace(
        prepared.candidate_inputs.connector,
        schematic_no_connect_markers=(detached_marker,),
    )

    with pytest.raises(
        ValueError,
        match="Connector candidates must use the source-bound no-connect projection",
    ):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, connector=detached_connector),
        )


def test_prepared_bus_candidates_cannot_replace_resolved_i2c_address_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached_address = replace(
        prepared.candidate_inputs.bus.i2c_address,
        coverage=I2cAddressCoverageReport(
            status="BLOCKED",
            issue="Detached I2C address coverage",
        ),
    )
    detached_bus = replace(prepared.candidate_inputs.bus, i2c_address=detached_address)

    with pytest.raises(ValueError, match="I2C address candidates must use resolved"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, bus=detached_bus),
        )


def test_prepared_bus_candidates_cannot_replace_resolved_i2c_pullup_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached_pullup = replace(
        prepared.candidate_inputs.bus.i2c_pullup,
        coverage=I2cPullupHeuristicCoverage(
            status="BLOCKED",
            issue="Detached I2C pull-up coverage",
        ),
    )
    detached_bus = replace(prepared.candidate_inputs.bus, i2c_pullup=detached_pullup)

    with pytest.raises(ValueError, match="I2C pull-up candidates must use resolved"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, bus=detached_bus),
        )


def test_prepared_connector_candidates_cannot_replace_resolved_return_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = replace(
        prepared.candidate_inputs.connector,
        return_distribution=ConnectorReturnDistributionCoverageReport(
            status="BLOCKED",
            map_sha256="b" * 64,
            issue="Detached return-distribution coverage",
        ),
    )

    with pytest.raises(ValueError, match="Connector candidates must use resolved return"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, connector=detached),
        )


def test_prepared_connector_candidates_cannot_replace_resolved_connector_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = replace(
        prepared.candidate_inputs.connector,
        coverage=ConnectorCoverageReport(
            status="BLOCKED",
            scope="Detached connector coverage",
            issue="Detached connector coverage",
        ),
    )

    with pytest.raises(ValueError, match="Connector candidates must share the resolved"):
        replace(
            prepared,
            candidate_inputs=replace(prepared.candidate_inputs, connector=detached),
        )


def test_prepared_stm32_candidates_cannot_replace_resolved_coverage() -> None:
    prepared = _prepared(DesignLintPolicy())
    detached = Stm32PinMapCoverageReport(
        status="BLOCKED",
        issue="Detached STM32 coverage",
    )

    with pytest.raises(ValueError, match="STM32 candidates must use resolved"):
        replace(
            prepared,
            candidate_inputs=replace(
                prepared.candidate_inputs,
                stm32_pin_map_coverage=detached,
            ),
        )
