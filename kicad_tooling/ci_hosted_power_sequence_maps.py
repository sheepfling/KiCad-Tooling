"""Authored synthetic power-sequence maps for native acceptance."""

from .ci_hosted_power_sequence_joins import (
    native_sequence_join_map,
)
from .ci_hosted_power_sequence_origins import native_sequence_origins_map
from .ci_hosted_power_sequence_paths import native_sequence_path_map
from .hwrepo.power_sequence_models import (
    PowerSequenceDependencyRequirement,
    PowerSequenceEndpointRequirement,
    PowerSequenceMap,
    PowerSequenceStageRequirement,
)
from .hwrepo.power_sequences import power_sequence_graph_has_cycle


def native_power_sequence_maps() -> dict[str, PowerSequenceMap]:
    sequence_map = PowerSequenceMap(
        basis="Synthetic datasheet startup table: upstream PG must drive downstream EN",
        stages=(
            PowerSequenceStageRequirement(
                id="rail-a",
                output=PowerSequenceEndpointRequirement(
                    reference="U1",
                    pin="U1.2",
                    symbol="Synthetic:Regulator",
                    footprint="Synthetic:SOT23-5",
                    net="RAIL_A",
                    part_id="SYNTH-REG-A",
                ),
                power_good=PowerSequenceEndpointRequirement(
                    reference="U1",
                    pin="U1.3",
                    symbol="Synthetic:Regulator",
                    footprint="Synthetic:SOT23-5",
                    net="GOOD_A",
                    part_id="SYNTH-REG-A",
                    native_function="PG",
                    native_electrical_type="passive",
                ),
                enable=PowerSequenceEndpointRequirement(
                    reference="U1",
                    pin="U1.1",
                    symbol="Synthetic:Regulator",
                    footprint="Synthetic:SOT23-5",
                    net="CONTROL_ON",
                    part_id="SYNTH-REG-A",
                ),
                enable_control="always_on",
                basis="Synthetic upstream regulator source page 3",
            ),
            PowerSequenceStageRequirement(
                id="rail-b",
                output=PowerSequenceEndpointRequirement(
                    reference="U2",
                    pin="U2.2",
                    symbol="Synthetic:Regulator",
                    footprint="Synthetic:SOT23-5",
                    net="RAIL_B",
                    part_id="SYNTH-REG-B",
                ),
                enable=PowerSequenceEndpointRequirement(
                    reference="U2",
                    pin="U2.1",
                    symbol="Synthetic:Regulator",
                    footprint="Synthetic:SOT23-5",
                    net="GOOD_A",
                    part_id="SYNTH-REG-B",
                    native_function="EN",
                    native_electrical_type="passive",
                ),
                enable_control="netlist",
                basis="Synthetic downstream regulator source page 5",
            ),
        ),
        dependencies=(
            PowerSequenceDependencyRequirement(
                id="rail-a-pg-before-rail-b-enable",
                predecessor_stage="rail-a",
                successor_stage="rail-b",
                signal_net="GOOD_A",
                basis="Synthetic source requirement: rail A power-good gates rail B enable",
            ),
        ),
    )
    if power_sequence_graph_has_cycle(sequence_map):
        raise ValueError("Synthetic power-sequence control map unexpectedly contains a cycle")

    def cycle_endpoint(
        reference: str, pin: str, net: str, part_id: str
    ) -> PowerSequenceEndpointRequirement:
        return PowerSequenceEndpointRequirement(
            reference=reference,
            pin=f"{reference}.{pin}",
            symbol="Synthetic:Regulator",
            footprint="Synthetic:SOT23-5",
            net=net,
            part_id=part_id,
        )

    cycle_sequence_map = PowerSequenceMap(
        basis="Synthetic source page 6, mapped stage endpoint table",
        stages=(
            PowerSequenceStageRequirement(
                id="rail-a",
                output=cycle_endpoint("U1", "2", "RAIL_A", "SYNTH-REG-A"),
                power_good=cycle_endpoint("U1", "3", "GOOD_A", "SYNTH-REG-A"),
                enable=cycle_endpoint("U1", "1", "RAIL_B", "SYNTH-REG-A"),
                enable_control="netlist",
                basis="Synthetic source identifies rail A stage endpoints",
            ),
            PowerSequenceStageRequirement(
                id="rail-b",
                output=cycle_endpoint("U2", "2", "RAIL_B", "SYNTH-REG-B"),
                power_good=cycle_endpoint("U2", "3", "GOOD_B", "SYNTH-REG-B"),
                enable=cycle_endpoint("U2", "1", "RAIL_A", "SYNTH-REG-B"),
                enable_control="netlist",
                basis="Synthetic source identifies rail B stage endpoints",
            ),
            PowerSequenceStageRequirement(
                id="rail-c",
                output=cycle_endpoint("U3", "2", "RAIL_C", "SYNTH-REG-C"),
                power_good=cycle_endpoint("U3", "3", "GOOD_C", "SYNTH-REG-C"),
                enable=cycle_endpoint("U3", "1", "GOOD_B", "SYNTH-REG-C"),
                enable_control="netlist",
                basis="Synthetic source identifies rail C stage endpoints",
            ),
        ),
        dependencies=(
            PowerSequenceDependencyRequirement(
                id="rail-b-before-rail-c",
                predecessor_stage="rail-b",
                successor_stage="rail-c",
                signal_net="GOOD_B",
                basis="Synthetic source requires rail B power-good to enable rail C",
            ),
        ),
    )
    if power_sequence_graph_has_cycle(cycle_sequence_map):
        raise ValueError("Synthetic output-to-enable map has a declared dependency cycle")
    pullup_data = sequence_map.model_dump()
    pullup_data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "supply_net": "VIO",
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic source requires a direct power-good pull-up",
    }
    pullup_map = PowerSequenceMap.model_validate(pullup_data)
    sequence_maps = {
        "pullup-control": pullup_map,
        "pullup-wrong-rail": pullup_map,
        "control": sequence_map,
        "open-enable": sequence_map,
        "output-enable-cycle": cycle_sequence_map,
        "ordered-path": native_sequence_path_map(cycle_sequence_map),
        "all-of-join": native_sequence_join_map(native_sequence_path_map(cycle_sequence_map)),
        "independent-roots": native_sequence_origins_map(
            native_sequence_join_map(native_sequence_path_map(cycle_sequence_map))
        ),
    }

    return sequence_maps
