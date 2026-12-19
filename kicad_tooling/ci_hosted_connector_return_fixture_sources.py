"""Source manifest and digests for synthetic connector native fixtures."""

from __future__ import annotations

from pathlib import Path

from . import ci_hosted_component_power_fixture_sources as component_power_fixtures
from . import (
    ci_hosted_connector_generic_power_peer_unanchored_open_outlier_fixture_sources as unanchored_generic_power_peer_fixtures,
)
from . import ci_hosted_connector_peer_fixture_sources as peer_fixtures
from . import ci_hosted_connector_return_power_fixture_sources as power_fixtures
from . import ci_hosted_connector_return_source_hashes as source_hashes
from . import ci_hosted_named_power_input_fixture_sources as named_power_input_fixtures
from . import ci_hosted_named_return_fixture_sources as named_return_fixtures

CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES = source_hashes.CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES


def connector_return_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the named, tooling-owned connector fixture sources."""
    return {
        "global-local-name-fault": fixture_root / "schematic-global-local-name/fault.kicad_sch",
        "global-local-name-control": fixture_root / "schematic-global-local-name/control.kicad_sch",
        "net-label-typo-fault": fixture_root / "schematic-net-label-typo/fault.kicad_sch",
        "net-label-typo-control": fixture_root / "schematic-net-label-typo/control.kicad_sch",
        "named-single-pin-generated": fixture_root
        / "schematic-named-single-pin/generated-control.kicad_sch",
        "named-single-pin-fault": fixture_root / "schematic-named-single-pin/fault.kicad_sch",
        "named-single-pin-control": fixture_root / "schematic-named-single-pin/control.kicad_sch",
        "net-name-collision-fault": fixture_root / "schematic-net-name-collision/fault.kicad_sch",
        "net-name-collision-control": fixture_root
        / "schematic-net-name-collision/control.kicad_sch",
        "power-separation-fault": fixture_root
        / "connector-power-separation-native/fault.kicad_sch",
        "power-separation-control": fixture_root
        / "connector-power-separation-native/control.kicad_sch",
        "fault": fixture_root / "cohort-connector-ground-domains/fault.kicad_sch",
        "control": fixture_root / "cohort-connector-ground-domains/control.kicad_sch",
        "return-positive-rail-fault": fixture_root / "return-pin-positive-rail/fault.kicad_sch",
        "return-positive-rail-control": fixture_root / "return-pin-positive-rail/control.kicad_sch",
        "return-vmot-positive-rail-fault": fixture_root
        / "return-pin-positive-rail/vmot-fault.kicad_sch",
        "return-vmot-positive-rail-control": fixture_root
        / "return-pin-positive-rail/vmot-control.kicad_sch",
        "cross-symbol-fault": fixture_root
        / "cohort-cross-symbol-connectors/cross-symbol-fault.kicad_sch",
        "cross-symbol-control": fixture_root
        / "cohort-cross-symbol-connectors/cross-symbol-control.kicad_sch",
        "cross-symbol-compound-fault": fixture_root
        / "cohort-cross-symbol-connectors/cross-symbol-compound-fault.kicad_sch",
        "cross-symbol-compound-control": fixture_root
        / "cohort-cross-symbol-connectors/cross-symbol-compound-control.kicad_sch",
        "cross-symbol-open": fixture_root
        / "cohort-cross-symbol-connectors/cross-symbol-open.kicad_sch",
        "mapped-cross-supply": fixture_root / "mapped-cross-supply/split.kicad_sch",
        "mapped-cross-return": fixture_root / "mapped-cross-return/split.kicad_sch",
        "mapped-named-return-split": fixture_root / "mapped-named-return-split/split.kicad_sch",
        "mapped-named-supply-split": fixture_root / "mapped-named-supply-split/split.kicad_sch",
        "mapped-supply-fault": fixture_root
        / "cohort-mapped-connector-supplies/split-supply-fault.kicad_sch",
        "mapped-supply-control": fixture_root
        / "cohort-mapped-connector-supplies/common-supply-control.kicad_sch",
        **power_fixtures.connector_return_power_fixture_sources(fixture_root),
        **unanchored_generic_power_peer_fixtures.fixture_sources(fixture_root),
        "four-db9-fault": fixture_root / "four-port-db9-returns/fault.kicad_sch",
        "four-db9-control": fixture_root / "four-port-db9-returns/control.kicad_sch",
        "four-db9-pwm-fault": fixture_root / "four-port-db9-returns/pwm-fault.kicad_sch",
        "four-db9-pwm-control": fixture_root / "four-port-db9-returns/pwm-control.kicad_sch",
        "cpu-numbered-fault": fixture_root / "four-port-db9-returns/cpu-numbered-fault.kicad_sch",
        "cpu-numbered-control": fixture_root
        / "four-port-db9-returns/cpu-numbered-control.kicad_sch",
        "four-db9-neutral-fault": fixture_root
        / "four-port-db9-returns/numeric-function-neutral-fault.kicad_sch",
        "four-db9-neutral-control": fixture_root
        / "four-port-db9-returns/numeric-function-neutral-control.kicad_sch",
        "ret-numbered-fault": fixture_root / "four-port-db9-returns/ret-numbered-fault.kicad_sch",
        "ret-unindexed-fault": fixture_root / "four-port-db9-returns/ret-unindexed-fault.kicad_sch",
        "avss-dvss-fault": fixture_root / "four-port-db9-returns/avss-dvss-fault.kicad_sch",
        "virtual-ground-com-control": fixture_root
        / "four-port-db9-returns/virtual-ground-com-control.kicad_sch",
        "ret-control": fixture_root / "four-port-db9-returns/ret-control.kicad_sch",
        "vss-control": fixture_root / "four-port-db9-returns/vss-control.kicad_sch",
        "peer-power-fault": fixture_root / "generic-peer-power-pin/fault.kicad_sch",
        "peer-power-control": fixture_root / "generic-peer-power-pin/control.kicad_sch",
        "peer-pin-outlier-fault": fixture_root
        / "generic-peer-pin-assignment-native/fault.kicad_sch",
        "peer-pin-outlier-control": fixture_root
        / "generic-peer-pin-assignment-native/control.kicad_sch",
        "peer-pin-part-id-open-fault": fixture_root
        / "connector-peer-part-id-native/fault.kicad_sch",
        "part-id-all-open-generic-peer-fault": fixture_root
        / "connector-peer-part-id-native/all-open-generic-fault.kicad_sch",
        "peer-pin-part-id-common-control": fixture_root
        / "connector-peer-part-id-native/control.kicad_sch",
        "peer-pin-part-id-split-fault": fixture_root
        / "connector-peer-part-id-native/split-assignment-fault.kicad_sch",
        "footprint-alias-fault": fixture_root / "connector-footprint-alias-native/fault.kicad_sch",
        "footprint-alias-control": fixture_root
        / "connector-footprint-alias-native/control.kicad_sch",
        "footprint-alias-unanchored-fault": fixture_root
        / "connector-footprint-alias-native/unanchored-fault.kicad_sch",
        "footprint-alias-unanchored-partial-open-fault": fixture_root
        / "connector-footprint-alias-native/unanchored-partial-open-fault.kicad_sch",
        "footprint-alias-unanchored-split-open-fault": fixture_root
        / "connector-footprint-alias-native/unanchored-split-open-fault.kicad_sch",
        "footprint-alias-unanchored-split-open-anchor-control": fixture_root
        / "connector-footprint-alias-native/unanchored-split-open-anchor-control.kicad_sch",
        "footprint-alias-open-fault": fixture_root
        / "connector-footprint-alias-native/open-fault.kicad_sch",
        "footprint-alias-all-open-fault": fixture_root
        / "connector-footprint-alias-native/all-open-fault.kicad_sch",
        "footprint-alias-numeric-fault": fixture_root
        / "connector-footprint-alias-native/numeric-fault.kicad_sch",
        "footprint-alias-numeric-control": fixture_root
        / "connector-footprint-alias-native/numeric-control.kicad_sch",
        "footprint-alias-numeric-open-fault": fixture_root
        / "connector-footprint-alias-native/numeric-open-fault.kicad_sch",
        "footprint-alias-named-power-input-fault": fixture_root
        / "connector-footprint-named-power-input-native/fault.kicad_sch",
        "footprint-alias-named-power-input-control": fixture_root
        / "connector-footprint-named-power-input-native/control.kicad_sch",
        "footprint-alias-named-signal-input-fault": fixture_root
        / "connector-footprint-named-signal-input-native/fault.kicad_sch",
        "footprint-alias-named-signal-input-control": fixture_root
        / "connector-footprint-named-signal-input-native/control.kicad_sch",
        "footprint-alias-named-power-output-fault": fixture_root
        / "connector-footprint-named-power-output-native/fault.kicad_sch",
        "footprint-alias-named-power-output-control": fixture_root
        / "connector-footprint-named-power-output-native/control.kicad_sch",
        "footprint-alias-named-signal-output-fault": fixture_root
        / "connector-footprint-named-signal-output-native/fault.kicad_sch",
        "footprint-alias-named-signal-output-control": fixture_root
        / "connector-footprint-named-signal-output-native/control.kicad_sch",
        "footprint-alias-named-signal-mode-dependent-open-fault": fixture_root
        / "connector-footprint-named-signal-mode-dependent-open-native/fault.kicad_sch",
        "footprint-alias-named-signal-mode-dependent-open-control": fixture_root
        / "connector-footprint-named-signal-mode-dependent-open-native/control.kicad_sch",
        "footprint-alias-named-passive-open-fault": fixture_root
        / "connector-footprint-named-passive-open-native/fault.kicad_sch",
        "footprint-alias-named-passive-open-control": fixture_root
        / "connector-footprint-named-passive-open-native/control.kicad_sch",
        "footprint-alias-named-return-open-fault": fixture_root
        / "connector-footprint-named-return-open-native/fault.kicad_sch",
        "footprint-alias-named-return-open-control": fixture_root
        / "connector-footprint-named-return-open-native/control.kicad_sch",
        "footprint-alias-named-return-unanchored-open-fault": fixture_root
        / "connector-footprint-named-return-unanchored-open-native/fault.kicad_sch",
        "footprint-alias-named-return-unanchored-open-control": fixture_root
        / "connector-footprint-named-return-unanchored-open-native/control.kicad_sch",
        "footprint-alias-named-signal-all-open-fault": fixture_root
        / "connector-footprint-named-signal-all-open-native/fault.kicad_sch",
        "footprint-alias-named-signal-all-open-control": fixture_root
        / "connector-footprint-named-signal-output-native/control.kicad_sch",
        "footprint-alias-named-signal-unanchored-all-open-fault": fixture_root
        / "connector-footprint-named-signal-unanchored-all-open-native/fault.kicad_sch",
        "footprint-alias-named-signal-unanchored-all-open-control": fixture_root
        / "connector-footprint-named-signal-unanchored-all-open-native/control.kicad_sch",
        "footprint-alias-named-signal-divergence-fault": fixture_root
        / "connector-footprint-named-signal-divergence-native/fault.kicad_sch",
        "footprint-alias-named-signal-unanchored-divergence-fault": fixture_root
        / "connector-footprint-named-signal-unanchored-divergence-native/fault.kicad_sch",
        "footprint-alias-named-signal-unanchored-divergence-control": fixture_root
        / "connector-footprint-named-signal-unanchored-divergence-native/control.kicad_sch",
        "footprint-alias-named-power-output-unanchored-open-fault": fixture_root
        / "connector-footprint-named-power-output-unanchored-open-native/fault.kicad_sch",
        "footprint-alias-named-power-output-unanchored-open-control": fixture_root
        / "connector-footprint-named-power-output-unanchored-open-native/control.kicad_sch",
        "footprint-alias-named-signal-unanchored-open-fault": fixture_root
        / "connector-footprint-named-signal-unanchored-open-native/fault.kicad_sch",
        "footprint-alias-named-signal-unanchored-open-control": fixture_root
        / "connector-footprint-named-signal-unanchored-open-native/control.kicad_sch",
        "footprint-alias-named-passive-divergence-fault": fixture_root
        / "connector-footprint-named-passive-divergence-native/fault.kicad_sch",
        "footprint-alias-named-passive-divergence-control": fixture_root
        / "connector-footprint-named-passive-divergence-native/control.kicad_sch",
        "footprint-alias-named-passive-unanchored-divergence-fault": fixture_root
        / "connector-footprint-named-passive-unanchored-divergence-native/fault.kicad_sch",
        "footprint-alias-named-passive-unanchored-divergence-control": fixture_root
        / "connector-footprint-named-passive-unanchored-divergence-native/control.kicad_sch",
        "footprint-alias-peer-metadata-fault": fixture_root
        / "connector-footprint-peer-metadata-native/fault.kicad_sch",
        "footprint-alias-peer-metadata-control": fixture_root
        / "connector-footprint-peer-metadata-native/control.kicad_sch",
        "footprint-alias-peer-metadata-open-fault": fixture_root
        / "connector-footprint-peer-metadata-open-native/fault.kicad_sch",
        "footprint-alias-peer-metadata-open-control": fixture_root
        / "connector-footprint-peer-metadata-open-native/control.kicad_sch",
        "footprint-alias-peer-missing-metadata-fault": fixture_root
        / "connector-footprint-peer-missing-metadata-native/fault.kicad_sch",
        "footprint-alias-peer-missing-metadata-control": fixture_root
        / "connector-footprint-peer-missing-metadata-native/control.kicad_sch",
        "footprint-alias-peer-missing-metadata-open-fault": fixture_root
        / "connector-footprint-peer-missing-metadata-open-native/fault.kicad_sch",
        "footprint-alias-peer-missing-metadata-open-control": fixture_root
        / "connector-footprint-peer-missing-metadata-open-native/control.kicad_sch",
        "footprint-alias-part-id-peer-missing-metadata-fault": fixture_root
        / "connector-part-id-peer-missing-metadata-native/fault.kicad_sch",
        "footprint-alias-part-id-peer-missing-metadata-control": fixture_root
        / "connector-part-id-peer-missing-metadata-native/control.kicad_sch",
        "footprint-alias-named-power-input-divergence-fault": fixture_root
        / "connector-footprint-named-power-input-divergence-native/fault.kicad_sch",
        "footprint-alias-named-power-input-divergence-control": fixture_root
        / "connector-footprint-named-power-input-divergence-native/control.kicad_sch",
        "footprint-alias-same-voltage-power-input-fault": fixture_root
        / "connector-footprint-same-voltage-power-input-native/fault.kicad_sch",
        "footprint-alias-same-voltage-power-input-control": fixture_root
        / "connector-footprint-same-voltage-power-input-native/control.kicad_sch",
        "footprint-alias-distinct-voltage-power-input-fault": fixture_root
        / "connector-footprint-distinct-voltage-power-input-native/fault.kicad_sch",
        "footprint-alias-distinct-voltage-power-input-control": fixture_root
        / "connector-footprint-distinct-voltage-power-input-native/control.kicad_sch",
        "footprint-alias-named-power-input-all-open-fault": fixture_root
        / "connector-footprint-named-power-input-all-open-native/fault.kicad_sch",
        "footprint-alias-named-power-input-all-open-control": fixture_root
        / "connector-footprint-named-power-input-all-open-native/control.kicad_sch",
        "footprint-alias-named-power-output-all-open-fault": fixture_root
        / "connector-footprint-named-power-output-all-open-native/fault.kicad_sch",
        "footprint-alias-named-power-output-all-open-control": fixture_root
        / "connector-footprint-named-power-output-divergence-native/control.kicad_sch",
        "footprint-alias-named-power-output-divergence-fault": fixture_root
        / "connector-footprint-named-power-output-divergence-native/fault.kicad_sch",
        "footprint-alias-named-power-output-divergence-control": fixture_root
        / "connector-footprint-named-power-output-divergence-native/control.kicad_sch",
        "footprint-alias-named-power-output-unanchored-divergence-fault": fixture_root
        / "connector-footprint-named-power-output-unanchored-divergence-native/fault.kicad_sch",
        "footprint-alias-named-power-output-unanchored-divergence-control": fixture_root
        / "connector-footprint-named-power-output-unanchored-divergence-native/control.kicad_sch",
        **named_power_input_fixtures.named_power_input_fixture_sources(fixture_root),
        **peer_fixtures.connector_peer_fixture_sources(fixture_root),
        **named_return_fixtures.named_return_fixture_sources(fixture_root),
        "peer-pin-minority-fault": fixture_root
        / "generic-peer-pin-assignment-native/minority-fault.kicad_sch",
        "peer-pin-divergence-fault": fixture_root
        / "generic-peer-pin-assignment-native/divergence-fault.kicad_sch",
        "generic-placeholder-divergence-fault": fixture_root
        / "generic-peer-pin-assignment-native/generic-placeholder-divergence-fault.kicad_sch",
        "peer-scope-split-return-fault": fixture_root
        / "generic-peer-pin-assignment-native/peer-scope-split-return-fault.kicad_sch",
        "generic-placeholder-control": fixture_root
        / "generic-peer-pin-assignment-native/generic-placeholder-control.kicad_sch",
        "two-peer-open-fault": fixture_root
        / "generic-peer-pin-assignment-native/two-peer-open-fault.kicad_sch",
        "two-peer-no-connect-fault": fixture_root
        / "generic-peer-pin-assignment-native/two-peer-no-connect-fault.kicad_sch",
        "two-peer-common-control": fixture_root
        / "generic-peer-pin-assignment-native/two-peer-common-control.kicad_sch",
        "all-open-generic-peer-fault": fixture_root
        / "generic-peer-pin-all-open-native/fault.kicad_sch",
        "all-open-generic-peer-control": fixture_root
        / "generic-peer-pin-all-open-native/control.kicad_sch",
        "all-open-generic-signal-peer-fault": fixture_root
        / "generic-peer-signal-pin-all-open-native/fault.kicad_sch",
        "all-open-generic-signal-peer-control": fixture_root
        / "generic-peer-signal-pin-all-open-native/control.kicad_sch",
        "all-open-generic-signal-types-fault": fixture_root
        / "generic-peer-signal-pin-types-native/fault.kicad_sch",
        "all-open-generic-signal-types-control": fixture_root
        / "generic-peer-signal-pin-types-native/control.kicad_sch",
        "single-offboard-port-control": fixture_root
        / "generic-peer-pin-assignment-native/single-offboard-port-control.kicad_sch",
        "unconnected-generic-power-input-fault": fixture_root
        / "unconnected-generic-power-input-connector/fault.kicad_sch",
        "unconnected-generic-power-input-control": fixture_root
        / "unconnected-generic-power-input-connector/control.kicad_sch",
        "unconnected-named-supply-fault": fixture_root
        / "unconnected-named-connector-pins/supply-fault.kicad_sch",
        "unconnected-named-return-fault": fixture_root
        / "unconnected-named-connector-pins/return-fault.kicad_sch",
        "unconnected-named-power-control": fixture_root
        / "unconnected-named-connector-pins/control.kicad_sch",
        "unconnected-named-component-supply-fault": fixture_root
        / "unconnected-named-component-pins/supply-fault.kicad_sch",
        "unconnected-named-component-return-fault": fixture_root
        / "unconnected-named-component-pins/return-fault.kicad_sch",
        "unconnected-named-component-power-control": fixture_root
        / "unconnected-named-component-pins/control.kicad_sch",
        "unconnected-component-shield-pin-fault": fixture_root
        / "component-shield-pin-native/fault.kicad_sch",
        "connected-component-shield-pin-control": fixture_root
        / "component-shield-pin-native/control.kicad_sch",
        **component_power_fixtures.component_power_fixture_sources(fixture_root),
        **component_power_fixtures.repeated_supply_pin_fixture_sources(fixture_root),
        "repeated-signal-pin-fault": fixture_root
        / "repeated-signal-pin-functions-native/fault.kicad_sch",
        "repeated-signal-pin-control": fixture_root
        / "repeated-signal-pin-functions-native/control.kicad_sch",
        "repeated-signal-pin-unassigned-fault": fixture_root
        / "repeated-signal-pin-unassigned-native/fault.kicad_sch",
        "repeated-signal-pin-unassigned-control": fixture_root
        / "repeated-signal-pin-unassigned-native/control.kicad_sch",
        "split-named-component-return-fault": fixture_root
        / "component-return-pin-domains/fault.kicad_sch",
        "common-named-component-return-control": fixture_root
        / "component-return-pin-domains/control.kicad_sch",
        "unconnected-generic-component-power-input-fault": fixture_root
        / "generic-component-power-input/fault.kicad_sch",
        "unconnected-generic-component-power-input-control": fixture_root
        / "generic-component-power-input/control.kicad_sch",
        "unconnected-generic-component-power-input-no-connect-fault": fixture_root
        / "generic-component-power-input/no-connect-fault.kicad_sch",
        "unconnected-generic-component-power-input-dnp-control": fixture_root
        / "generic-component-power-input/dnp-control.kicad_sch",
        "peer-generic-power-input-fault": fixture_root
        / "generic-peer-power-input-assignment/fault.kicad_sch",
        "peer-generic-power-input-control": fixture_root
        / "generic-peer-power-input-assignment/control.kicad_sch",
        "peer-named-power-input-open-fault": fixture_root
        / "named-peer-power-input-open/fault.kicad_sch",
        "peer-named-power-input-open-control": fixture_root
        / "named-peer-power-input-open/control.kicad_sch",
        "peer-named-power-input-divergence-fault": fixture_root
        / "named-peer-power-input-divergence/fault.kicad_sch",
        "peer-named-power-input-divergence-control": fixture_root
        / "named-peer-power-input-divergence/control.kicad_sch",
        "peer-named-power-input-all-open-fault": fixture_root
        / "named-peer-power-input-all-open/fault.kicad_sch",
        "peer-named-power-input-all-open-control": fixture_root
        / "named-peer-power-input-all-open/control.kicad_sch",
        "connector-named-power-input-open-fault": fixture_root
        / "connector-named-power-input-peer-native/fault.kicad_sch",
        "connector-named-power-input-open-control": fixture_root
        / "connector-named-power-input-peer-native/control.kicad_sch",
        "connector-named-power-input-all-open-fault": fixture_root
        / "connector-named-power-input-peer-native/all-open-fault.kicad_sch",
        "connector-named-power-input-divergent-fault": fixture_root
        / "connector-named-power-input-peer-native/divergent-fault.kicad_sch",
        "connector-named-power-output-open-fault": fixture_root
        / "connector-named-power-output-peer-native/fault.kicad_sch",
        "connector-named-power-output-open-control": fixture_root
        / "connector-named-power-output-peer-native/control.kicad_sch",
        "connector-named-power-output-all-open-fault": fixture_root
        / "connector-named-power-output-peer-native/all-open-fault.kicad_sch",
        "connector-named-power-output-divergent-fault": fixture_root
        / "connector-named-power-output-peer-native/divergent-fault.kicad_sch",
        "component-peer-assignment-outlier-fault": fixture_root
        / "generic-component-peer-pin-assignment-outlier/fault.kicad_sch",
        "component-peer-assignment-outlier-control": fixture_root
        / "generic-component-peer-pin-assignment-outlier/control.kicad_sch",
        "mapped-named-power-open": fixture_root / "mapped-named-power-open/fault.kicad_sch",
        "mapped-interface-signal-unassigned-fault": fixture_root
        / "mapped-interface-signal-native/fault.kicad_sch",
        "mapped-interface-signal-unassigned-control": fixture_root
        / "mapped-interface-signal-native/control.kicad_sch",
        "mapped-distinct-signals-share-net": fixture_root
        / "mapped-distinct-signals-shared-net/shared-net.kicad_sch",
        "mapped-same-signal-split-nets": fixture_root
        / "mapped-repeated-signal-split-nets/split-signal.kicad_sch",
        "mapped-interface-shield-unassigned-fault": fixture_root
        / "mapped-interface-shield-native/fault.kicad_sch",
        "mapped-interface-shield-unassigned-control": fixture_root
        / "mapped-interface-shield-native/control.kicad_sch",
        "stateful-contact-fault": fixture_root / "stateful-connector-contacts/fault.kicad_sch",
        "stateful-contact-control": fixture_root / "stateful-connector-contacts/control.kicad_sch",
    }
