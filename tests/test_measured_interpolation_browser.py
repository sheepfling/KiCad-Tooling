"""Opt-in browser checks for the measured difference explorer."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.measured_comparison import compare_measured_series
from tests.mcp_parity_support import parity_workspace
from tests.measured_comparison_support import import_measured_pair

pytestmark = [pytest.mark.slow, pytest.mark.template_checkout]


def test_difference_chart_has_pointer_cursor_and_keyboard_inspection(tmp_path: Path) -> None:
    browser_name = os.environ.get("KICAD_VIEWER_BROWSER")
    if not browser_name:
        pytest.skip("Set KICAD_VIEWER_BROWSER to a Chrome-family browser executable")
    browser = Path(browser_name)
    assert browser.is_file()

    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(
        root,
        island,
        baseline_csv="t,v\n0,0\n1,10\n2,20\n",
        candidate_csv="t,v\n0,0\n0.5,10\n2,40\n",
    )
    report = compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "elapsed",
        interpolation="linear",
        max_gap_s=Decimal(2),
    )
    page = Path(report.output_directory) / "index.html"
    probe = """<script>try {
const chart=document.getElementById('difference-chart');
const readout=document.getElementById('difference-hover');
const box=chart.getBoundingClientRect();
chart.dispatchEvent(new PointerEvent('pointermove',{clientX:box.left+box.width*.526,
clientY:box.top+box.height*.4,bubbles:true}));
const pointer=readout.textContent;
const pointerMarker=document.getElementById('difference-marker').getAttribute('visibility');
chart.dispatchEvent(new KeyboardEvent('keydown',{key:'Home',bubbles:true}));
const keyboardHome=readout.textContent;
chart.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
const keyboardNext=readout.textContent;
chart.dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
const keyboardEnd=readout.textContent;
chart.dispatchEvent(new PointerEvent('pointerleave',{bubbles:true}));
const reset=readout.textContent;
const markerAfterLeave=document.getElementById('difference-marker').getAttribute('visibility');
const result={pointer,pointerMarker,keyboardHome,keyboardNext,keyboardEnd,reset,markerAfterLeave,
resources:performance.getEntriesByType('resource').map(item=>item.name)};
const output=document.createElement('pre');output.id='difference-probe-result';
output.textContent=JSON.stringify(result);document.body.append(output);
} catch(error) {const output=document.createElement('pre');output.id='difference-probe-result';
output.textContent=JSON.stringify({error:String(error)});document.body.append(output);}
</script>"""
    probe_page = tmp_path / "difference-probe.html"
    probe_page.write_text(
        page.read_text(encoding="utf-8").replace("</main>", f"{probe}</main>"),
        encoding="utf-8",
    )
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
            probe_page.as_uri(),
        ),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr[-1200:]
    match = re.search(r'<pre id="difference-probe-result">(.*?)</pre>', completed.stdout, re.DOTALL)
    assert match is not None, completed.stdout[-1200:]
    result = json.loads(html.unescape(match.group(1)))
    assert "candidate minus baseline: 10 V at 1 s" in result["pointer"]
    assert result["pointerMarker"] == "visible"
    assert "candidate minus baseline: 0 V at 0 s" in result["keyboardHome"]
    assert "candidate minus baseline: 5 V at 0.5 s" in result["keyboardNext"]
    assert "candidate minus baseline: 20 V at 2 s" in result["keyboardEnd"]
    assert "Use the left and right arrow keys" in result["reset"]
    assert result["markerAfterLeave"] == "hidden"
    assert not result["resources"]
