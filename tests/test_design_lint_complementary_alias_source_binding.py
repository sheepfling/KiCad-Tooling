"""Source identity and immutability for authored complementary-pair aliases."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import replace
from operator import setitem
from typing import cast

import pytest

from kicad_tooling.hwrepo.bus_signal_pairs import (
    resolve_complementary_pin_function_aliases,
)
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.signal_pair_models import (
    ComplementaryPinFunctionAlias,
    ComplementaryPinFunctionAliasMap,
    complementary_pin_function_alias_map_sha256,
)
from tests.design_lint_candidate_inputs_support import candidate_inputs
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

_SOURCE_DIGEST = "a" * 64


def _observed() -> NetlistContract:
    return NetlistContract(
        components={},
        nets={"OUT_P": ("U1.1",)},
        component_symbols={"U1": "Vendor:DualOutput"},
        pin_functions={"U1.1": "OUTP", "U1.2": "OUTN"},
    )


def _alias_map(basis: str = "Reviewed synthetic pin functions") -> ComplementaryPinFunctionAliasMap:
    return ComplementaryPinFunctionAliasMap(
        entries=(
            ComplementaryPinFunctionAlias(
                symbol="Vendor:DualOutput",
                family="channel 0",
                positive_functions=("OUTP",),
                negative_functions=("OUTN",),
                basis=basis,
            ),
        )
    )


def _attempt_mapping_write(mapping: object) -> None:
    setitem(
        cast(MutableMapping[str, tuple[ComplementaryPinFunctionAlias, ...]], mapping),
        "Vendor:Other",
        (),
    )


def test_alias_resolution_freezes_index_and_retains_map_and_netlist_identity() -> None:
    observed = _observed()
    aliases = _alias_map()
    resolution = resolve_complementary_pin_function_aliases(
        observed,
        aliases,
        netlist_sha256=_SOURCE_DIGEST,
    )

    assert resolution.observed is observed
    assert resolution.netlist_sha256 == _SOURCE_DIGEST
    assert resolution.authored_map_sha256 == complementary_pin_function_alias_map_sha256(aliases)
    assert resolution.by_symbol["Vendor:DualOutput"] == aliases.entries
    with pytest.raises(TypeError):
        _attempt_mapping_write(resolution.by_symbol)


def test_alias_resolution_rejects_changed_policy_and_native_source() -> None:
    observed = _observed()
    aliases = _alias_map()
    resolution = resolve_complementary_pin_function_aliases(
        observed,
        aliases,
        netlist_sha256=_SOURCE_DIGEST,
    )

    with pytest.raises(ValueError, match="current authored alias map"):
        resolution.require_current_map(_alias_map("Changed authored basis"))
    with pytest.raises(ValueError, match="candidate netlist source"):
        resolution.require_source(observed, "b" * 64)
    with pytest.raises(ValueError, match="observed netlist"):
        resolution.require_source(_observed().model_copy(update={"nets": {}}), None)


def test_bus_candidate_inputs_reject_alias_resolution_from_another_netlist_digest() -> None:
    observed = _observed()
    resolution = resolve_complementary_pin_function_aliases(
        observed,
        _alias_map(),
        netlist_sha256=_SOURCE_DIGEST,
    )
    current = candidate_inputs(observed, netlist_sha256="b" * 64)

    with pytest.raises(ValueError, match="candidate netlist source"):
        replace(current.bus, complementary_alias_resolution=resolution)


def test_prepared_evaluation_revalidates_alias_resolution_against_active_policy() -> None:
    observed = _observed()
    policy = DesignLintPolicy(complementary_pin_function_alias_map=_alias_map())
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id="synthetic-ports",
            coach=coach(observed, _SOURCE_DIGEST, project_id="synthetic-ports"),
            policy=policy,
            component_map_coverage=ComponentMapCoverageInputs(),
        )
    )

    assert result.prepared is not None
    prepared = result.prepared
    resolution = prepared.complementary_alias_resolution
    assert prepared.candidate_inputs.bus.complementary_alias_resolution == resolution
    assert resolution.authored_map_sha256 == complementary_pin_function_alias_map_sha256(
        policy.complementary_pin_function_alias_map
    )
    stale = replace(resolution, authored_map_sha256="c" * 64)
    with pytest.raises(ValueError, match="current authored alias map"):
        replace(prepared, complementary_alias_resolution=stale)
