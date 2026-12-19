"""Reachability inputs for source-bound duplicate schematic properties."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.design_lint_schematic_property_candidates import (
    schematic_property_integrity_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

_PROPERTY_FIXTURE_DIRECTORIES = (
    (Path("tests/fixtures/design_lint/duplicate-value-property"), "fault"),
    (Path("tests/fixtures/design_lint/duplicate-footprint-property"), "footprint-fault"),
    (Path("tests/fixtures/design_lint/duplicate-metadata-property"), "fault"),
)
_NETLIST_SHA256 = "b" * 64


def schematic_property_rule_ids() -> set[str]:
    """Reach duplicate Value and Footprint rules with synthetic mismatches."""
    root = Path(__file__).resolve().parents[2]
    from tempfile import TemporaryDirectory

    from kicad_tooling.hwrepo.schematic_duplicate_no_connects import duplicate_no_connects
    from kicad_tooling.hwrepo.schematic_object_identity import schematic_identity_collisions
    from kicad_tooling.hwrepo.schematic_orphan_junctions import orphan_junctions
    from kicad_tooling.hwrepo.schematic_source_tree import verified_schematic_sources
    from tests.test_schematic_duplicate_no_connects import duplicate_no_connect_fixture
    from tests.test_schematic_object_identity import identity_fixture
    from tests.test_schematic_orphan_junctions import junction_fixture

    reached: set[str] = set()
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        hashes = identity_fixture(directory)
        tree = verified_schematic_sources(directory, "root.kicad_sch", ".", hashes)
        if schematic_identity_collisions(tree):
            reached.add("schematic.object_uuid_collision")
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        hashes = duplicate_no_connect_fixture(directory)
        tree = verified_schematic_sources(directory, "root.kicad_sch", ".", hashes)
        if duplicate_no_connects(tree):
            reached.add("schematic.duplicate_no_connect")
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        hashes = junction_fixture(directory)
        tree = verified_schematic_sources(directory, "root.kicad_sch", ".", hashes)
        if orphan_junctions(tree):
            reached.add("schematic.orphan_junction")
    for fixture_directory, project_name in _PROPERTY_FIXTURE_DIRECTORIES:
        source_path = (fixture_directory / "fault.kicad_sch").as_posix()
        source_hash = hashlib.sha256((root / source_path).read_bytes()).hexdigest()
        observed = NetlistContract(
            components={
                "U1": ComponentContract(
                    value=(
                        "Conflicting alternate value"
                        if fixture_directory.name == "duplicate-value-property"
                        else "Synthetic identity probe"
                    ),
                    footprint=(
                        "Synthetic:Alternate_Module"
                        if fixture_directory.name == "duplicate-footprint-property"
                        else "Synthetic:Probe_Module"
                    ),
                )
            },
            nets={},
        )
        candidates = schematic_property_integrity_candidates(
            root,
            source_path,
            fixture_directory.as_posix(),
            project_name,
            {source_path: source_hash},
            _NETLIST_SHA256,
            "10.0.5",
            (),
            observed,
        )
        reached.update(candidate.rule_id for candidate in candidates)
    from kicad_tooling.hwrepo.schematic_mixed_label_scope import mixed_label_scope_evidence

    source = (
        root / "tests/fixtures/design_lint/schematic-global-local-name/fault.kicad_sch"
    ).read_bytes()
    from hashlib import sha256

    for evidence in mixed_label_scope_evidence(
        source,
        schematic="synthetic",
        schematic_sha256=sha256(source).hexdigest(),
        tree_sha256="a" * 64,
        sheet_instance_path="/",
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
    ):
        reached.add("schematic.mixed_label_scope")
    from tempfile import TemporaryDirectory

    from kicad_tooling.hwrepo.schematic_hierarchical_labels import hierarchical_label_mismatches
    from tests.test_schematic_hierarchical_labels import _sources

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = _sources(temporary, fault=True)
        if hierarchical_label_mismatches(temporary, "root.kicad_sch", ".", hashes):
            reached.add("schematic.hierarchical_label_mismatch")
    from kicad_tooling.hwrepo.schematic_hierarchical_labels import hierarchical_shape_mismatches

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = _sources(temporary, fault=False)
        child = temporary / "channel.kicad_sch"
        source = child.read_bytes().replace(b"(shape input)", b"(shape output)")
        child.write_bytes(source)
        hashes["channel.kicad_sch"] = sha256(source).hexdigest()
        if hierarchical_shape_mismatches(temporary, "root.kicad_sch", ".", hashes):
            reached.add("schematic.hierarchical_label_shape_mismatch")
    from kicad_tooling.hwrepo.schematic_hierarchical_labels import (
        duplicate_sheet_pin_names,
        hierarchical_boundaries,
    )
    from tests.test_schematic_duplicate_sheet_pins import _duplicate

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = _duplicate(temporary)
        if duplicate_sheet_pin_names(
            hierarchical_boundaries(temporary, "root.kicad_sch", ".", hashes)
        ):
            reached.add("schematic.duplicate_sheet_pin_name")
    from kicad_tooling.hwrepo.schematic_hierarchical_labels import hierarchical_boundaries
    from kicad_tooling.hwrepo.schematic_sheet_pin_geometry import sheet_pin_wire_near_misses
    from tests.test_schematic_sheet_pin_geometry import _wire

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = _wire(temporary, "49.5")
        boundaries = hierarchical_boundaries(temporary, "root.kicad_sch", ".", hashes)
        if sheet_pin_wire_near_misses(temporary, "root.kicad_sch", ".", hashes, boundaries):
            reached.add("schematic.sheet_pin_near_wire_endpoint")
    from kicad_tooling.hwrepo.schematic_hierarchical_labels import conflicting_hierarchical_labels
    from tests.test_schematic_hierarchical_conflicts import _conflict

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = _conflict(temporary)
        boundaries = hierarchical_boundaries(temporary, "root.kicad_sch", ".", hashes)
        if conflicting_hierarchical_labels(boundaries):
            reached.add("schematic.conflicting_hierarchical_label_shapes")
    from kicad_tooling.hwrepo.schematic_sheet_pin_interior import sheet_pin_wire_interiors
    from kicad_tooling.hwrepo.schematic_source_tree import verified_schematic_sources
    from tests.test_schematic_sheet_pin_interior import sheet_pin_interior_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = sheet_pin_interior_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        from kicad_tooling.hwrepo.schematic_hierarchical_labels import (
            hierarchical_boundaries_from_tree,
        )

        if sheet_pin_wire_interiors(tree, hierarchical_boundaries_from_tree(tree)):
            reached.add("schematic.sheet_pin_on_wire_interior")
    from kicad_tooling.hwrepo.schematic_label_interior import label_wire_interiors
    from tests.test_schematic_label_interior import label_interior_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = label_interior_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if label_wire_interiors(tree):
            reached.add("schematic.label_on_wire_interior")
    from kicad_tooling.hwrepo.schematic_wire_overlaps import wire_overlap_findings
    from tests.test_schematic_wire_overlaps import wire_overlap_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = wire_overlap_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if wire_overlap_findings(tree):
            reached.add("schematic.collinear_wire_overlap")
    from kicad_tooling.hwrepo.schematic_bus_entry_geometry import unattached_bus_entries
    from tests.test_schematic_bus_entry_attachment import bus_entry_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = bus_entry_fixture(temporary, missing="wire")
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if unattached_bus_entries(tree):
            reached.add("schematic.bus_entry_attachment_missing")
    from kicad_tooling.hwrepo.schematic_no_connect_wire import no_connect_wire_contacts
    from tests.test_schematic_no_connect_wire import no_connect_wire_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = no_connect_wire_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if no_connect_wire_contacts(tree):
            reached.add("schematic.no_connect_on_wire")
    from kicad_tooling.hwrepo.schematic_no_connect_label import no_connect_label_contacts
    from tests.test_schematic_no_connect_label import no_connect_label_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = no_connect_label_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if no_connect_label_contacts(tree):
            reached.add("schematic.no_connect_on_label")
    from kicad_tooling.hwrepo.schematic_label_anchor_collisions import label_anchor_collisions
    from tests.test_schematic_label_anchor_collisions import label_collision_fixture

    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        hashes = label_collision_fixture(temporary)
        tree = verified_schematic_sources(temporary, "root.kicad_sch", ".", hashes)
        if label_anchor_collisions(tree):
            reached.add("schematic.label_anchor_name_collision")
    return reached


def schematic_name_collision_rule_ids() -> set[str]:
    """Reach the schematic name collision rule using a synthetic netlist."""
    from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

    source = NetlistContract(components={}, nets={"RETURN": ("U1.1",), "return": ("U2.1",)})
    typo_source = source.model_copy(
        update={"nets": {"DATA_READY": ("U1.1",), "DATA_REDAY": ("U2.1",)}}
    )
    return (
        {item.rule_id for item in candidates(source)}
        | schematic_named_single_pin_rule_ids()
        | {item.rule_id for item in candidates(typo_source)}
    )


def schematic_named_single_pin_rule_ids() -> set[str]:
    """Reach named singleton review using a synthetic native netlist."""
    from kicad_tooling.hwrepo.schematic_named_single_pin_nets import (
        schematic_named_single_pin_net_candidates,
    )

    source = NetlistContract(
        components={"U1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"U1": "Synthetic:Part"},
        component_pin_numbers={"U1": ("1",)},
        nets={"DATA": ("U1.1",)},
    )
    return {item.rule_id for item in schematic_named_single_pin_net_candidates(source)}
