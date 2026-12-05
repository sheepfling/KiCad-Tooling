"""Synthetic connector-map inputs shared by PCB return coverage regressions."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    NetlistContract,
    ProjectConfig,
    ValidationSummary,
)
from kicad_tooling.validate import hashes
from tests.connector_mapped_interface_support import install_synthetic_connector_interface_map


def install_synthetic_connector_return_map(
    root: Path,
    manifest_path: Path,
    connector_pins: Mapping[str, tuple[str, ...]],
    *,
    interface_id: str,
    basis: str,
) -> str:
    """Install a complete, source-bound return-role map in a disposable checkout."""
    return install_synthetic_connector_interface_map(
        root,
        manifest_path,
        connector_pins,
        interface_id=interface_id,
        basis=basis,
        role="return",
        revision="fixture-v1",
    )


def install_synthetic_netlist_summary(observed: NetlistContract, summary_path: Path) -> None:
    """Update disposable native-summary artifacts with a typed synthetic netlist."""
    from tests.electrical_parity_support import contract_netlist_xml

    netlist_path = summary_path.parent / "netlist.xml"
    netlist_path.write_text(contract_netlist_xml(observed), encoding="utf-8")
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "netlist.xml": digest(netlist_path),
                }
            }
        ),
    )


def refresh_synthetic_summary_source_binding(
    root: Path, config: ProjectConfig, summary_path: Path
) -> None:
    """Rebind fake native evidence after a synthetic PCB source is written."""
    summary = read_model(summary_path, ValidationSummary)
    current = hashes(root, config.source_roots)
    checks = dict(summary.checks)
    for key in ("source_scope", "source_unchanged"):
        checks[key] = checks[key].model_copy(update={"source_hashes": current})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
