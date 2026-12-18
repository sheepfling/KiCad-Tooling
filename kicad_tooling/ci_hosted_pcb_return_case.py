"""Run one native PCB return-path fault or control case."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .ci_hosted_pcb_return_context import (
    PcbReturnCaseEvidence,
    PcbReturnFixtureCase,
    PcbReturnFixtureContext,
)
from .ci_hosted_pcb_return_evidence import (
    verify_pcb_return_isolation_evidence,
    verify_pcb_return_net_tie_evidence,
    verify_pcb_return_plane_evidence,
    verify_pcb_return_via_evidence,
    verify_pcb_return_zone_island_evidence,
)
from .ci_hosted_pcb_return_resilience import native_return_resilience_failures
from .ci_hosted_pcb_return_via_geometry import verify_native_return_via_geometry
from .hwrepo import pcb_return_path_capture
from .hwrepo.evidence import digest
from .hwrepo.pcb_return_path_checks import (
    pcb_return_path_checks,
)
from .hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from .hwrepo.pcb_return_via_models import PcbReturnViaLimits


def verify_pcb_return_fixture_case(
    ctx: PcbReturnFixtureContext, fixture_case: PcbReturnFixtureCase
):
    """Evaluate one source-bound native copper return fixture."""
    (
        fixture_id,
        fixture_name,
        scenario,
        expected_connected,
        expected_islands,
        expected_island_indices,
        expected_tie_dnp,
        expected_isolated,
    ) = fixture_case
    scratch = Path(
        tempfile.mkdtemp(prefix=f"pcb-return-{ctx.project}-", dir=ctx.log.directory.resolve())
    )
    relative_project = scratch.relative_to(ctx.root) / f"{fixture_id}.kicad_pro"
    board = ctx.root / relative_project.with_suffix(".kicad_pcb")
    shutil.copyfile(ctx.fixture_root / fixture_name, board)
    fixture_config = ctx.config.model_copy(update={"project": relative_project.as_posix()})
    receipt = scratch / "receipt"
    try:
        if scenario == "direct":
            topology = PcbReturnDomainRequirement(
                id=fixture_id,
                basis="Synthetic fixture asserts only its stated direct same-net path",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J1.1", net="RETURN", footprint="Synthetic:TestPad"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J2.1", net="RETURN", footprint="Synthetic:TestPad"
                    ),
                ),
            )
            domains = (topology,)
        elif scenario == "bond":
            topology = PcbReturnDomainRequirement(
                id=fixture_id,
                basis="Synthetic fixture asserts an exact fitted KiCad net-tie bond",
                topology="bonded",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J1.1", net="RETURN_A", footprint="Synthetic:TestPad"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J2.1", net="RETURN_B", footprint="Synthetic:TestPad"
                    ),
                ),
                bonds=(
                    PcbReturnBondRequirement(
                        reference="NT1",
                        footprint="Synthetic:NetTie-2",
                        pad_groups=(("NT1.1", "NT1.2"),),
                    ),
                ),
            )
            domains = (topology,)
        elif scenario == "multiport-direct":
            endpoint_pads = tuple(
                f"J{reference}.{number}" for reference in range(1, 5) for number in ("7", "9")
            )
            topology = PcbReturnDomainRequirement(
                id=fixture_id,
                basis="Synthetic fixture asserts all four connector return pairs share copper",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=pad,
                        net="RETURN",
                        footprint="Synthetic:TestPad",
                    )
                    for pad in endpoint_pads
                ),
            )
            domains = (topology,)
        else:
            domains = (
                PcbReturnDomainRequirement(
                    id="isolation-a",
                    basis="Synthetic fixture asserts two connected endpoints in return domain A",
                    topology="direct",
                    endpoints=(
                        PcbReturnEndpointRequirement(
                            pad="J1.1", net="RETURN_A", footprint="Synthetic:TestPad"
                        ),
                        PcbReturnEndpointRequirement(
                            pad="J3.1", net="RETURN_A", footprint="Synthetic:TestPad"
                        ),
                    ),
                ),
                PcbReturnDomainRequirement(
                    id="isolation-b",
                    basis="Synthetic fixture asserts two connected endpoints in return domain B",
                    topology="direct",
                    endpoints=(
                        PcbReturnEndpointRequirement(
                            pad="J2.1",
                            net="RETURN_A" if scenario == "logical-isolation" else "RETURN_B",
                            footprint="Synthetic:TestPad",
                        ),
                        PcbReturnEndpointRequirement(
                            pad="J4.1",
                            net="RETURN_A" if scenario == "logical-isolation" else "RETURN_B",
                            footprint="Synthetic:TestPad",
                        ),
                    ),
                ),
            )
        requirement = PcbReturnPathsAnalysis(
            basis="Synthetic native PCB return-path fixture",
            domains=domains,
            require_declared_bonds=scenario == "bond",
        )
        (command, snapshot) = pcb_return_path_capture.capture_native_pcb_connectivity(
            ctx.root, fixture_config, receipt
        )
        if command.returncode != 0 or command.error is not None:
            raise ValueError(
                f"Native PCB fixture command failed: {command.stderr or command.error}"
            )
        if not pcb_return_path_capture.native_pcb_command_matches(command, fixture_config):
            raise ValueError("Native PCB fixture did not use the pinned read-only probe command")
        if snapshot is None:
            raise ValueError("Native PCB fixture returned no connectivity snapshot")
        checks = pcb_return_path_checks(
            requirement,
            snapshot,
            board_sha256=digest(board),
            kicad_version=ctx.config.kicad_version,
            image=ctx.config.image,
            probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
        )
        by_pad = {item.pad.casefold(): item for item in snapshot.pads}
        first_pad_id, second_pad_id = (
            ("j1.7", "j2.7") if scenario == "multiport-direct" else ("j1.1", "j2.1")
        )
        first = by_pad.get(first_pad_id)
        second = by_pad.get(second_pad_id)
        is_via_fixture = fixture_id.startswith("alternate-layer-")
        if scenario == "multiport-direct":
            required_pad_ids = {
                f"J{reference}.{number}".casefold()
                for reference in range(1, 5)
                for number in ("7", "9")
            }
            observed_connected = first is not None and required_pad_ids <= {
                pad.casefold() for pad in first.connected_pads
            }
        else:
            observed_connected = (
                first is not None
                and second is not None
                and ("j2.1" in {pad.casefold() for pad in first.connected_pads})
                and ("j1.1" in {pad.casefold() for pad in second.connected_pads})
            )
        connectivity_id = f"pcb-return-paths/{fixture_id}/connectivity"
        connectivity_check = next((check for check in checks if check.id == connectivity_id), None)
        failures: list[str] = []
        via_identity_repeatable = False
        case_evidence = PcbReturnCaseEvidence(
            fixture_id=fixture_id,
            scenario=scenario,
            expected_connected=expected_connected,
            expected_islands=expected_islands,
            expected_island_indices=expected_island_indices,
            expected_tie_dnp=expected_tie_dnp,
            expected_isolated=expected_isolated,
            root=ctx.root,
            config=ctx.config,
            fixture_config=fixture_config,
            scratch=scratch,
            snapshot=snapshot,
            first=first,
            second=second,
            checks=checks,
            connectivity_check=connectivity_check,
            observed_connected=observed_connected,
            is_via_fixture=is_via_fixture,
            failures=failures,
            via_identity_repeatable=via_identity_repeatable,
        )
        verify_pcb_return_via_evidence(case_evidence)
        expected_statuses: dict[str, str] = {}
        if scenario in {"isolation", "logical-isolation"}:
            expected_statuses.update(
                {
                    "pcb-return-paths/isolation-a/connectivity": "PASS",
                    "pcb-return-paths/isolation-b/connectivity": "PASS",
                    "pcb-return-paths/logical-isolation/isolation-a/isolation-b": "FAIL"
                    if scenario == "logical-isolation"
                    else "PASS",
                    "pcb-return-paths/isolation/isolation-a/isolation-b": "PASS"
                    if expected_isolated
                    else "FAIL",
                }
            )
        else:
            connectivity_id = f"pcb-return-paths/{fixture_id}/connectivity"
            expected_connectivity_status = "PASS" if expected_connected else "FAIL"
            expected_statuses[connectivity_id] = expected_connectivity_status
        if fixture_id == "via-layer-widths":
            failures.extend(
                native_return_resilience_failures(
                    domains[0], snapshot, board, ctx.config.kicad_version, ctx.config.image
                )
            )
            verify_native_return_via_geometry(
                domains[0],
                snapshot,
                board_sha256=digest(board),
                kicad_version=ctx.config.kicad_version,
                image=ctx.config.image,
                failures=failures,
            )
            narrow = next((via for via in snapshot.vias if via.x_nm == 10_000_000), None)
            if narrow is None or tuple(
                (item.layer, item.diameter_nm) for item in narrow.layer_widths
            ) != (("F.Cu", 800_000), ("In1.Cu", 500_000), ("In2.Cu", 800_000), ("B.Cu", 800_000)):
                failures.append("Multilayer native via widths differ from the synthetic board")
            for maximum, expected in ((5_000_000, "PASS"), (4_999_999, "FAIL")):
                limits = PcbReturnViaLimits(
                    basis="Synthetic endpoint proximity", maximum_endpoint_distance_nm=maximum
                )
                bounded = domains[0].model_copy(update={"via_limits": limits})
                rows = pcb_return_path_checks(
                    PcbReturnPathsAnalysis(basis="Synthetic via proximity", domains=(bounded,)),
                    snapshot,
                    board_sha256=digest(board),
                    kicad_version=ctx.config.kicad_version,
                    image=ctx.config.image,
                    probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
                )
                first_distance = next(
                    (row for row in rows if row.id.endswith("/endpoint-distance/J1.1")), None
                )
                second_distance = next(
                    (row for row in rows if row.id.endswith("/endpoint-distance/J2.1")), None
                )
                if (
                    first_distance is None
                    or first_distance.status != "PASS"
                    or second_distance is None
                    or second_distance.status != expected
                ):
                    failures.append(
                        f"Native endpoint proximity did not establish {expected} at {maximum} nm"
                    )
            for spacing, expected in ((1_000_000, "PASS"), (1_000_001, "FAIL")):
                limits = PcbReturnViaLimits(
                    basis="Synthetic inner-layer annular and spacing limits",
                    minimum_annular_width_nm=150_000,
                    minimum_center_spacing_nm=spacing,
                )
                bounded = domains[0].model_copy(update={"via_limits": limits})
                rows = pcb_return_path_checks(
                    PcbReturnPathsAnalysis(basis="Synthetic multilayer via", domains=(bounded,)),
                    snapshot,
                    board_sha256=digest(board),
                    kicad_version=ctx.config.kicad_version,
                    image=ctx.config.image,
                    probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
                )
                geometry = next(
                    (row for row in rows if narrow and row.id.endswith("/" + narrow.id)), None
                )
                spacing_check = next(
                    (row for row in rows if row.id.endswith("/center-spacing")), None
                )
                if geometry is None or geometry.status != "FAIL":
                    failures.append("Narrow inner via layer did not fail the annular limit")
                if spacing_check is None or spacing_check.status != expected:
                    failures.append(
                        f"Native via spacing did not establish {expected} at {spacing} nm"
                    )
        if fixture_id == "alternate-layer-via":
            if len(snapshot.vias) != 1 or tuple(
                (item.layer, item.diameter_nm) for item in snapshot.vias[0].layer_widths
            ) != (("F.Cu", 800_000), ("B.Cu", 800_000)):
                failures.append("Native via layer widths differ from the synthetic board")
            limits = PcbReturnViaLimits(
                basis="Synthetic native nominal via limits",
                layer_span=("F.Cu", "B.Cu"),
                minimum_count=1,
                minimum_center_spacing_nm=100_000,
                minimum_diameter_nm=800_000,
                minimum_drill_nm=300_000,
                minimum_annular_width_nm=250_000,
            )
            for minimum, loss, expected in (
                (250_000, None, "PASS"),
                (250_001, None, "FAIL"),
                (240_000, 10_000, "PASS"),
                (240_001, 10_000, "FAIL"),
            ):
                bounded = domains[0].model_copy(
                    update={
                        "via_limits": limits.model_copy(
                            update={
                                "minimum_annular_width_nm": minimum,
                                "maximum_annular_radial_loss_nm": loss,
                            }
                        )
                    }
                )
                via_checks = pcb_return_path_checks(
                    PcbReturnPathsAnalysis(
                        basis="Synthetic native via geometry", domains=(bounded,)
                    ),
                    snapshot,
                    board_sha256=digest(board),
                    kicad_version=ctx.config.kicad_version,
                    image=ctx.config.image,
                    probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
                )
                measured = [row for row in via_checks if "/vias/" in row.id]
                count = next((row for row in measured if row.id.endswith("/minimum-count")), None)
                spacing = next(
                    (row for row in measured if row.id.endswith("/center-spacing")), None
                )
                geometry = [
                    row
                    for row in measured
                    if not row.id.endswith(("/minimum-count", "/center-spacing"))
                ]
                if spacing is None or spacing.status != "NOT_RUN":
                    failures.append("Single native via cannot establish center spacing")
                if count is None or count.status != "PASS":
                    failures.append("Native via center count did not meet the reviewed minimum")
                if len(geometry) != 1 or geometry[0].status != expected:
                    failures.append(
                        f"Native via geometry did not establish {expected} at {minimum} nm"
                    )
        if scenario == "bond" and expected_tie_dnp is not None:
            expected_statuses[f"pcb-return-paths/{fixture_id}/bond/NT1"] = (
                "FAIL" if expected_tie_dnp else "PASS"
            )
            expected_statuses[f"pcb-return-paths/{fixture_id}/bond-inventory"] = (
                "NOT_RUN" if expected_tie_dnp else "PASS"
            )
            if not expected_tie_dnp:
                direct_domain = PcbReturnDomainRequirement(
                    id="undeclared",
                    basis="Synthetic single-side return inventory",
                    topology="direct",
                    endpoints=(
                        PcbReturnEndpointRequirement(
                            pad="J1.1", net="RETURN_A", footprint="Synthetic:TestPad"
                        ),
                        PcbReturnEndpointRequirement(
                            pad="NT1.1", net="RETURN_A", footprint="Synthetic:NetTie-2"
                        ),
                    ),
                )
                undeclared = PcbReturnPathsAnalysis(
                    basis="Synthetic undeclared fitted bond",
                    domains=(direct_domain,),
                    require_declared_bonds=True,
                )
                inventory = next(
                    check
                    for check in pcb_return_path_checks(
                        undeclared,
                        snapshot,
                        board_sha256=digest(board),
                        kicad_version=ctx.config.kicad_version,
                        image=ctx.config.image,
                        probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
                    )
                    if check.id == "pcb-return-paths/undeclared/bond-inventory"
                )
                if inventory.status != "FAIL":
                    failures.append("Native undeclared fitted bond was not detected")
        failures.extend(
            [
                f"{check.id}: {check.detail}"
                for check in checks
                if check.status != expected_statuses.get(check.id, "PASS")
            ]
        )
        if scenario == "direct" and observed_connected != expected_connected:
            failures.append(
                "Native copper pad membership does not match the fixture's declared topology"
            )
        verify_pcb_return_plane_evidence(case_evidence)
        verify_pcb_return_net_tie_evidence(case_evidence)
        verify_pcb_return_isolation_evidence(case_evidence)
        verify_pcb_return_zone_island_evidence(case_evidence)
        if failures:
            raise ValueError("Native PCB return fixture failed: " + "; ".join(failures))
    except Exception as exc:
        ctx.log.event(
            f"pcb-return-fixture/{fixture_id}",
            "FAIL",
            project=ctx.project,
            kicad_version=ctx.config.kicad_version,
            error=str(exc),
        )
        raise
    via_identity_repeatable = case_evidence.via_identity_repeatable
    if expected_islands is None:
        event_fields: dict[str, str | float] = {
            "project": ctx.project,
            "kicad_version": ctx.config.kicad_version,
            "expected_connectivity": "connected" if expected_connected else "open",
            "receipt": receipt.relative_to(ctx.root).as_posix(),
        }
        if expected_isolated is not None:
            event_fields["expected_isolation"] = "separate" if expected_isolated else "bridged"
        if fixture_id == "via-layer-widths":
            expected_widths = (
                ("F.Cu", 800_000),
                ("In1.Cu", 500_000),
                ("In2.Cu", 800_000),
                ("B.Cu", 800_000),
            )
            narrow = next((via for via in snapshot.vias if via.x_nm == 10_000_000), None)
            if (
                narrow is None
                or tuple((item.layer, item.diameter_nm) for item in narrow.layer_widths)
                != expected_widths
            ):
                failures.append("Multilayer native via widths differ from the synthetic board")
            limits = PcbReturnViaLimits(
                basis="Synthetic inner-layer annular floor", minimum_annular_width_nm=150_000
            )
            bounded = domains[0].model_copy(update={"via_limits": limits})
            rows = pcb_return_path_checks(
                PcbReturnPathsAnalysis(basis="Synthetic multilayer via", domains=(bounded,)),
                snapshot,
                board_sha256=digest(board),
                kicad_version=ctx.config.kicad_version,
                image=ctx.config.image,
                probe_sha256=pcb_return_path_capture.expected_probe_sha256(),
            )
            geometry = [row for row in rows if "/vias/" in row.id]
            if len(geometry) != 1 or geometry[0].status != "FAIL":
                failures.append("Narrow inner via layer did not fail the annular limit")
        if fixture_id == "alternate-layer-via":
            event_fields["via_identity_repeatable"] = "true" if via_identity_repeatable else "false"
        if fixture_id == "stitched-planes":
            event_fields["plane_stitch_repeatable"] = "true" if via_identity_repeatable else "false"
            event_fields["zone_layers"] = "F.Cu,B.Cu"
        ctx.log.event(f"pcb-return-fixture/{fixture_id}", "PASS", **event_fields)
    else:
        ctx.log.event(
            f"pcb-return-fixture/{fixture_id}",
            "PASS",
            project=ctx.project,
            kicad_version=ctx.config.kicad_version,
            expected_connectivity="connected" if expected_connected else "open",
            filled_island_count=expected_islands,
            receipt=receipt.relative_to(ctx.root).as_posix(),
        )
