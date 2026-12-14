"""Hash-seed reports for exact project-mapped transformer pin groups."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.hashseed_probe_cases.components import source_bound_component_report
from tests.json_types import JsonObject
from tests.transformer_winding_map_support import (
    custom_transformer_netlist,
    transformer_winding_map,
)


def _report(*, shared_net: bool, stale_part_id: bool = False) -> JsonObject:
    observed = custom_transformer_netlist(shared_net=shared_net)
    if stale_part_id:
        components = dict(observed.components)
        components["T1"] = components["T1"].model_copy(update={"part_id": "SYNTH-TX-OTHER"})
        observed = observed.model_copy(update={"components": components})
    policy = DesignLintPolicy(transformer_winding_map=transformer_winding_map())
    project_id = (
        "synthetic-mapped-transformer-stale"
        if stale_part_id
        else "synthetic-mapped-transformer-fault"
        if shared_net
        else "synthetic-mapped-transformer-control"
    )
    return source_bound_component_report(project_id, observed, policy)


def report_cases() -> JsonObject:
    """Return mapped fault, valid control, and stale-map source reports."""
    return {
        "mapped_transformer_winding_fault": _report(shared_net=True),
        "mapped_transformer_winding_control": _report(shared_net=False),
        "mapped_transformer_winding_stale_map": _report(
            shared_net=True,
            stale_part_id=True,
        ),
    }
