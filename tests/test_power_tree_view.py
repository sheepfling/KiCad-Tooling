"""Authored power rail diagram, native membership, and CLI/MCP parity."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Literal, cast

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_simulation_models import PowerAnalysis
from kicad_tooling.hwrepo.electrical_view_evidence import load_electrical_view_evidence
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.netlist_membership import net_pin_membership
from kicad_tooling.hwrepo.power_tree_view import build_power_tree_view
from kicad_tooling.hwrepo.power_tree_view_models import PowerTreeViewReport
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)
from tests.electrical_simulation_support import ISLAND, install_fixture
from tests.electrical_view_support import saved_electrical_view
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.power_tree_view_support import attach_power_tree_board_snapshot
from tests.support import reference_root

pytestmark = pytest.mark.template_checkout


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git", "build"))
    return root


def authored_contract(
    root: Path,
    *,
    budget_failure: bool = False,
    source_selection: Literal["all", "any"] = "all",
) -> ElectricalAnalysisContract:
    contract = install_fixture(root)
    power = contract.power
    if budget_failure:
        assert isinstance(power, PowerAnalysis)
        rail = power.rails[0].model_copy(
            update={
                "continuous_limit_a": 0.01,
                "peak_limit_a": 1.0,
                "peak_duration_limit_s": 0.0005,
            }
        )
        power = power.model_copy(update={"rails": (rail,)})
    updated = contract.model_copy(
        update={
            "power": power,
            "power_connectivity": power_connectivity_requirement(source_selection=source_selection),
        }
    )
    project_contract = root / ISLAND / "tests/electrical.json"
    write_model(project_contract, updated)
    return read_model(project_contract, ElectricalAnalysisContract)


def test_authored_rail_and_budget_join_exact_native_membership(repository: Path) -> None:
    contract = authored_contract(repository)
    observed = power_connectivity_netlist()
    receipt = saved_electrical_view(repository, contract, observed)
    view = build_power_tree_view(repository, receipt, "supply", Path("build/power-tree-view/valid"))
    assert view.observation_status == "RETAINED"
    assert view.source_status == "CURRENT"
    assert view.analysis_status == "PASS"
    assert view.net == "VIN_IN"
    assert [item.check_status for item in (*view.source_groups, *view.loads)] == ["PASS", "PASS"]
    assert view.source_groups[0].selection == "all"
    assert view.source_groups[0].endpoints[0].observed_symbol == "Synthetic:PowerInput"
    assert view.source_groups[0].endpoints[0].observed_dnp is False
    assert view.budget is not None
    assert (view.budget.steady_status, view.budget.startup_status) == ("PASS", "PASS")
    assert view.budget.steady_demand_a == 0.05
    assert view.analysis_source_sha256
    assert not view.undeclared_pins
    path = Path(view.output_directory)
    assert read_model(path / "power-tree-view.json", PowerTreeViewReport) == view
    assert digest(path / "index.html") == view.artifacts_sha256["index.html"]
    with pytest.raises(TypeError):
        view.artifacts_sha256["other.html"] = "0" * 64  # type: ignore[index]
    html = (path / "index.html").read_text(encoding="utf-8")
    assert "Sources" in html and "Loads" in html
    assert "simultaneous-load budget, not measured current" in html
    assert "https://" not in html and "http://" not in html


def test_native_board_overlay_shows_exact_pads_and_copper_group(repository: Path) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    attach_power_tree_board_snapshot(repository, receipt)

    view = build_power_tree_view(repository, receipt, "supply")

    assert view.pcb_native_status == "CURRENT"
    assert view.pcb_snapshot_sha256 and view.pcb_board_sha256
    assert view.pcb_kicad_version and view.pcb_image
    assert {item.status for item in view.pcb_endpoints} == {"MATCHED"}
    assert len({item.copper_component for item in view.pcb_endpoints}) == 1
    assert view.pcb_undeclared_pads == ("C40.1",)
    assert len(view.pcb_copper_components) == 1
    assert {item.pad for item in view.pcb_copper_components[0].pads} == {
        "J40.1",
        "J41.1",
        "U40.1",
        "U41.1",
        "C40.1",
    }
    output = Path(view.output_directory)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert 'aria-label="Native PCB copper group copper-group-1"' in html
    assert "Native PCB copper" in html and "C40.1" in html
    assert "manufactured continuity" in html
    assert read_model(output / "power-tree-view.json", PowerTreeViewReport) == view
    assert digest(output / "index.html") == view.artifacts_sha256["index.html"]


@pytest.mark.slow
def test_offline_power_tree_uses_responsive_columns_and_no_network(
    repository: Path, tmp_path: Path
) -> None:
    browser_name = os.environ.get("KICAD_VIEWER_BROWSER")
    if not browser_name:
        pytest.skip("Set KICAD_VIEWER_BROWSER to a Chrome-family browser executable")
    browser = Path(browser_name)
    assert browser.is_file()
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    attach_power_tree_board_snapshot(repository, receipt)
    report = build_power_tree_view(repository, receipt, "supply")
    page = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    probe = """<script>try {
const columns=getComputedStyle(document.querySelector('.flow')).gridTemplateColumns.trim().split(/\\s+/).length;
const viewport=document.documentElement.clientWidth;
const copperPanel=document.querySelector('.panel');
const result={columns,overflow:document.documentElement.scrollWidth>viewport,
copperTableScrolls:copperPanel.scrollWidth>copperPanel.clientWidth,
resources:performance.getEntriesByType('resource').map(item=>item.name)};
const output=document.createElement('pre');output.id='power-tree-probe-result';output.textContent=JSON.stringify(result);document.body.append(output);
} catch(error) {const output=document.createElement('pre');output.id='power-tree-probe-result';output.textContent=JSON.stringify({error:String(error)});document.body.append(output);}</script>"""

    def inspect_width(width: int) -> dict[str, object]:
        path = tmp_path / f"power-tree-{width}.html"
        path.write_text(page.replace("</html>", probe + "</html>"), encoding="utf-8")
        completed = subprocess.run(
            (
                str(browser),
                "--headless=new",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--disable-extensions",
                f"--window-size={width},900",
                f"--user-data-dir={tmp_path / f'browser-profile-{width}'}",
                "--dump-dom",
                path.as_uri(),
            ),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr[-1200:]
        match = re.search(r'<pre id="power-tree-probe-result">(.*?)</pre>', completed.stdout)
        assert match is not None, completed.stdout[-1200:]
        result = cast(dict[str, object], json.loads(html.unescape(match.group(1))))
        assert "error" not in result
        return result

    desktop = inspect_width(1280)
    mobile = inspect_width(400)
    assert desktop["columns"] == 3
    assert mobile["columns"] == 1
    assert desktop["overflow"] is False
    assert mobile["overflow"] is False
    assert desktop["copperTableScrolls"] is True
    assert mobile["copperTableScrolls"] is True
    assert desktop["resources"] == mobile["resources"] == []


def test_open_and_stale_board_copper_groups_remain_distinct(repository: Path) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    attach_power_tree_board_snapshot(repository, receipt, connected=False)

    open_view = build_power_tree_view(repository, receipt, "supply")
    assert open_view.pcb_native_status == "CURRENT"
    assert len(open_view.pcb_copper_components) == 2
    source_groups = {
        item.copper_component for item in open_view.pcb_endpoints if item.role == "SOURCE_GROUP"
    }
    load_groups = {item.copper_component for item in open_view.pcb_endpoints if item.role == "LOAD"}
    assert len(source_groups | load_groups) == 2
    assert source_groups.isdisjoint(load_groups)
    assert "copper-group-2" in (Path(open_view.output_directory) / "index.html").read_text()

    board = repository / ISLAND / "kicad/controller.kicad_pcb"
    board.write_bytes(board.read_bytes() + b"\n")
    stale_view = build_power_tree_view(repository, receipt, "supply")
    assert stale_view.pcb_native_status == "STALE"
    assert len(stale_view.pcb_copper_components) == 2
    stale_html = (Path(stale_view.output_directory) / "index.html").read_text()
    assert "Native evidence: <strong>STALE</strong>" in stale_html


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        ("missing", "MISSING"),
        ("wrong-net", "DIFFERENT_NET"),
        ("dnp", "DNP"),
        ("wrong-footprint", "DIFFERENT_FOOTPRINT"),
    ],
)
def test_native_board_pad_mismatches_remain_visible(
    repository: Path,
    fault: Literal["missing", "wrong-net", "dnp", "wrong-footprint"],
    expected: str,
) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    attach_power_tree_board_snapshot(repository, receipt, fault=fault)

    view = build_power_tree_view(repository, receipt, "supply")
    source_pad = next(item for item in view.pcb_endpoints if item.pin == "J40.1")

    assert source_pad.status == expected
    assert view.pcb_native_status == "CURRENT"


def test_pin_reference_case_matches_canonical_power_check() -> None:
    observed = power_connectivity_netlist()
    observed = observed.model_copy(
        update={"nets": {**observed.nets, "VIN_IN": (*observed.nets["VIN_IN"], "X1.1", "x1.1")}}
    )
    rows = net_pin_membership("VIN_IN", ("j40.1",), observed)
    assert rows[0].status == "MATCH"
    assert all(item.pin.casefold() != "j40.1" for item in rows[1:])
    assert sum(item.pin.casefold() == "x1.1" for item in rows if item.status == "UNDECLARED") == 1


def test_faults_keep_wrong_ambiguous_unconnected_and_extra_pins(repository: Path) -> None:
    contract = authored_contract(repository, budget_failure=True)
    observed = power_connectivity_netlist(fault="source-wrong-net")
    nets = dict(observed.nets)
    nets["VIN_IN"] = (*nets["VIN_IN"], "X1.1")
    nets["VIN_IN_EXTRA"] = ("J41.1",)
    nets["VIN_IN"] = tuple(pin for pin in nets["VIN_IN"] if pin != "U41.1")
    observed = observed.model_copy(update={"nets": nets, "unconnected_nets": {"NC": ("U41.1",)}})
    receipt = saved_electrical_view(repository, contract, observed)
    view = build_power_tree_view(repository, receipt, "supply")
    sources = view.source_groups[0]
    assert sources.check_status == "FAIL"
    assert [(endpoint.reference, endpoint.pins[0].status) for endpoint in sources.endpoints] == [
        ("J40", "DIFFERENT"),
        ("J41", "AMBIGUOUS"),
    ]
    assert view.loads[0].check_status == "FAIL"
    assert view.loads[0].endpoints[1].pins[0].status == "UNCONNECTED"
    assert [(pin.pin, pin.status) for pin in view.undeclared_pins] == [("X1.1", "UNDECLARED")]
    assert view.budget is not None
    assert (
        view.budget.steady_status,
        view.budget.startup_status,
        view.budget.duration_status,
    ) == ("FAIL", "FAIL", "FAIL")
    (receipt.parent / "netlist.xml").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="changed or is missing"):
        build_power_tree_view(repository, receipt, "supply")


def test_alternative_source_can_pass_with_unmatched_option(repository: Path) -> None:
    contract = authored_contract(repository, source_selection="any")
    observed = power_connectivity_netlist(fault="source-wrong-net")
    receipt = saved_electrical_view(repository, contract, observed)
    view = build_power_tree_view(repository, receipt, "supply")
    assert view.source_groups[0].check_status == "PASS"
    assert [item.pins[0].status for item in view.source_groups[0].endpoints] == [
        "DIFFERENT",
        "MATCH",
    ]


def test_alternative_source_keeps_dnp_identity_visible(repository: Path) -> None:
    contract = authored_contract(repository, source_selection="any")
    receipt = saved_electrical_view(
        repository, contract, power_connectivity_netlist(fault="source-dnp")
    )
    view = build_power_tree_view(repository, receipt, "supply")
    assert view.source_groups[0].check_status == "PASS"
    assert [item.observed_dnp for item in view.source_groups[0].endpoints] == [True, False]
    assert all(item.observed_component == "RETAINED" for item in view.source_groups[0].endpoints)


def test_saved_native_observation_does_not_claim_changed_source(repository: Path) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    pcb = repository / ISLAND / "kicad/controller.kicad_pcb"
    pcb.write_bytes(pcb.read_bytes() + b"\n")
    view = build_power_tree_view(repository, receipt, "supply")
    assert view.source_status == "STALE"
    assert view.observation_status == "RETAINED"
    assert "STALE" in (Path(view.output_directory) / "index.html").read_text(encoding="utf-8")


def test_changed_source_during_view_creation_is_rejected(repository: Path) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())
    selected = load_electrical_view_evidence(repository, receipt)
    assert selected.source_status == "CURRENT"
    pcb = repository / ISLAND / "kicad/controller.kicad_pcb"
    pcb.write_bytes(pcb.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source changed during view creation"):
        selected.verify()


def test_missing_authored_map_is_rejected(repository: Path) -> None:
    contract = install_fixture(repository)
    receipt = saved_electrical_view(repository, contract, None)
    with pytest.raises(ValueError, match="authored power-connectivity"):
        build_power_tree_view(repository, receipt, "supply")


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="The power-connectivity map still needs review."),
        AnalysisNotApplicable(mode="not_applicable", reason="The project has no power rails."),
    ),
)
def test_pending_or_not_applicable_power_map_is_not_rendered(
    repository: Path, state: AnalysisPending | AnalysisNotApplicable
) -> None:
    contract = install_fixture(repository).model_copy(update={"power_connectivity": state})
    receipt = saved_electrical_view(repository, contract, None)

    with pytest.raises(ValueError, match="authored power-connectivity"):
        build_power_tree_view(repository, receipt, "supply")


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="The current budget needs review."),
        AnalysisNotApplicable(mode="not_applicable", reason="No current budget is required."),
    ),
)
def test_power_tree_keeps_required_connectivity_when_budget_is_unresolved(
    repository: Path, state: AnalysisPending | AnalysisNotApplicable
) -> None:
    contract = authored_contract(repository).model_copy(update={"power": state})
    receipt = saved_electrical_view(repository, contract, power_connectivity_netlist())

    view = build_power_tree_view(repository, receipt, "supply")

    assert view.source_status == "CURRENT"
    assert view.observation_status == "RETAINED"
    assert view.budget is None


def test_unreviewed_observation_and_exact_rail_selection(repository: Path) -> None:
    contract = authored_contract(repository)
    receipt = saved_electrical_view(repository, contract, None)
    view = build_power_tree_view(repository, receipt, "supply")
    assert view.observation_status == "UNREVIEWED"
    assert all(item.check_status == "UNREVIEWED" for item in (*view.source_groups, *view.loads))
    assert all(
        pin.status == "UNREVIEWED"
        for item in (*view.source_groups, *view.loads)
        for endpoint in item.endpoints
        for pin in endpoint.pins
    )
    assert all(
        endpoint.observed_component == "UNREVIEWED"
        for item in (*view.source_groups, *view.loads)
        for endpoint in item.endpoints
    )
    with pytest.raises(ValueError, match="exact authored power rail"):
        build_power_tree_view(repository, receipt, "SUPPLY")


class _PowerTreeParity(McpParityHarness):
    async def _case_test_cli_mcp_power_tree_view_parity(self) -> None:
        contract = authored_contract(self.root)
        receipt = saved_electrical_view(self.root, contract, power_connectivity_netlist())
        attach_power_tree_board_snapshot(self.root, receipt)
        cli = await self.cli(
            "kicad_tooling.power_tree_view",
            PowerTreeViewReport,
            "--receipt",
            str(receipt),
            "--rail",
            "supply",
            "--output",
            "build/power-tree-view/cli",
        )
        args = {
            "receipt": receipt.relative_to(self.root).as_posix(),
            "rail": "supply",
            "view_id": "mcp",
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue((await client.call_tool("export_power_tree_view", args)).is_error)
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(client, "export_power_tree_view", PowerTreeViewReport, args)
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )
        self.assertEqual(cli.pcb_native_status, mcp.pcb_native_status)
        self.assertEqual(cli.pcb_snapshot_sha256, mcp.pcb_snapshot_sha256)


@pytest.mark.parity_lint
@pytest.mark.slow
def test_cli_mcp_power_tree_view_parity() -> None:
    run_mcp_parity(_PowerTreeParity, "_case_test_cli_mcp_power_tree_view_parity")
