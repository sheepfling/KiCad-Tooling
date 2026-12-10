"""Contract coverage between reviewed connector returns and ground domains."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo import grounding_connector_return_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.grounding_connector_return_coverage import (
    grounding_connector_return_coverage_check,
    source_bound_grounding_connector_return_coverage_check,
)
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]

_NETLIST_HASH = "a" * 64
_MANIFEST_HASH = "b" * 64
_CATALOG_HASH = "c" * 64


def _coverage(
    *,
    status: Literal["COMPLETE", "INCOMPLETE"] = "COMPLETE",
    catalog_identity: bool = True,
    pins: tuple[str, ...] = ("J1.7", "J1.9"),
    nets_by_pin: Mapping[str, tuple[str, ...]] | None = None,
) -> ConnectorCoverageReport:
    mapped = tuple(
        ConnectorMappedPinEvidence(
            interface_pin_number=pin.rsplit(".", 1)[1],
            interface_signal="SYNTHETIC_RETURN",
            component_pin=pin,
            role="return",
            symbol_function="Pin_" + pin.rsplit(".", 1)[1],
            nets=(nets_by_pin or {}).get(pin, ()),
        )
        for pin in pins
    )
    return ConnectorCoverageReport(
        status=status,
        scope="Synthetic reviewed connector return map",
        netlist_sha256=_NETLIST_HASH,
        project_manifest_sha256=_MANIFEST_HASH,
        inventory_review_basis="Synthetic complete connector inventory",
        interface_catalog_path="catalog/interfaces.json" if catalog_identity else None,
        interface_catalog_sha256=_CATALOG_HASH if catalog_identity else None,
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="COVERED",
                interface_id="synthetic-port",
                basis="Synthetic source-matched connector review",
                interface_pin_map={pin.rsplit(".", 1)[1]: pin for pin in pins},
                mapped_pins=mapped,
            ),
        ),
    )


def _observed(
    *,
    recognized_return: bool = False,
    nets: Mapping[str, tuple[str, ...]] | None = None,
) -> NetlistContract:
    functions = (
        {"J1.7": "GND", "J1.9": "GND"}
        if recognized_return
        else {
            "J1.7": "Pin_7",
            "J1.9": "Pin_9",
        }
    )
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets=dict(nets or {"COMMON_RETURN": ("J1.7", "J1.9")}),
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("7", "9")},
        pin_functions=functions,
    )


def _requirement(pins: tuple[str, ...], *, scope: bool = True) -> GroundingAnalysis:
    return GroundingAnalysis(
        basis="Synthetic reviewed connector return contract",
        domains=(GroundDomain(net="COMMON_RETURN", pins=pins),),
        connector_return_scope=("all_reviewed_connector_return_pins" if scope else None),
    )


def test_connector_return_coverage_requires_generic_role_pins_in_domains() -> None:
    coverage = _coverage()
    observed = _observed()
    complete = grounding_connector_return_coverage_check(
        _requirement(("J1.7", "J1.9")), coverage, observed
    )
    incomplete = grounding_connector_return_coverage_check(
        _requirement(("J1.7",)), coverage, observed
    )

    assert complete.status == "PASS"
    assert "All 2 source-reviewed connector return-role pins" in complete.detail
    assert _NETLIST_HASH in complete.detail
    assert _MANIFEST_HASH in complete.detail
    assert _CATALOG_HASH in complete.detail
    assert incomplete.status == "FAIL"
    assert "J1.9" in incomplete.detail


def test_reviewed_return_coverage_preserves_explicitly_isolated_domains() -> None:
    nets = {
        "SERIAL_1_GND": ("J1.7",),
        "SERIAL_2_GND": ("J1.9",),
    }
    observed = _observed(nets=nets)
    coverage = _coverage(nets_by_pin={"J1.7": ("SERIAL_1_GND",), "J1.9": ("SERIAL_2_GND",)})
    isolated = GroundingAnalysis(
        basis="Synthetic reviewed pinout requires isolated connector returns",
        domains=(
            GroundDomain(net="SERIAL_1_GND", pins=("J1.7",)),
            GroundDomain(net="SERIAL_2_GND", pins=("J1.9",)),
        ),
        connector_return_scope="all_reviewed_connector_return_pins",
    )

    coverage_check = grounding_connector_return_coverage_check(isolated, coverage, observed)

    assert coverage_check.status == "PASS"
    assert all(item.status == "PASS" for item in grounding_checks(isolated, observed))


def test_return_coverage_pass_does_not_mask_a_common_domain_mismatch() -> None:
    nets = {
        "SERIAL_1_GND": ("J1.7",),
        "SERIAL_2_GND": ("J1.9",),
    }
    observed = _observed(nets=nets)
    coverage = _coverage(nets_by_pin={"J1.7": ("SERIAL_1_GND",), "J1.9": ("SERIAL_2_GND",)})
    common = _requirement(("J1.7", "J1.9"))

    coverage_check = grounding_connector_return_coverage_check(common, coverage, observed)
    grounding = {item.id: item for item in grounding_checks(common, observed)}

    assert coverage_check.status == "PASS"
    assert grounding["grounding/COMMON_RETURN"].status == "FAIL"


def test_connector_return_coverage_accepts_only_current_recognized_pin_exceptions() -> None:
    coverage = _coverage()
    observed = _observed(recognized_return=True)
    exception = _requirement(("J1.7",)).model_copy(
        update={"reviewed_return_pin_exceptions": {"J1.9": "Reviewed isolated return contact"}}
    )
    stale_exception = _requirement(("J1.7",)).model_copy(
        update={"reviewed_return_pin_exceptions": {"J1.8": "Stale pin exception"}}
    )

    assert grounding_connector_return_coverage_check(exception, coverage, observed).status == "PASS"
    stale = grounding_connector_return_coverage_check(stale_exception, coverage, observed)
    assert stale.status == "FAIL"
    assert "J1.9" in stale.detail


def test_connector_return_coverage_blocks_incomplete_or_unbound_inventory() -> None:
    spec = _requirement(("J1.7", "J1.9"))
    observed = _observed()

    incomplete = grounding_connector_return_coverage_check(
        spec, _coverage(status="INCOMPLETE"), observed
    )
    unbound_catalog = grounding_connector_return_coverage_check(
        spec, _coverage(catalog_identity=False), observed
    )
    no_manifest = grounding_connector_return_coverage_check(
        spec, _coverage().model_copy(update={"project_manifest_sha256": None}), observed
    )

    assert incomplete.status == "FAIL"
    assert "status=INCOMPLETE" in incomplete.detail
    assert unbound_catalog.status == "FAIL"
    assert "source-bound interface catalog" in unbound_catalog.detail
    assert no_manifest.status == "FAIL"
    assert "project-manifest digest" in no_manifest.detail


def test_source_bound_wrapper_requires_native_and_manifest_identity() -> None:
    result = source_bound_grounding_connector_return_coverage_check(
        Path("."),
        object(),  # type: ignore[arg-type]
        _requirement(("J1.7", "J1.9")),
        _observed(),
        netlist_sha256=None,
        project_manifest_sha256=_MANIFEST_HASH,
    )

    assert result.status == "FAIL"
    assert "current source-bound netlist" in result.detail


def test_source_bound_wrapper_rejects_coverage_bound_to_another_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stale_coverage = _coverage().model_copy(update={"netlist_sha256": "d" * 64})
    monkeypatch.setattr(
        grounding_connector_return_coverage,
        "connector_coverage_from_project",
        lambda *_args, **_kwargs: stale_coverage,
    )

    result = source_bound_grounding_connector_return_coverage_check(
        Path("."),
        object(),  # type: ignore[arg-type]
        _requirement(("J1.7", "J1.9")),
        _observed(),
        netlist_sha256=_NETLIST_HASH,
        project_manifest_sha256=_MANIFEST_HASH,
    )

    assert result.status == "FAIL"
    assert "source identities do not match" in result.detail


def test_disabled_connector_return_coverage_is_not_configured() -> None:
    result = grounding_connector_return_coverage_check(
        _requirement(("J1.7", "J1.9"), scope=False),
        _coverage(),
        _observed(),
    )

    assert result.status == "NOT_CONFIGURED"
