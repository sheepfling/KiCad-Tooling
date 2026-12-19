"""Native geometry regression for mapped PCB decoupling placement."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal, cast

from .ci_hosted_pcb_fixture_support import (
    HostedPcbFixtureFailure,
    capture_verified_pcb_snapshot,
    prepare_pcb_fixture,
)
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest
from .hwrepo.pcb_decoupling import pcb_decoupling_entries
from .hwrepo.pcb_decoupling_models import (
    PcbDecouplingCapacitor,
    PcbDecouplingMap,
    PcbDecouplingRequirement,
)


def decoupling_placement_fixture_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> None:
    """Check exact pad distances, connected return vias, and a distant-via fault."""
    context = prepare_pcb_fixture(
        root,
        project=project,
        image=image,
        log=log,
        lane="PCB decoupling",
        scratch_prefix="pcb-decoupling",
    )
    root = context.root
    config = context.config
    source = context.fixture_root / "pcb-decoupling-placement.kicad_pcb"
    relative_project = context.scratch.relative_to(root) / "decoupling.kicad_pro"
    board = root / relative_project.with_suffix(".kicad_pcb")
    shutil.copyfile(source, board)
    source_hash = digest(board)
    fixture_config = config.model_copy(update={"project": relative_project.as_posix()})
    capacitors = (
        PcbDecouplingCapacitor(
            reference="C1",
            footprint="Synthetic:Cap_0603",
            supply_pad="C1.1",
            return_pad="C1.2",
        ),
        PcbDecouplingCapacitor(
            reference="C2",
            footprint="Synthetic:Cap_0603",
            supply_pad="C2.1",
            return_pad="C2.2",
        ),
    )
    requirement = PcbDecouplingRequirement(
        id="synthetic-vdd",
        basis=(
            "Native fault/control fixture; 1000 um is an exact test boundary, "
            "not a design recommendation"
        ),
        ic_reference="U1",
        ic_footprint="Synthetic:IC_QFN",
        supply_pad="U1.1",
        return_pad="U1.2",
        supply_net="VDD",
        return_net="GND",
        capacitors=capacitors,
        selection="any",
        max_distance_um=1000,
        max_return_via_distance_um=1000,
        max_return_pad_distance_um=1000,
        max_combined_pad_distance_um=2000,
    )
    placement_map = PcbDecouplingMap(
        basis="Synthetic native PCB geometry and connectivity regression",
        requirements=(requirement,),
    )
    try:
        retained_snapshot = None
        for repeat in ("first", "repeat"):
            snapshot = capture_verified_pcb_snapshot(
                context,
                fixture_config,
                context.scratch / f"receipt-{repeat}",
                expected_board_sha256=source_hash,
                purpose="PCB decoupling fixture",
                require_outer_copper=True,
            )
            pads = {item.pad.casefold(): item for item in snapshot.pads}
            vias = {item.id: item for item in snapshot.vias}
            c1_return = pads["c1.2"]
            if len(c1_return.connected_vias) != 1:
                raise ValueError("Native decoupling fixture must connect C1 return to one via")
            connected_return_via = vias[c1_return.connected_vias[0]]
            via_distance_squared = min(
                (x - connected_return_via.x_nm) ** 2 + (y - connected_return_via.y_nm) ** 2
                for x, y in c1_return.positions_nm
            )
            if via_distance_squared != 1_000_000**2:
                raise ValueError(
                    "Native C1 return-to-connected-via distance changed: "
                    f"squared distance {via_distance_squared} nm^2"
                )
            pads_by_capacitor = {"c1.1": 1_000_000, "c2.1": 15_000_000}
            for reference, expected_distance in pads_by_capacitor.items():
                first = pads["u1.1"].positions_nm
                second = pads[reference].positions_nm
                measured_squared = min(
                    (x1 - x2) ** 2 + (y1 - y2) ** 2 for x1, y1 in first for x2, y2 in second
                )
                if measured_squared != expected_distance**2:
                    raise ValueError(
                        f"Native pad-center distance to {reference} changed: "
                        f"squared distance {measured_squared} nm^2"
                    )
            rotated = pads["c3.1"].positions_nm[0]
            if rotated[0] != 40_000_000 or abs(rotated[1] - 20_000_000) != 1_000_000:
                raise ValueError(f"Rotated footprint pad position is incorrect: {rotated}")
            entries = pcb_decoupling_entries(placement_map, snapshot)
            if (
                len(entries) != 1
                or entries[0].status != "COMPLETE"
                or entries[0].selected_capacitors != ("C1",)
                or tuple(item.distance_nm for item in entries[0].candidates)
                != (1_000_000, 15_000_000)
                or entries[0].max_return_via_distance_um != 1000
                or entries[0].candidates[0].return_via_distance_nm != 1_000_000
                or entries[0].candidates[0].return_pad_distance_nm != 1_000_000
                or entries[0].candidates[0].connected_return_via_count != 1
            ):
                raise ValueError(f"Native placement fault/control result changed: {entries}")
            same_side = requirement.model_copy(update={"require_same_side": True})
            side_entries = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(same_side,)), snapshot
            )
            if (
                side_entries[0].status != "COMPLETE"
                or not side_entries[0].candidates[0].same_side_verified
                or side_entries[0].candidates[0].ic_side != "F.Cu"
                or side_entries[0].candidates[0].capacitor_side != "F.Cu"
            ):
                raise ValueError("Native same-side decoupling control changed")
            missing_placements = snapshot.model_copy(update={"footprints": ()})
            side_fault = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(same_side,)),
                missing_placements,
            )
            if side_fault[0].status != "INCOMPLETE":
                raise ValueError("Missing native footprint sides cannot satisfy placement")
            via_side = requirement.model_copy(update={"require_return_via_mounting_side": True})
            via_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(via_side,))
            via_control = pcb_decoupling_entries(via_map, snapshot)[0]
            if (
                via_control.status != "COMPLETE"
                or via_control.candidates[0].nearest_return_via_span is None
                or "F.Cu" not in via_control.candidates[0].nearest_return_via_span
                or pcb_decoupling_entries(via_map, missing_placements)[0].status != "INCOMPLETE"
            ):
                raise ValueError("Native return-via mounting-side evidence changed")
            tight_return = requirement.model_copy(update={"max_return_pad_distance_um": 999})
            return_fault = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(tight_return,)), snapshot
            )
            if return_fault[0].status != "INCOMPLETE" or not any(
                "return-pad limit" in issue for issue in return_fault[0].issues
            ):
                raise ValueError("Native IC-to-capacitor return-pad limit did not reject the fault")
            combined_fault = requirement.model_copy(update={"max_combined_pad_distance_um": 1999})
            combined_entries = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(combined_fault,)),
                snapshot,
            )
            if combined_entries[0].status != "INCOMPLETE":
                raise ValueError("Native combined pad-distance limit did not reject the fault")
            farthest = requirement.model_copy(update={"pad_distance_mode": "farthest"})
            farthest_entries = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(farthest,)), snapshot
            )
            if (
                farthest_entries[0].status != "COMPLETE"
                or farthest_entries[0].candidates[0].return_pad_distance_nm != 1_000_000
            ):
                raise ValueError("Native single-pad farthest-distance control changed")
            for count, expected in ((1, "COMPLETE"), (2, "INCOMPLETE")):
                via_scope = requirement.model_copy(
                    update={"min_return_vias_within_distance": count}
                )
                via_entries = pcb_decoupling_entries(
                    PcbDecouplingMap(basis=placement_map.basis, requirements=(via_scope,)), snapshot
                )
                if (
                    via_entries[0].status != expected
                    or len(via_entries[0].candidates[0].nearby_return_via_ids) != 1
                ):
                    raise ValueError("Native nearby return-via count control changed")
            for kind, expected in (("through", "COMPLETE"), ("micro", "INCOMPLETE")):
                via_scope = requirement.model_copy(update={"return_via_kinds": (kind,)})
                via_entries = pcb_decoupling_entries(
                    PcbDecouplingMap(basis=placement_map.basis, requirements=(via_scope,)), snapshot
                )
                if via_entries[0].status != expected:
                    raise ValueError("Native return-via kind control changed")
            for span, expected in (
                (("B.Cu", "F.Cu"), "COMPLETE"),
                (("F.Cu", "In1.Cu"), "INCOMPLETE"),
            ):
                via_scope = requirement.model_copy(update={"return_via_spans": (span,)})
                via_entries = pcb_decoupling_entries(
                    PcbDecouplingMap(basis=placement_map.basis, requirements=(via_scope,)), snapshot
                )
                if via_entries[0].status != expected:
                    raise ValueError("Native return-via layer-span control changed")
            all_entries = pcb_decoupling_entries(
                PcbDecouplingMap(
                    basis=placement_map.basis,
                    requirements=(requirement.model_copy(update={"selection": "all"}),),
                ),
                snapshot,
            )
            if all_entries[0].status != "INCOMPLETE":
                raise ValueError("Native all-candidate control missed the distant capacitor")
            for count, expected in ((1, "COMPLETE"), (2, "INCOMPLETE")):
                minimum = requirement.model_copy(
                    update={"selection": "minimum", "minimum_capacitors": count}
                )
                result = pcb_decoupling_entries(
                    PcbDecouplingMap(basis=placement_map.basis, requirements=(minimum,)), snapshot
                )
                if result[0].status != expected or result[0].selected_capacitors != ("C1",):
                    raise ValueError("Native minimum-capacitor selection control changed")
            bank = requirement.model_copy(
                update={
                    "selection": "all",
                    "max_distance_um": 15000,
                    "max_return_pad_distance_um": 15000,
                    "max_return_via_distance_um": 14000,
                    "max_combined_pad_distance_um": None,
                }
            )
            for count, expected in ((1, "COMPLETE"), (2, "INCOMPLETE")):
                scoped = bank.model_copy(update={"min_distinct_bank_return_vias": count})
                result = pcb_decoupling_entries(
                    PcbDecouplingMap(basis=placement_map.basis, requirements=(scoped,)), snapshot
                )
                if result[0].status != expected:
                    raise ValueError(f"Native distinct bank return-via control changed: {result}")
            spaced = bank.model_copy(
                update={
                    "min_distinct_bank_return_vias": 1,
                    "min_bank_return_via_spacing_um": 1000,
                }
            )
            result = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(spaced,)), snapshot
            )
            if result[0].status != "COMPLETE":
                raise ValueError("Native single-center bank spacing control changed")
            if retained_snapshot is None:
                retained_snapshot = snapshot
            elif retained_snapshot != snapshot:
                raise ValueError("Repeated native pad centers changed for identical board inputs")

        fixture_text = source.read_text(encoding="utf-8")
        direct_requirement = requirement.model_copy(
            update={"require_direct_return_via_track": True}
        )
        direct_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(direct_requirement,))
        if pcb_decoupling_entries(direct_map, snapshot)[0].status != "INCOMPLETE":
            raise ValueError("An interior pad/via contact cannot establish a direct track")
        original_track = '(segment (start 10 11) (end 25 11) (width 0.25) (layer "F.Cu") (net 2)'
        if fixture_text.count(original_track) != 1:
            raise ValueError("Native direct-via fixture requires one return track")
        split_tracks = (
            '(segment (start 10 11) (end 11 11) (width 0.25) (layer "F.Cu") (net 2)'
            ' (uuid "00000000-0000-0000-0000-000000000007"))\n'
            '  (segment (start 11 11) (end 12 11) (width 0.25) (layer "F.Cu") (net 2)'
            ' (uuid "00000000-0000-0000-0000-000000000008"))\n'
            '  (segment (start 12 11) (end 25 11) (width 0.25) (layer "F.Cu") (net 2)'
        )
        board.write_text(fixture_text.replace(original_track, split_tracks, 1), encoding="utf-8")
        direct_snapshot = capture_verified_pcb_snapshot(
            context,
            fixture_config,
            context.scratch / "direct-via-track",
            expected_board_sha256=digest(board),
            purpose="PCB direct return-via track fixture",
            require_outer_copper=True,
        )
        direct_entry = pcb_decoupling_entries(direct_map, direct_snapshot)[0]
        if (
            direct_entry.status != "COMPLETE"
            or not direct_entry.candidates[0].direct_return_via_track
        ):
            raise ValueError("Native direct return-via track control changed")
        bounded = direct_requirement.model_copy(
            update={"max_direct_return_via_track_length_um": 1000}
        )
        bounded_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(bounded,))
        boundary = pcb_decoupling_entries(bounded_map, direct_snapshot)[0]
        too_short = bounded.model_copy(update={"max_direct_return_via_track_length_um": 999})
        short_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(too_short,))
        if (
            boundary.status != "COMPLETE"
            or boundary.candidates[0].direct_return_via_track_length_squared_nm2 != 1_000_000**2
            or pcb_decoupling_entries(short_map, direct_snapshot)[0].status != "INCOMPLETE"
        ):
            raise ValueError("Native direct return-via length boundary changed")
        mounted = bounded.model_copy(update={"require_return_via_mounting_side": True})
        mounted_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(mounted,))
        mounted_entry = pcb_decoupling_entries(mounted_map, direct_snapshot)[0]
        if (
            mounted_entry.status != "COMPLETE"
            or mounted_entry.candidates[0].direct_return_via_track_layer != "F.Cu"
        ):
            raise ValueError("Native direct return-via mounting layer changed")
        width_bound = mounted.model_copy(update={"min_direct_return_via_track_width_um": 250})
        width_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(width_bound,))
        narrow = width_bound.model_copy(update={"min_direct_return_via_track_width_um": 251})
        narrow_map = PcbDecouplingMap(basis=placement_map.basis, requirements=(narrow,))
        width_entry = pcb_decoupling_entries(width_map, direct_snapshot)[0]
        if (
            width_entry.status != "COMPLETE"
            or width_entry.candidates[0].direct_return_via_track_width_nm != 250000
            or pcb_decoupling_entries(narrow_map, direct_snapshot)[0].status != "INCOMPLETE"
        ):
            raise ValueError("Native direct return-via width boundary changed")
        marker = '(property "Reference" "C1")'
        if fixture_text.count(marker) != 1:
            raise ValueError("Native stacked-pad fixture requires one C1 reference")
        extra_pad = (
            '\n    (pad "2" smd rect (at 0 3) (size 0.6 0.6)'
            '\n      (layers "F.Cu" "F.Paste" "F.Mask") (net 2 "GND"))'
        )
        board.write_text(fixture_text.replace(marker, marker + extra_pad, 1), encoding="utf-8")
        stacked_hash = digest(board)
        stacked = capture_verified_pcb_snapshot(
            context,
            fixture_config,
            context.scratch / "stacked-pad",
            expected_board_sha256=stacked_hash,
            purpose="PCB duplicate-pad-center fixture",
            require_outer_copper=True,
        )
        stacked_pads = {item.pad.casefold(): item for item in stacked.pads}
        if len(stacked_pads["c1.2"].positions_nm) != 2:
            raise ValueError("Native stacked-pad fixture did not retain both centers")
        for mode, expected in (
            ("nearest", "COMPLETE"),
            ("farthest", "INCOMPLETE"),
            ("single", "INCOMPLETE"),
        ):
            scoped = requirement.model_copy(
                update={
                    "pad_distance_mode": cast(Literal["nearest", "farthest", "single"], mode),
                    "max_return_via_distance_um": None,
                }
            )
            result = pcb_decoupling_entries(
                PcbDecouplingMap(basis=placement_map.basis, requirements=(scoped,)), stacked
            )
            if result[0].status != expected:
                raise ValueError(f"Native stacked-pad {mode} policy failed: {result}")
        if fixture_text.count("(at 12 11)") != 1:
            raise ValueError("Native return-via fixture no longer has its unique test coordinate")
        board.write_text(fixture_text.replace("(at 12 11)", "(at 13 11)", 1), encoding="utf-8")
        fault_hash = digest(board)
        retained_fault_snapshot = None
        for repeat in ("first", "repeat"):
            fault_snapshot = capture_verified_pcb_snapshot(
                context,
                fixture_config,
                context.scratch / f"return-via-fault-{repeat}",
                expected_board_sha256=fault_hash,
                purpose="PCB return-via fault fixture",
                require_outer_copper=True,
            )
            fault_entries = pcb_decoupling_entries(placement_map, fault_snapshot)
            if (
                len(fault_entries) != 1
                or fault_entries[0].status != "INCOMPLETE"
                or fault_entries[0].selected_capacitors
                or fault_entries[0].candidates[0].return_via_distance_nm != 2_000_000
            ):
                raise ValueError(
                    f"Native distant-return-via fault was not detected: {fault_entries}"
                )
            if retained_fault_snapshot is None:
                retained_fault_snapshot = fault_snapshot
            elif retained_fault_snapshot != fault_snapshot:
                raise ValueError("Repeated native return-via evidence changed for identical input")
        log.event(
            "pcb-decoupling-fixture/placement",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            fixture_sha256=source_hash,
            near_distance_nm=1_000_000,
            distant_distance_nm=15_000_000,
            connected_return_via_distance_nm=1_000_000,
            return_pad_distance_nm=1_000_000,
            distant_return_via_fault_distance_nm=2_000_000,
            return_via_fault_sha256=fault_hash,
            rotated_pad="40.000,19.000 or 40.000,21.000 mm",
            repeatable="true",
            receipt=(context.scratch.relative_to(root) / "receipt-first").as_posix(),
        )
    except Exception as exc:
        log.event(
            "pcb-decoupling-fixture/placement",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            fixture_sha256=source_hash,
            error=str(exc),
        )
        raise HostedPcbFixtureFailure(str(exc)) from exc
