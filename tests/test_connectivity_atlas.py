"""Source-bound all-net membership review and surface parity."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo import connectivity_atlas
from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.connectivity_atlas import (
    MAX_ATLAS_PINS,
    _atlas_records,
    build_connectivity_atlas,
)
from kicad_tooling.hwrepo.connectivity_atlas_models import ConnectivityAtlasReport
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.connectivity_atlas_support import add_native_atlas_summary
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.support import reference_root

pytestmark = [pytest.mark.parity_lint, pytest.mark.template_checkout]


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git", "build"))
    return root


def _observed() -> NetlistContract:
    return NetlistContract(
        components={
            "J1": ComponentContract(value="Header", footprint="Connector:Header"),
            "R1": ComponentContract(value="10k", footprint="Resistor:R_0603"),
        },
        nets={"SIGNAL": ("J1.1", "R1.1"), "RETURN": ("J1.2",)},
        unconnected_nets={"NC": ("R1.2",)},
        dnp_components=("R1",),
        component_symbols={"J1": "Connector_Generic:Conn_01x02", "R1": "Device:R"},
        pin_functions={"J1.1": "Signal", "R1.1": "Input"},
        pin_electrical_types={"J1.1": "passive", "R1.1": "input"},
    )


def test_atlas_keeps_connected_open_dnp_and_component_rows_distinct() -> None:
    components, pins = _atlas_records(_observed())
    assert [item.reference for item in components] == ["J1", "R1"]
    assert [item.net for item in pins] == ["RETURN", "SIGNAL", "SIGNAL", None]
    assert [item.state for item in pins] == [
        "CONNECTED",
        "CONNECTED",
        "CONNECTED",
        "UNCONNECTED",
    ]
    assert pins[2].function == "Input"
    assert pins[-1].unconnected_group == "NC"
    assert next(item for item in components if item.reference == "R1").dnp


def test_atlas_rejects_pin_without_component_record() -> None:
    observed = NetlistContract(components={}, nets={"SIGNAL": ("U9.1",)})
    with pytest.raises(ValueError, match="no matching component"):
        _atlas_records(observed)


def test_atlas_enforces_pin_row_bound() -> None:
    pins = tuple(f"R1.{number}" for number in range(1, MAX_ATLAS_PINS + 2))
    observed = NetlistContract(
        components={"R1": ComponentContract(value="Large fixture", footprint="")},
        nets={"BUS": pins},
    )
    with pytest.raises(ValueError, match="too many pins"):
        _atlas_records(observed)


def test_current_native_receipt_exports_searchable_hash_bound_atlas(repository: Path) -> None:
    native = add_native_atlas_summary(repository, repository / "examples/projects/controller")
    report = build_connectivity_atlas(
        repository, "controller", native, Path("build/connectivity-atlas/unit")
    )
    assert report.project_source_status == "CURRENT"
    assert report.native_summary_status == "FAIL"
    assert report.native_netlist_check_status == "FAIL"
    assert report.native_netlist_error
    assert report.netlist_sha256 == digest(native.parent / "netlist.xml")
    assert report.netlist_command_sha256 == digest(native.parent / "netlist.command.json")
    output = Path(report.output_directory)
    assert read_model(output / "connectivity-atlas.json", ConnectivityAtlasReport) == report
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "Pin membership" in page and "Native netlist finding" in page
    assert "power topology" in page and "PCB copper continuity" in page
    assert "https://" not in page and "http://" not in page
    assert digest(output / "index.html") == report.artifacts_sha256["index.html"]
    with pytest.raises(TypeError):
        report.artifacts_sha256["other.html"] = "0" * 64  # type: ignore[index]


def test_changed_project_source_or_native_netlist_stops_export(repository: Path) -> None:
    native = add_native_atlas_summary(repository, repository / "examples/projects/controller")
    project_board = repository / "examples/projects/controller/kicad/controller.kicad_pcb"
    project_board.write_bytes(project_board.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source"):
        build_connectivity_atlas(repository, "controller", native)
    project_board.write_bytes(project_board.read_bytes()[:-1])
    netlist = native.parent / "netlist.xml"
    netlist.write_text(netlist.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="netlist bytes"):
        build_connectivity_atlas(repository, "controller", native)


def test_atlas_rejects_summary_from_another_toolchain_catalog(repository: Path) -> None:
    native = add_native_atlas_summary(repository, repository / "examples/projects/controller")
    summary = read_model(native, ValidationSummary)
    source = summary.toolchains_catalog_source
    assert source is not None
    changed_source = CatalogSourceIdentity(
        path=source.path,
        sha256=("f" * 64 if source.sha256 != "f" * 64 else "e" * 64),
    )
    write_model(
        native,
        summary.model_copy(update={"toolchains_catalog_source": changed_source}),
    )

    with pytest.raises(ValueError, match="toolchain-catalog source differs"):
        build_connectivity_atlas(repository, "controller", native)


def test_catalog_change_during_atlas_render_stops_publication(
    repository: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    native = add_native_atlas_summary(repository, repository / "examples/projects/controller")
    catalog = repository / "catalog/toolchains.json"
    render = connectivity_atlas.render_connectivity_atlas

    def render_then_change(root: Path, report: ConnectivityAtlasReport) -> str:
        html = render(root, report)
        catalog.write_bytes(catalog.read_bytes() + b"\n")
        return html

    monkeypatch.setattr(connectivity_atlas, "render_connectivity_atlas", render_then_change)
    output = repository / "build/connectivity-atlas/stale-catalog"

    with pytest.raises(ValueError, match="catalog source changed"):
        build_connectivity_atlas(repository, "controller", native, output)

    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))


class _ConnectivityAtlasParity(McpParityHarness):
    async def _case_test_cli_mcp_connectivity_atlas_parity(self) -> None:
        native = add_native_atlas_summary(self.root, self.island)
        native_relative = native.relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.connectivity_atlas",
            ConnectivityAtlasReport,
            "--project",
            "controller",
            "--native-summary",
            native_relative,
            "--output",
            "build/connectivity-atlas/cli",
        )
        arguments = {
            "project_id": "controller",
            "native_summary": native_relative,
            "view_id": "mcp",
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue(
                (await client.call_tool("export_connectivity_atlas", arguments)).is_error
            )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_connectivity_atlas", ConnectivityAtlasReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


def test_cli_mcp_connectivity_atlas_parity() -> None:
    run_mcp_parity(_ConnectivityAtlasParity, "_case_test_cli_mcp_connectivity_atlas_parity")
