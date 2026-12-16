"""Shared result checks for native connector fixture reports."""

from __future__ import annotations


def assert_connector_result_sources(results, version, cases):
    for case in cases:
        result = results[f"connector-return-fixture/{case}"]
        assert result["kicad_version"] == version
        assert result["repeatable"] == "true"


def normalized_connector_return_patterns(results):
    cases = (
        "return-positive-rail-fault",
        "return-positive-rail-control",
        "return-vmot-positive-rail-fault",
        "return-vmot-positive-rail-control",
        "four-db9-fault",
        "four-db9-control",
        "four-db9-neutral-fault",
        "four-db9-neutral-control",
        "peer-power-fault",
        "peer-power-control",
        "peer-pin-outlier-fault",
        "peer-pin-outlier-control",
        "footprint-alias-numeric-fault",
        "footprint-alias-numeric-control",
        "footprint-alias-numeric-open-fault",
        "peer-pin-part-id-open-fault",
        "part-id-all-open-generic-peer-fault",
        "peer-pin-part-id-common-control",
        "peer-pin-part-id-split-fault",
        "two-peer-open-fault",
        "two-peer-no-connect-fault",
        "two-peer-common-control",
        "all-open-generic-peer-fault",
        "all-open-generic-peer-control",
        "all-open-generic-signal-peer-fault",
        "all-open-generic-signal-peer-control",
        "single-offboard-port-control",
        "peer-pin-minority-fault",
        "peer-pin-divergence-fault",
        "generic-placeholder-divergence-fault",
        "generic-placeholder-control",
        "peer-scope-split-return-fault",
        "reviewed-role-fault",
        "reviewed-role-control",
        "reviewed-supply-fault",
        "reviewed-supply-control",
        "reviewed-supply-domain-control",
        "reviewed-supply-domain-sharing-fault",
        "reviewed-supply-scope-review",
        "mapped-named-power-open",
        "mapped-interface-signal-unassigned-fault",
        "mapped-interface-signal-unassigned-control",
        "mapped-distinct-signals-share-net",
        "mapped-cross-supply",
        "mapped-cross-return",
        "mapped-named-return-split",
        "mapped-named-supply-split",
        "mapped-same-signal-split-nets",
        "mapped-interface-shield-unassigned-fault",
        "mapped-interface-shield-unassigned-control",
        "stateful-contact-fault",
        "stateful-contact-control",
        "unconnected-generic-power-input-fault",
        "unconnected-generic-power-input-control",
    )
    return {
        case: results[f"connector-return-fixture/{case}"]["normalized_netlist_sha256"]
        for case in cases
    }
