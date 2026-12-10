"""Keep native PCB snapshot versions and capability ranges synchronized."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_snapshot_schema import (
    PCB_COMPONENT_INVENTORY_SNAPSHOT_SCHEMAS,
    PCB_COMPONENT_VALUE_SNAPSHOT_SCHEMAS,
    PCB_SNAPSHOT_CURRENT_SCHEMA_VERSION,
    PCB_SNAPSHOT_MINIMUM_SCHEMA_VERSION,
    PCB_SNAPSHOT_SCHEMA_ACCESS_APERTURES,
    PCB_SNAPSHOT_SCHEMA_FILLED_ZONE_CONTOURS,
    PCB_SNAPSHOT_SCHEMA_FOOTPRINT_VALUES,
    PCB_SNAPSHOT_SCHEMA_FOOTPRINTS,
    PCB_SNAPSHOT_SCHEMA_RULE_AREAS,
    PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER,
    PCB_SNAPSHOT_SCHEMA_TOUCH_PAD_CLEARANCE,
    PCB_SNAPSHOT_SCHEMA_TRACK_ARC_METRICS,
    PCB_SNAPSHOT_SCHEMA_TRACK_ENDPOINT_CONTACTS,
    PCB_SNAPSHOT_SCHEMA_VIA_COPPER_CONTAINMENT,
    PCB_SNAPSHOT_SCHEMA_VIA_COPPER_EDGE_CLEARANCE,
    PCB_SNAPSHOT_SUPPORTED_SCHEMAS,
    PCB_SNAPSHOT_WITH_ACCESS_PROBE_SHAPES,
    PCB_SNAPSHOT_WITH_FILLED_ZONE_CONTOURS,
    PCB_SNAPSHOT_WITH_RULE_AREAS,
    PCB_SNAPSHOT_WITH_THERMAL_VIA_PAD_COPPER,
    PCB_SNAPSHOT_WITH_TOUCH_PAD_CLEARANCE,
    PCB_SNAPSHOT_WITH_TRACK_ARC_METRICS,
    PCB_SNAPSHOT_WITH_TRACK_ENDPOINT_CONTACTS,
    PCB_SNAPSHOT_WITH_VIA_COPPER_CONTAINMENT,
    PCB_SNAPSHOT_WITH_VIA_COPPER_EDGE_CLEARANCE,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    ("schemas", "minimum"),
    (
        (PCB_SNAPSHOT_SUPPORTED_SCHEMAS, PCB_SNAPSHOT_MINIMUM_SCHEMA_VERSION),
        (PCB_SNAPSHOT_WITH_TRACK_ENDPOINT_CONTACTS, PCB_SNAPSHOT_SCHEMA_TRACK_ENDPOINT_CONTACTS),
        (PCB_SNAPSHOT_WITH_FILLED_ZONE_CONTOURS, PCB_SNAPSHOT_SCHEMA_FILLED_ZONE_CONTOURS),
        (PCB_SNAPSHOT_WITH_ACCESS_PROBE_SHAPES, PCB_SNAPSHOT_SCHEMA_ACCESS_APERTURES),
        (PCB_SNAPSHOT_WITH_RULE_AREAS, PCB_SNAPSHOT_SCHEMA_RULE_AREAS),
        (PCB_COMPONENT_INVENTORY_SNAPSHOT_SCHEMAS, PCB_SNAPSHOT_SCHEMA_FOOTPRINTS),
        (PCB_COMPONENT_VALUE_SNAPSHOT_SCHEMAS, PCB_SNAPSHOT_SCHEMA_FOOTPRINT_VALUES),
        (PCB_SNAPSHOT_WITH_TOUCH_PAD_CLEARANCE, PCB_SNAPSHOT_SCHEMA_TOUCH_PAD_CLEARANCE),
        (PCB_SNAPSHOT_WITH_TRACK_ARC_METRICS, PCB_SNAPSHOT_SCHEMA_TRACK_ARC_METRICS),
        (PCB_SNAPSHOT_WITH_THERMAL_VIA_PAD_COPPER, PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER),
        (PCB_SNAPSHOT_WITH_VIA_COPPER_CONTAINMENT, PCB_SNAPSHOT_SCHEMA_VIA_COPPER_CONTAINMENT),
        (
            PCB_SNAPSHOT_WITH_VIA_COPPER_EDGE_CLEARANCE,
            PCB_SNAPSHOT_SCHEMA_VIA_COPPER_EDGE_CLEARANCE,
        ),
    ),
)
def test_feature_schema_ranges_extend_through_current_native_schema(
    schemas: frozenset[str], minimum: int
) -> None:
    expected = frozenset(
        str(version) for version in range(minimum, PCB_SNAPSHOT_CURRENT_SCHEMA_VERSION + 1)
    )

    assert schemas == expected


def test_model_and_native_probe_declare_the_same_current_schema() -> None:
    root = Path(__file__).parents[1]
    probe_path = root / "kicad_tooling/hwrepo/native_pcb_probe.py.in"
    scan_path = root / "kicad_tooling/hwrepo/native_pcb_probe_scan.py.in"
    native_model_schema = re.search(
        r"schema_version:\s*Literal\[\"(\d+)\"\]", probe_path.read_text()
    )
    native_output_schema = re.search(r'"schema_version":\s*"(\d+)"', scan_path.read_text())
    model_schemas = PcbConnectivitySnapshot.model_json_schema()["properties"]["schema_version"][
        "enum"
    ]

    assert native_model_schema is not None
    assert native_output_schema is not None
    assert int(native_model_schema.group(1)) == PCB_SNAPSHOT_CURRENT_SCHEMA_VERSION
    assert int(native_output_schema.group(1)) == PCB_SNAPSHOT_CURRENT_SCHEMA_VERSION
    assert max(int(version) for version in model_schemas) == PCB_SNAPSHOT_CURRENT_SCHEMA_VERSION
    assert frozenset(model_schemas) == PCB_SNAPSHOT_SUPPORTED_SCHEMAS
