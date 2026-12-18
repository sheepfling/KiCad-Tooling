"""Synthetic power parity policy and sequence scenario setup."""

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectManifest,
)
from kicad_tooling.hwrepo.power_path_models import PowerPathMap
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.mcp_parity_support import McpParityHarness


def _synthetic_power_policy(
    *,
    power_path_map: PowerPathMap | None = None,
    power_sequence_map: PowerSequenceMap | None = None,
) -> DesignLintPolicy:
    """Keep unrelated, unsupported schematic scans out of power parity cases."""
    return DesignLintPolicy(
        power_path_map=power_path_map,
        power_sequence_map=power_sequence_map,
        rules=tuple(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode="off",
                reason="Synthetic power parity does not include supported schematic-property evidence",
            )
            for rule_id in (
                "schematic.duplicate_datasheet_property_conflict",
                "schematic.duplicate_description_property_conflict",
                "schematic.duplicate_footprint_property_conflict",
                "schematic.duplicate_value_property_conflict",
            )
        ),
    )


def configure_sequence_case(
    timing_fault: bool | str, sequence_data: dict, contract_path, contract
) -> None:
    timing_data = sequence_data.copy()
    if timing_fault in (
        "pullup",
        "pullup-fault",
        "voltage-pass",
        "voltage-fault",
        "sink-pass",
        "sink-fault",
        "sink-only-pass",
        "sink-only-fault",
        "source-load-pass",
        "source-load-fault",
        "rise-pass",
        "rise-fault",
        "leakage-pass",
        "leakage-fault",
        "tolerance-pass",
        "tolerance-fault",
        "power-pass",
        "power-fault",
        "off-pass",
        "off-fault",
        "clamp-pass",
        "clamp-fault",
    ):
        timing_data = PowerSequenceMap.model_validate(sequence_data).model_dump()
        timing_data["stages"][0]["power_good_pullup"] = {
            "reference": "R1",
            "footprint": "Synthetic:R0603",
            "supply_net": "VIO",
            "minimum_ohms": 4700,
            "maximum_ohms": 10000,
            "basis": "Synthetic open-drain PG requirement",
        }
        if timing_fault in ("voltage-pass", "voltage-fault"):
            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                "minimum_v": 3.0,
                "maximum_v": 3.3,
                "maximum_drop_v": 0.1,
                "source": "Synthetic supply",
                "conditions": "Static load",
            }
            timing_data["dependencies"][0]["receiver_voltage"] = {
                "high_required_v": 3.0 if timing_fault == "voltage-fault" else 2.9,
                "absolute_maximum_v": 3.3,
                "source": "Synthetic receiver",
                "conditions": "Enabled",
            }
        if timing_fault in (
            "sink-pass",
            "sink-fault",
            "sink-only-pass",
            "sink-only-fault",
            "source-load-pass",
            "source-load-fault",
        ):
            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                "minimum_v": 3.0,
                "maximum_v": 3.3,
                "maximum_drop_v": 0.1,
                "source": "Synthetic supply",
                "conditions": "Static load",
            }
            timing_data["stages"][0]["power_good_pullup"]["sink_limits"] = {
                "low_minimum_v": 0,
                "low_maximum_v": 0.4,
                "sink_capacity_ma": 0.1 if timing_fault in ("sink-fault", "sink-only-fault") else 1,
                "source": "Synthetic sink",
                "conditions": "Enabled",
            }
            timing_data["dependencies"][0]["receiver_low_limits"] = {
                "absolute_minimum_v": 0,
                "low_maximum_v": 0.4,
                "source": "Synthetic receiver",
                "conditions": "Enabled",
            }
            if timing_fault in ("sink-only-pass", "sink-only-fault"):
                del timing_data["dependencies"][0]["receiver_low_limits"]
            if timing_fault in ("source-load-pass", "source-load-fault"):
                timing_data["stages"][0]["power_good_pullup"]["low_source_load"] = {
                    "maximum_source_ma": 1 if timing_fault == "source-load-fault" else 0,
                    "source": "Synthetic external source",
                    "conditions": "Low",
                }
        if timing_fault in (
            "rise-pass",
            "rise-fault",
            "leakage-pass",
            "leakage-fault",
        ):
            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                "minimum_v": 3,
                "maximum_v": 3.3,
                "maximum_drop_v": 0,
                "source": "Synthetic supply",
                "conditions": "Static",
            }
            timing_data["dependencies"][0]["receiver_voltage"] = {
                "high_required_v": 2.7,
                "absolute_maximum_v": 3.3,
                "source": "Synthetic receiver",
                "conditions": "Enabled",
            }
            timing_data["dependencies"][0]["rise_time"] = {
                "maximum_capacitance_pf": 100,
                "initial_minimum_v": 0,
                "maximum_rise_us": 1 if timing_fault == "rise-fault" else 3,
                "source": "Synthetic capacitance",
                "conditions": "Lumped RC",
            }
            if timing_fault in ("leakage-pass", "leakage-fault"):
                timing_data["stages"][0]["power_good_pullup"]["high_leakage"] = {
                    "maximum_sink_ua": 50 if timing_fault == "leakage-fault" else 0,
                    "source": "Synthetic total leakage",
                    "conditions": "Released output",
                }
        if timing_fault in ("tolerance-pass", "tolerance-fault"):
            pullup = timing_data["stages"][0]["power_good_pullup"]
            pullup["tolerance_percent"] = 10 if timing_fault == "tolerance-fault" else 0
            pullup["supply_voltage"] = {
                "minimum_v": 3,
                "maximum_v": 3.3,
                "maximum_drop_v": 0,
                "source": "Synthetic supply",
                "conditions": "Static",
            }
            pullup["high_leakage"] = {
                "maximum_sink_ua": 30,
                "source": "Synthetic load",
                "conditions": "High",
            }
            timing_data["dependencies"][0]["receiver_voltage"] = {
                "high_required_v": 2.69,
                "absolute_maximum_v": 3.3,
                "source": "Synthetic receiver",
                "conditions": "Enabled",
            }
        if timing_fault in ("power-pass", "power-fault"):
            pullup = timing_data["stages"][0]["power_good_pullup"]
            pullup["supply_voltage"] = {
                "minimum_v": 3,
                "maximum_v": 3.3,
                "maximum_drop_v": 0,
                "source": "Synthetic supply",
                "conditions": "Static",
            }
            pullup["sink_limits"] = {
                "low_minimum_v": 0,
                "low_maximum_v": 0.4,
                "sink_capacity_ma": 1,
                "source": "Synthetic sink",
                "conditions": "Asserted",
            }
            pullup["resistor_power_limit"] = {
                "allowable_w": 0.001 if timing_fault == "power-fault" else 0.01,
                "maximum_utilization_fraction": 1,
                "source": "Synthetic derating",
                "conditions": "Continuous",
            }
        if timing_fault in ("off-pass", "off-fault"):
            timing_data["dependencies"][0]["power_off_limits"] = {
                "pullup_maximum_v": 3.3 if timing_fault == "off-fault" else 0.2,
                "receiver_absolute_maximum_v": 0.3,
                "source": "Synthetic unpowered input rating",
                "conditions": "Receiver supply off",
            }
        if timing_fault in ("clamp-pass", "clamp-fault"):
            timing_data["dependencies"][0]["power_off_limits"] = {
                "pullup_maximum_v": 0.2,
                "receiver_absolute_maximum_v": 0.3,
                "source": "Synthetic off state",
                "conditions": "Receiver off",
                "clamp_current": {
                    "clamp_minimum_v": 0,
                    "allowable_injection_ma": 0.01 if timing_fault == "clamp-fault" else 1,
                    "source": "Synthetic clamp",
                    "conditions": "Receiver off",
                },
            }
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": _synthetic_power_policy(
                        power_sequence_map=PowerSequenceMap.model_validate(timing_data)
                    )
                }
            ),
        )
    elif timing_fault:
        timing_data = PowerSequenceMap.model_validate(sequence_data).model_dump()
        timing_data["stages"][0]["timing"] = {
            "output_valid_latest_ms": 2,
            "power_good_earliest_ms": 1,
            "basis": "Synthetic startup bounds",
        }
        timing_data["dependencies"][0]["timing"] = {
            "propagation_minimum_ms": 0,
            "required_separation_ms": 0,
            "basis": "Synthetic separation requirement",
        }
        if timing_fault == "deadline":
            timing_data["stages"][0]["timing"].update(
                power_good_earliest_ms=2, power_good_latest_ms=3
            )
            timing_data["dependencies"][0]["timing"].update(
                propagation_maximum_ms=1, enable_deadline_ms=3
            )
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": _synthetic_power_policy(
                        power_sequence_map=PowerSequenceMap.model_validate(timing_data)
                    )
                }
            ),
        )


class SyntheticPowerParityHarness(McpParityHarness):
    def _isolate_synthetic_power_project(
        self,
        *,
        connector_references: tuple[str, ...] = (),
    ) -> None:
        """Keep public-template connector policy out of synthetic rail cases."""
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(required=False, part_ids=()),
                    "interfaces": (),
                    "connector_reviews": tuple(
                        ConnectorInterfaceReview(
                            reference=reference,
                            disposition="not_applicable",
                            basis="Synthetic parity case checks only mapped power topology",
                        )
                        for reference in connector_references
                    ),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis=(
                            "Synthetic parity fixture reviewed each listed connector reference; only mapped power topology is in scope"
                            if connector_references
                            else "Synthetic power-stage fixture contains no connector components"
                        )
                    ),
                }
            ),
        )
