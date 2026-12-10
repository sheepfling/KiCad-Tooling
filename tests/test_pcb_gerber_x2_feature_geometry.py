"""Synthetic fault/control tests for source-attributed X2 geometry parsing."""

from __future__ import annotations

import math
from dataclasses import replace
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import box
from shapely.ops import unary_union

from kicad_tooling.hwrepo import pcb_gerber_x2_feature_geometry as x2_geometry
from kicad_tooling.hwrepo import pcb_gerber_x2_runtime as x2_runtime
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import (
    GerberX2CopperFeature,
    GerberX2CopperLayer,
    IncompleteGerberEvidence,
    cross_net_feature_intersections,
    read_x2_copper_layer,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-export-connectivity"
F_CU_FUNCTION = ("Copper", "L1", "Top")
TIE_PAD_PAIR = ("NT1.1", "NT1.2")
CLEAR_COMPOSITION_FIXTURE = FIXTURE_ROOT / "ordered-clear-composition-x2.gtl"


def _authorization() -> PcbGerberX2NetTieAuthorization:
    return PcbGerberX2NetTieAuthorization(
        project_id="synthetic",
        toolchain_id="kicad-10",
        source_commit="a" * 40,
        project_configuration_identity=ProjectConfigurationIdentity(
            project_id="synthetic",
            toolchain_id="kicad-10",
            project_manifest=ProjectConfigurationFileIdentity(
                path="projects/synthetic/project.json", sha256="1" * 64
            ),
            checks_contract=ProjectConfigurationFileIdentity(
                path="projects/synthetic/tests/contract.json", sha256="2" * 64
            ),
            toolchains_catalog=ProjectConfigurationFileIdentity(
                path="config/toolchains.json", sha256="3" * 64
            ),
        ),
        requirements_sha256="d" * 64,
        board_sha256="c" * 64,
        native_snapshot_sha256="e" * 64,
        native_command_sha256="f" * 64,
        probe_sha256="b" * 64,
        kicad_version="10.0.5",
        image="registry.example/ki:10.0.5@sha256:" + "a" * 64,
        copper_layers=("F.Cu", "B.Cu"),
        authorized_pad_pairs=(TIE_PAD_PAIR,),
        authorized_pad_nets=(
            ("NT1.1", "RETURN_A"),
            ("NT1.2", "RETURN_B"),
        ),
    )


def _layer(name: str):
    return read_x2_copper_layer(FIXTURE_ROOT / name, F_CU_FUNCTION)


def test_baseline_x2_attributes_preserve_the_exact_net_tie_pad_pair() -> None:
    baseline = _layer("nettie-baseline-fcu.gtl")
    intersections = cross_net_feature_intersections(baseline, _authorization())

    assert baseline.file_function == F_CU_FUNCTION
    assert baseline.file_polarity == ("Positive",)
    assert baseline.parser_version == "1.5.0"
    assert baseline.geometry_version == "2.1.2"
    assert baseline.source_sha256 == (
        "c0de006573bbb768c12d78902588fe2574e51759b5d588ff5693ecceab205d12"
    )
    assert {(item.net, item.pad) for item in baseline.features if item.pad} == {
        ("RETURN_A", "J1.1"),
        ("RETURN_B", "J2.1"),
        ("RETURN_A", "NT1.1"),
        ("RETURN_B", "NT1.2"),
    }
    assert len(intersections) == 1
    assert (intersections[0].left_pad, intersections[0].right_pad) == TIE_PAD_PAIR
    assert intersections[0].authorized_by_source_bound_tie
    assert intersections[0].overlap_area_mm2 == 0.2


def test_simple_feature_geometry_matches_independent_analytic_oracle() -> None:
    layer = _layer("nettie-baseline-fcu.gtl")
    features = {item.pad: item for item in layer.features if item.pad is not None}
    circle = features["J1.1"].geometry
    rectangle = features["NT1.1"].geometry
    track = next(
        item.geometry for item in layer.features if item.pad is None and item.net == "RETURN_A"
    )

    circle_radius = 0.5
    circle_ideal_area = math.pi * circle_radius**2
    assert circle.bounds[0] <= 4.5
    assert circle.bounds[1] <= -5.5
    assert 0 <= 4.5 - circle.bounds[0] <= circle_radius * 0.000019
    assert 0 <= -5.5 - circle.bounds[1] <= circle_radius * 0.000019
    assert 0 <= circle.bounds[2] - 5.5 <= circle_radius * 0.000019
    assert 0 <= circle.bounds[3] + 4.5 <= circle_radius * 0.000019
    assert circle_ideal_area <= circle.area <= circle_ideal_area * 1.00002

    assert rectangle.bounds == pytest.approx((9.1, -5.5, 10.1, -4.5), abs=1e-12)
    assert rectangle.area == pytest.approx(1.0, abs=1e-12)

    track_radius = 0.15
    track_length = 4.1
    track_ideal_area = 2 * track_radius * track_length + math.pi * track_radius**2
    assert 0 <= 4.85 - track.bounds[0] <= track_radius * 0.000019
    assert 0 <= -5.15 - track.bounds[1] <= track_radius * 0.000019
    assert 0 <= track.bounds[2] - 9.25 <= track_radius * 0.000019
    assert 0 <= track.bounds[3] + 4.85 <= track_radius * 0.000019
    assert track_ideal_area <= track.area <= track_ideal_area * 1.00003


def test_rotated_rectangle_primitive_matches_independent_analytic_oracle() -> None:
    rectangle_type = getattr(import_module("gerbonara.graphic_primitives"), "Rectangle")  # noqa: B009
    primitive = rectangle_type(2.0, 3.0, 2.0, 1.0, math.radians(30.0))

    _, geometry, _ = x2_geometry._primitive_geometry_details(primitive)
    angle = primitive.rotation
    expected_width = abs(primitive.w * math.cos(angle)) + abs(primitive.h * math.sin(angle))
    expected_height = abs(primitive.w * math.sin(angle)) + abs(primitive.h * math.cos(angle))

    assert geometry.bounds == pytest.approx(
        (
            primitive.x - expected_width / 2,
            primitive.y - expected_height / 2,
            primitive.x + expected_width / 2,
            primitive.y + expected_height / 2,
        ),
        abs=1e-12,
    )
    assert geometry.area == pytest.approx(primitive.w * primitive.h, abs=1e-12)


@pytest.mark.parametrize(
    ("filename", "source_sha256", "reference_bounds", "reference_area"),
    (
        (
            "nettie-baseline-fcu.gtl",
            "c0de006573bbb768c12d78902588fe2574e51759b5d588ff5693ecceab205d12",
            (4.5, -5.5, 15.5, -4.5),
            5.533075878506924,
        ),
        (
            "nettie-extra-bridge-fcu.gtl",
            "bbeace8fdda187ef53c6a9928a6f44a462de5ee9906a4cfbac10413eaa2da5a3",
            (4.5, -7.15, 15.5, -4.5),
            9.42816368225953,
        ),
    ),
)
def test_copper_union_matches_gerbyx_geometry_reference(
    filename: str,
    source_sha256: str,
    reference_bounds: tuple[float, float, float, float],
    reference_area: float,
) -> None:
    # Reference values are from Gerbyx 0.4.0 in the isolated trial environment.
    layer = _layer(filename)
    merged_copper = unary_union([feature.geometry for feature in layer.features])

    assert layer.source_sha256 == source_sha256
    assert merged_copper.bounds == pytest.approx(reference_bounds, abs=0.00002)
    assert merged_copper.area == pytest.approx(reference_area, abs=0.0024)


def test_fixture_board_hash_is_stable_and_tooling_owned() -> None:
    board = FIXTURE_ROOT / "nettie-synthetic.kicad_pcb"

    assert sha256(board.read_bytes()).hexdigest() == (
        "cbba57f3ff042659b585ce442eadafad10e7901e2350a18d6f34dfd1210f548a"
    )
    assert "net_tie_pad_groups" in board.read_text(encoding="utf-8")


def test_added_gerber_bridge_is_reported_outside_exact_approved_pads() -> None:
    fault = _layer("nettie-extra-bridge-fcu.gtl")
    intersections = cross_net_feature_intersections(fault, _authorization())
    authorized = tuple(item for item in intersections if item.authorized_by_source_bound_tie)
    findings = tuple(item for item in intersections if not item.authorized_by_source_bound_tie)

    assert fault.source_sha256 == (
        "bbeace8fdda187ef53c6a9928a6f44a462de5ee9906a4cfbac10413eaa2da5a3"
    )
    assert len(authorized) == 1
    assert len(findings) == 2
    assert all(
        {item.left_net.casefold(), item.right_net.casefold()} == {"return_a", "return_b"}
        for item in findings
    )
    assert all(item.overlap_area_mm2 > 0 for item in intersections)


def test_no_x2_net_identity_fails_closed() -> None:
    with pytest.raises(IncompleteGerberEvidence, match="no unique net attribute"):
        _layer("nettie-no-x2-fcu.gtl")


def test_parser_version_mismatch_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(x2_runtime, "version", lambda package: "99.0.0")

    with pytest.raises(IncompleteGerberEvidence, match="Unsupported Gerber geometry runtime"):
        _layer("nettie-baseline-fcu.gtl")


def test_negative_file_polarity_fails_closed(tmp_path: Path) -> None:
    source = FIXTURE_ROOT / "nettie-baseline-fcu.gtl"
    mutated = tmp_path / "negative-file-polarity.gtl"
    original = source.read_text(encoding="ascii")
    mutated.write_text(
        original.replace("%TF.FilePolarity,Positive*%", "%TF.FilePolarity,Negative*%", 1),
        encoding="ascii",
    )

    with pytest.raises(IncompleteGerberEvidence, match="must be explicitly positive"):
        read_x2_copper_layer(mutated, F_CU_FUNCTION)


def test_ordered_clear_region_removes_prior_net_and_later_dark_region_refills() -> None:
    layer = read_x2_copper_layer(CLEAR_COMPOSITION_FIXTURE, F_CU_FUNCTION)
    features = {item.net: item for item in layer.features}

    assert layer.source_sha256 == "04fdcbbeb06e15056bf186f70a97caa34d10b41aa2d9a81dfd4f2ec25b2a50da"
    assert set(features) == {"RETURN_A", "RETURN_B"}
    assert features["RETURN_A"].feature_id == "object-000001"
    assert features["RETURN_B"].feature_id == "object-000003"
    assert features["RETURN_A"].geometry.area == 84
    assert features["RETURN_B"].geometry.area == 4
    assert features["RETURN_A"].geometry.covers(box(1, 1, 2, 2))
    assert not features["RETURN_A"].geometry.covers(box(4, 4, 6, 6))
    assert features["RETURN_B"].geometry.covers(box(4, 4, 6, 6))
    assert cross_net_feature_intersections(layer) == ()


def test_parser_hashes_and_parses_the_same_bounded_input_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = FIXTURE_ROOT / "nettie-baseline-fcu.gtl"
    copied_source = tmp_path / source.name
    captured_bytes = source.read_bytes()
    copied_source.write_bytes(captured_bytes)
    native_import_module = x2_geometry.import_module

    def import_with_path_mutation(name: str) -> object:
        module = native_import_module(name)
        if name != "gerbonara":
            return module

        class MutatingParser:
            @classmethod
            def from_string(cls, data: str, filename: Path | None = None) -> object:
                parsed = module.GerberFile.from_string(data, filename=filename)
                copied_source.write_bytes(b"changed after parser input was captured")
                return parsed

        return SimpleNamespace(GerberFile=MutatingParser)

    monkeypatch.setattr(x2_geometry, "import_module", import_with_path_mutation)

    layer = read_x2_copper_layer(copied_source, F_CU_FUNCTION)

    assert layer.source_sha256 == sha256(captured_bytes).hexdigest()
    assert copied_source.read_bytes() != captured_bytes


def test_parser_rejects_a_symlinked_gerber_input(tmp_path: Path) -> None:
    linked = tmp_path / "linked.gbr"
    linked.symlink_to(FIXTURE_ROOT / "nettie-baseline-fcu.gtl")

    with pytest.raises(IncompleteGerberEvidence, match="Cannot read Gerber evidence"):
        read_x2_copper_layer(linked, F_CU_FUNCTION)


def test_missing_authorization_keeps_net_tie_overlap_unapproved() -> None:
    baseline = _layer("nettie-baseline-fcu.gtl")

    intersections = cross_net_feature_intersections(baseline)

    assert len(intersections) == 1
    assert not intersections[0].authorized_by_source_bound_tie


def test_authorization_does_not_override_native_pad_net_identity() -> None:
    baseline = _layer("nettie-baseline-fcu.gtl")
    changed = replace(
        baseline,
        features=tuple(
            replace(feature, net="UNEXPECTED_NET") if feature.pad == "NT1.1" else feature
            for feature in baseline.features
        ),
    )

    intersections = cross_net_feature_intersections(changed, _authorization())

    assert intersections
    assert not any(item.authorized_by_source_bound_tie for item in intersections)
    assert any({item.left_pad, item.right_pad} == set(TIE_PAD_PAIR) for item in intersections)


def test_declared_pair_does_not_authorize_an_intersecting_conductor() -> None:
    layer = GerberX2CopperLayer(
        source_sha256="0" * 64,
        file_function=F_CU_FUNCTION,
        file_polarity=("Positive",),
        parser_version="1.5.0",
        geometry_version="2.1.2",
        features=(
            GerberX2CopperFeature(
                feature_id="object-000001",
                net="RETURN_A",
                pad="NT1.1",
                aperture_function="SMDPad",
                geometry=box(0, 0, 1, 1),
            ),
            GerberX2CopperFeature(
                feature_id="object-000002",
                net="RETURN_B",
                pad="NT1.2",
                aperture_function="Conductor",
                geometry=box(0.5, 0, 1.5, 1),
            ),
        ),
    )

    intersections = cross_net_feature_intersections(layer, _authorization())

    assert len(intersections) == 1
    assert not intersections[0].authorized_by_source_bound_tie


def test_outer_only_overlap_cannot_be_suppressed_as_an_authorized_net_tie() -> None:
    layer = GerberX2CopperLayer(
        source_sha256="0" * 64,
        file_function=F_CU_FUNCTION,
        file_polarity=("Positive",),
        parser_version="1.5.0",
        geometry_version="2.1.2",
        features=(
            GerberX2CopperFeature(
                feature_id="object-000001",
                net="RETURN_A",
                pad="NT1.1",
                aperture_function="SMDPad",
                geometry=box(0.0, 0.0, 1.0, 1.0),
                definite_geometry=box(0.0, 0.0, 1.0, 1.0),
            ),
            GerberX2CopperFeature(
                feature_id="object-000002",
                net="RETURN_B",
                pad="NT1.2",
                aperture_function="SMDPad",
                geometry=box(0.999, 0.0, 1.999, 1.0),
                definite_geometry=box(1.001, 0.0, 2.001, 1.0),
            ),
        ),
    )

    intersections = cross_net_feature_intersections(layer, _authorization())

    assert len(intersections) == 1
    assert intersections[0].approximation_only
    assert not intersections[0].authorized_by_source_bound_tie


def test_repeated_parse_has_deterministic_feature_geometry() -> None:
    first = _layer("nettie-extra-bridge-fcu.gtl")
    second = _layer("nettie-extra-bridge-fcu.gtl")

    assert first.source_sha256 == second.source_sha256
    assert tuple(item.feature_id for item in first.features) == tuple(
        item.feature_id for item in second.features
    )
    assert tuple(item.geometry.wkb for item in first.features) == tuple(
        item.geometry.wkb for item in second.features
    )
    assert tuple(
        item.definite_geometry.wkb if item.definite_geometry is not None else item.geometry.wkb
        for item in first.features
    ) == tuple(
        item.definite_geometry.wkb if item.definite_geometry is not None else item.geometry.wkb
        for item in second.features
    )
