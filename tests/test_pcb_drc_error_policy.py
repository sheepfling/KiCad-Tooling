"""Explicit error-level policy for mapped native DRC rules."""

import hashlib
import re

import pytest

from kicad_tooling.hwrepo.pcb_drc_map_identity import drc_map_sha256
from kicad_tooling.hwrepo.pcb_drc_rule_coverage import (
    compare_native_rules,
    compare_native_signal_path_rules,
)
from tests.design_lint_fixtures.pcb_signal_path import (
    native_rules,
    path_map,
    pcb_snapshot,
    source_netlist,
)
from tests.test_pcb_drc_coverage import pair_map, rules_text

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("severity", (None, "error", "warning", "exclusion", "ignore"))
def test_pair_explicit_error_policy(severity: str | None) -> None:
    source = rules_text()
    if severity is not None:
        source = source.replace(
            '(rule "synthetic-dp-width"', f'(rule "synthetic-dp-width" (severity {severity})', 1
        )
    spec = pair_map().model_copy(update={"require_explicit_error": True})
    (entry,) = compare_native_rules(spec, source, frozenset())
    width = next(item for item in entry.constraints if item.constraint == "track_width")
    assert (width.status == "COVERED") is (severity == "error")
    assert width.observed_severity == severity


def test_path_and_bundle_apply_explicit_error_policy() -> None:
    spec = path_map().model_copy(update={"require_explicit_error": True})
    entries = compare_native_signal_path_rules(
        spec, native_rules(), frozenset(), source_netlist(), pcb_snapshot()
    )
    assert entries
    assert all(entry.status == "INCOMPLETE" for entry in entries)
    assert all(item.status != "COVERED" for entry in entries for item in entry.constraints)
    source = re.sub(r'(\(rule "[^"]+")', r"\1 (severity error)", native_rules())
    chunks = source.strip().split("\n(rule ")
    clock = next(item for item in chunks[1:] if item.startswith('"synthetic-clock-length"'))
    source = (
        chunks[0]
        + "\n(rule "
        + "\n(rule ".join([item for item in chunks[1:] if item != clock] + [clock])
    )
    controls = compare_native_signal_path_rules(
        spec, source, frozenset(), source_netlist(), pcb_snapshot()
    )
    assert next(entry for entry in controls if entry.id == "clock").status == "COMPLETE"
    assert next(entry for entry in controls if entry.id == "serial-bundle").status == "COMPLETE"
    assert all(
        item.observed_severity == "error" for entry in controls for item in entry.constraints
    )


def test_default_policy_preserves_existing_map_fingerprints() -> None:
    for spec in (pair_map(), path_map()):
        old = spec.model_dump_json(exclude={"require_explicit_error"})
        assert drc_map_sha256(spec) == hashlib.sha256(old.encode()).hexdigest()
        strict = spec.model_copy(update={"require_explicit_error": True})
        assert drc_map_sha256(strict) != drc_map_sha256(spec)
