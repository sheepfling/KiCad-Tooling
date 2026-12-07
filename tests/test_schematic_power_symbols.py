"""Global power-symbol names extracted from hash-verified schematic sources."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.schematic_geometry_models import (
    SchematicSourceFile,
    VerifiedSchematicSourceTree,
)
from kicad_tooling.hwrepo.schematic_power_symbols import schematic_power_symbol_names

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def _source_tree(
    *, placed_power: bool, power_scope: str = "global", placed_value: str = "COM"
) -> VerifiedSchematicSourceTree:
    placed = (
        f'(symbol (lib_id "SyntheticPower:COM") (property "Value" "{placed_value}"))'
        if placed_power
        else ""
    )
    source = (
        '(kicad_sch (version 20231120) (generator "eeschema") '
        '(uuid "a1000000-0000-4000-8000-000000000001") '
        '(lib_symbols (symbol "SyntheticPower:COM" '
        f'(power {power_scope}) (property "Value" "COM"))) {placed})'
    ).encode()
    path = "projects/synthetic/controller.kicad_sch"
    source_sha256 = hashlib.sha256(source).hexdigest()
    return VerifiedSchematicSourceTree(
        root_path=path,
        project_directory="projects/synthetic",
        source_files=(
            SchematicSourceFile(
                source_path=path,
                source_sha256=source_sha256,
                contents=source,
            ),
        ),
    )


def test_only_placed_global_power_symbol_values_are_retained() -> None:
    context = schematic_power_symbol_names(
        _source_tree(placed_power=True),
        netlist_sha256="a" * 64,
    )

    assert context.names == ("COM",)
    assert context.netlist_sha256 == "a" * 64
    assert context.source_hashes["projects/synthetic/controller.kicad_sch"]


@pytest.mark.parametrize(
    ("placed_power", "power_scope"),
    ((False, "global"), (True, "local")),
)
def test_unplaced_or_local_power_symbol_does_not_create_global_context(
    placed_power: bool,
    power_scope: str,
) -> None:
    context = schematic_power_symbol_names(
        _source_tree(placed_power=placed_power, power_scope=power_scope),
        netlist_sha256="b" * 64,
    )

    assert context.names == ()


def test_power_symbol_value_match_is_exact_including_whitespace() -> None:
    context = schematic_power_symbol_names(
        _source_tree(placed_power=True, placed_value=" COM "),
        netlist_sha256="c" * 64,
    )

    assert context.names == (" COM ",)
    assert not context.contains("COM")


def test_context_rejects_source_tree_digest_mismatch() -> None:
    from kicad_tooling.hwrepo.schematic_power_symbol_models import SchematicPowerSymbolNames

    tree = _source_tree(placed_power=True)
    source_hashes = {item.source_path: item.source_sha256 for item in tree.source_files}

    with pytest.raises(ValueError, match="source tree"):
        SchematicPowerSymbolNames(
            source_tree_sha256="c" * 64,
            source_hashes=source_hashes,
            netlist_sha256="d" * 64,
            names=("COM",),
        )
