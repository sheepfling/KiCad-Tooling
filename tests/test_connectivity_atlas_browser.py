"""Opt-in browser check for atlas search and status filters."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connectivity_atlas import build_connectivity_atlas
from tests.connectivity_atlas_support import add_native_atlas_summary
from tests.support import reference_root

pytestmark = [pytest.mark.slow, pytest.mark.template_checkout]


def test_offline_search_filters_connected_unconnected_and_dnp_pins(tmp_path: Path) -> None:
    browser_name = os.environ.get("KICAD_VIEWER_BROWSER")
    if not browser_name:
        pytest.skip("Set KICAD_VIEWER_BROWSER to a Chrome-family browser executable")
    browser = Path(browser_name)
    assert browser.is_file()
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git", "build"))
    native = add_native_atlas_summary(root, root / "examples/projects/controller")
    report = build_connectivity_atlas(root, "controller", native)
    page = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    probe = """<script>try {
const query=document.getElementById('query'),state=document.getElementById('state'),dnp=document.getElementById('dnp');
const rows=()=>Array.from(document.querySelectorAll('tbody tr[data-state]'));
const visible=()=>rows().filter(row=>!row.hidden);
const initial=document.getElementById('count').textContent;
query.value='SIGNAL';query.dispatchEvent(new Event('input'));
const searchRows=visible().length;
state.value='UNCONNECTED';state.dispatchEvent(new Event('input'));
const incompatibleRows=visible().length;
query.value='';query.dispatchEvent(new Event('input'));
const unconnectedRows=visible().length;
dnp.checked=true;dnp.dispatchEvent(new Event('input'));
const dnpPins=visible().map(row=>row.querySelector('td:nth-child(2)').textContent.trim());
const result={initial,searchRows,incompatibleRows,unconnectedRows,dnpPins,
resources:performance.getEntriesByType('resource').map(item=>item.name)};
const output=document.createElement('pre');output.id='atlas-probe-result';output.textContent=JSON.stringify(result);document.body.append(output);
} catch(error) {const output=document.createElement('pre');output.id='atlas-probe-result';output.textContent=JSON.stringify({error:String(error)});document.body.append(output);}</script>"""
    path = tmp_path / "atlas-probe.html"
    path.write_text(page.replace("</html>", probe + "</html>"), encoding="utf-8")
    completed = subprocess.run(
        (
            str(browser),
            "--headless=new",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-extensions",
            f"--user-data-dir={tmp_path / 'browser-profile'}",
            "--dump-dom",
            path.as_uri(),
        ),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr[-1200:]
    match = re.search(r'<pre id="atlas-probe-result">(.*?)</pre>', completed.stdout)
    assert match is not None, completed.stdout[-1200:]
    result = json.loads(html.unescape(match.group(1)))
    assert result["initial"] == "4 of 4 pins shown"
    assert result["searchRows"] == 2
    assert result["incompatibleRows"] == 0
    assert result["unconnectedRows"] == 2
    assert result["dnpPins"] == ["C1.1"]
    assert not result["resources"]
