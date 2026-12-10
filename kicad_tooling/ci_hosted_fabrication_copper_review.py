"""Exact-version native acceptance for source-bound Gerber copper review."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_fabrication_receipt_models import NativeFabricationCopperReceipt
from .ci_hosted_fabrication_support import normalized_fabrication_artifact_hashes
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview
from .hwrepo.release_fabrication_copper_review import review_fabrication_copper_connectivity

_FIXTURE_NAME = "pcb-return-isolation-bridged.kicad_pcb"
_FIXTURE_SHA256 = "df14ee718a74d9d5070cc67ae0748c57fbb1d444f127e8caeeb7f2081617c0cd"
_VIA_FIXTURE_NAME = "pcb-return-alternate-layer-via.kicad_pcb"
_VIA_FIXTURE_SHA256 = "f04f0c0551baf6cb132ba6057a3dc6d026d135fb7ef540179da36f52e7dcb18f"
_ZONE_FIXTURE_NAME = "pcb-return-copper-zone-solid.kicad_pcb"
_ZONE_FIXTURE_SHA256 = "da67ce09b4746e889e84bbf0e240998df1f76a28f9567f21b337b6ba571b2d37"
_THERMAL_ZONE_FIXTURE_NAME = "pcb-return-zone-connected.kicad_pcb"
_THERMAL_ZONE_FIXTURE_SHA256 = "0a625534d91ad4393938fbaf6ccffdb36e33819fe6721c757b8d05d27e70584b"
_ZONE_HOLE_FIXTURE_NAME = "zone-hole.kicad_pcb"
_ZONE_HOLE_FIXTURE_SHA256 = "866d07fee7d712ccca5e4d0754db9eaa9c740f7bd38358394bf2e42a01339a47"


def fabrication_copper_review_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate control exports, then mutate only disposable Gerber copies."""
    root = root.resolve()
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native fabrication review requires a registered exact KiCad 10 image")
    fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _FIXTURE_NAME
    if digest(fixture) != _FIXTURE_SHA256:
        raise ValueError("Synthetic copper-review board changed from its reviewed digest")
    via_fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _VIA_FIXTURE_NAME
    if digest(via_fixture) != _VIA_FIXTURE_SHA256:
        raise ValueError("Synthetic plated-via board changed from its reviewed digest")
    zone_fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _ZONE_FIXTURE_NAME
    if digest(zone_fixture) != _ZONE_FIXTURE_SHA256:
        raise ValueError("Synthetic solid-zone board changed from its reviewed digest")
    thermal_zone_fixture = (
        tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _THERMAL_ZONE_FIXTURE_NAME
    )
    if digest(thermal_zone_fixture) != _THERMAL_ZONE_FIXTURE_SHA256:
        raise ValueError("Synthetic thermal-zone board changed from its reviewed digest")
    zone_hole_fixture = (
        tooling_checkout_root()
        / "tests/fixtures/fabrication-copper-review"
        / (_ZONE_HOLE_FIXTURE_NAME)
    )
    if digest(zone_hole_fixture) != _ZONE_HOLE_FIXTURE_SHA256:
        raise ValueError("Synthetic zone-hole board changed from its reviewed digest")

    scratch = Path(tempfile.mkdtemp(prefix="fabrication-copper-review-", dir=log.directory))
    inputs, output = scratch / "input", scratch / "output"
    inputs.mkdir()
    output.mkdir()
    shutil.copyfile(fixture, inputs / "board.kicad_pcb")
    shutil.copyfile(via_fixture, inputs / "via-board.kicad_pcb")
    shutil.copyfile(zone_fixture, inputs / "zone-board.kicad_pcb")
    shutil.copyfile(thermal_zone_fixture, inputs / "thermal-zone-board.kicad_pcb")
    shutil.copyfile(zone_hole_fixture, inputs / "zone-hole-board.kicad_pcb")
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'actual="$(kicad-cli version)"\n'
        f'test "$actual" = "{kicad_version}"\n'
        "for run in first repeat; do\n"
        '  mkdir -p "/output/${run}"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}" "/fixtures/board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/board.d356" '
        '"/fixtures/board.kicad_pcb"\n'
        '  mkdir -p "/output/${run}/via"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}/via" "/fixtures/via-board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/via/board.d356" '
        '"/fixtures/via-board.kicad_pcb"\n'
        '  mkdir -p "/output/${run}/zone"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}/zone" "/fixtures/zone-board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/zone/board.d356" '
        '"/fixtures/zone-board.kicad_pcb"\n'
        '  mkdir -p "/output/${run}/thermal-zone"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}/thermal-zone" '
        '"/fixtures/thermal-zone-board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/thermal-zone/board.d356" '
        '"/fixtures/thermal-zone-board.kicad_pcb"\n'
        '  mkdir -p "/output/${run}/zone-hole"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}/zone-hole" '
        '"/fixtures/zone-hole-board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/zone-hole/board.d356" '
        '"/fixtures/zone-hole-board.kicad_pcb"\n'
        "done\n"
    )
    pinned = pinned_image(image)
    argv = (
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m",
        *user,
        "-e",
        "HOME=/tmp/kicad-fabrication-copper-review",
        "-v",
        f"{inputs}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned,
        "-ec",
        script,
    )
    log.event(
        "fabrication-copper-review/native-export",
        "START",
        kicad_version=kicad_version,
        image=pinned,
        fixture_sha256=digest(inputs / "board.kicad_pcb"),
    )
    log.run("native-export", argv, cwd=root)
    first, repeated = output / "first", output / "repeat"
    first_hashes = _review_artifact_hashes(first)
    via_first, via_repeated = first / "via", repeated / "via"
    via_hashes = _review_artifact_hashes(via_first)
    zone_first, zone_repeated = first / "zone", repeated / "zone"
    zone_hashes = _review_artifact_hashes(zone_first)
    thermal_zone_first, thermal_zone_repeated = first / "thermal-zone", repeated / "thermal-zone"
    thermal_zone_hashes = _review_artifact_hashes(thermal_zone_first)
    zone_hole_first, zone_hole_repeated = first / "zone-hole", repeated / "zone-hole"
    zone_hole_hashes = _review_artifact_hashes(zone_hole_first)
    if (
        first_hashes != _review_artifact_hashes(repeated)
        or via_hashes != (_review_artifact_hashes(via_repeated))
        or zone_hashes != _review_artifact_hashes(zone_repeated)
        or thermal_zone_hashes != _review_artifact_hashes(thermal_zone_repeated)
        or zone_hole_hashes != _review_artifact_hashes(zone_hole_repeated)
    ):
        raise ValueError("Native Gerber and IPC-D-356 outputs were not repeatable")

    d356 = first / "board.d356"
    gerbers = tuple(sorted(first.glob("*.gbr")))
    control = _review(gerbers, d356, kicad_version)
    if control.status != "MATCHED":
        raise ValueError(f"Native intact copper control did not match: {control.findings}")

    via_d356 = via_first / "board.d356"
    via_gerbers = tuple(sorted(via_first.glob("*.gbr")))
    via_control = _review(via_gerbers, via_d356, kicad_version)
    if via_control.status != "MATCHED":
        raise ValueError(f"Native plated-via control did not match: {via_control.findings}")

    zone_d356 = zone_first / "board.d356"
    zone_gerbers = tuple(sorted(zone_first.glob("*.gbr")))
    zone_control = _review(zone_gerbers, zone_d356, kicad_version)
    if zone_control.status != "MATCHED" or zone_control.region_count != 1:
        raise ValueError(f"Native solid-zone control did not match: {zone_control.findings}")

    thermal_zone_d356 = thermal_zone_first / "board.d356"
    thermal_zone_gerbers = tuple(sorted(thermal_zone_first.glob("*.gbr")))
    thermal_zone_review = _review(thermal_zone_gerbers, thermal_zone_d356, kicad_version)
    if thermal_zone_review.status != "REVIEW" or {
        finding.code for finding in thermal_zone_review.findings
    } != {"UNSUPPORTED_EVIDENCE"}:
        raise ValueError(
            "Native thermal-zone profile did not remain explicitly unsupported: "
            f"{thermal_zone_review.findings}"
        )

    zone_hole_d356 = zone_hole_first / "board.d356"
    zone_hole_gerbers = tuple(sorted(zone_hole_first.glob("*.gbr")))
    zone_hole_control = _review(zone_hole_gerbers, zone_hole_d356, kicad_version)
    if (
        zone_hole_control.status != "MATCHED"
        or zone_hole_control.terminal_count != 3
        or zone_hole_control.primitive_count != 3
        or zone_hole_control.region_count != 1
    ):
        raise ValueError(f"Native zone-hole control did not match: {zone_hole_control.findings}")

    fault_directory = scratch / "faults"
    fault_directory.mkdir()
    fcu = next((path for path in gerbers if "F_Cu" in path.name), None)
    if fcu is None:
        raise ValueError("Native copper output did not contain F.Cu")
    original = fcu.read_text(encoding="ascii")

    missing_pad_path = fault_directory / fcu.name
    missing_pad_text = original.replace("X5000000Y-5000000D03*\n%TD*%\n", "%TD*%\n", 1)
    if missing_pad_text == original:
        raise ValueError("Native F.Cu output no longer has the expected J1 pad flash")
    missing_pad_path.write_text(missing_pad_text, encoding="ascii")
    missing_pad = _review(_replace_gerber(gerbers, fcu, missing_pad_path), d356, kicad_version)
    _require_finding(missing_pad, "MISSING_TERMINAL_COPPER")

    open_path = fault_directory / f"open-{fcu.name}"
    open_text = original.replace("X5000000Y-10000000D02*\nX9000000Y-7500000D01*\n", "", 1)
    if open_text == original:
        raise ValueError("Native F.Cu output no longer has the expected J3 return stroke")
    open_path.write_text(open_text, encoding="ascii")
    open_fault = _review(_replace_gerber(gerbers, fcu, open_path), d356, kicad_version)
    _require_finding(open_fault, "OPEN_NET_COMPONENTS")

    bridge_path = fault_directory / f"bridge-{fcu.name}"
    bridge_text = original.replace(
        "%TD*%\nM02*\n",
        "%TD*%\n%TO.N,RETURN_A*%\nD11*\n"
        "X15000000Y-5000000D02*\nX11000000Y-7500000D01*\n%TD*%\nM02*\n",
        1,
    )
    if bridge_text == original:
        raise ValueError("Native F.Cu output no longer has the expected terminal sequence")
    bridge_path.write_text(bridge_text, encoding="ascii")
    bridge_fault = _review(_replace_gerber(gerbers, fcu, bridge_path), d356, kicad_version)
    _require_finding(bridge_fault, "CROSS_NET_COPPER_CONTACT")

    via_bcu = next((path for path in via_gerbers if "B_Cu" in path.name), None)
    if via_bcu is None:
        raise ValueError("Native plated-via output did not contain B.Cu")
    via_original = via_bcu.read_text(encoding="ascii")
    partial_via_path = fault_directory / f"partial-{via_bcu.name}"
    partial_via_text = via_original.replace("X10000000Y-5000000D03*\n%TD*%\n", "%TD*%\n", 1)
    if partial_via_text == via_original:
        raise ValueError("Native B.Cu output no longer has the expected via pad flash")
    partial_via_path.write_text(partial_via_text, encoding="ascii")
    partial_via_fault = _review(
        _replace_gerber(via_gerbers, via_bcu, partial_via_path), via_d356, kicad_version
    )
    _require_finding(partial_via_fault, "UNSUPPORTED_EVIDENCE")

    zone_fcu = next((path for path in zone_gerbers if "F_Cu" in path.name), None)
    if zone_fcu is None:
        raise ValueError("Native solid-zone output did not contain F.Cu")
    zone_original = zone_fcu.read_text(encoding="ascii")
    region_start = zone_original.index("G36*\n")
    region_end = zone_original.index("G37*\n", region_start) + len("G37*\n")
    zone_open_path = fault_directory / f"zone-open-{zone_fcu.name}"
    zone_open_path.write_text(
        zone_original[:region_start] + zone_original[region_end:], encoding="ascii"
    )
    zone_open_fault = _review(
        _replace_gerber(zone_gerbers, zone_fcu, zone_open_path), zone_d356, kicad_version
    )
    _require_finding(zone_open_fault, "OPEN_NET_COMPONENTS")

    zone_short_path = fault_directory / f"zone-short-{zone_fcu.name}"
    zone_short_text = zone_original.replace(
        "%TA.AperFunction,Conductor*%\n%TO.N,RETURN*%",
        "%TA.AperFunction,Conductor*%\n%TO.N,RETURN_B*%",
        1,
    )
    if zone_short_text == zone_original:
        raise ValueError("Native zone no longer has its expected net-attributed region")
    zone_short_path.write_text(zone_short_text, encoding="ascii")
    zone_short_fault = _review(
        _replace_gerber(zone_gerbers, zone_fcu, zone_short_path), zone_d356, kicad_version
    )
    _require_finding(zone_short_fault, "CROSS_NET_COPPER_CONTACT")

    zone_hole_fcu = next((path for path in zone_hole_gerbers if "F_Cu" in path.name), None)
    if zone_hole_fcu is None:
        raise ValueError("Native zone-hole output did not contain F.Cu")
    zone_hole_original = zone_hole_fcu.read_text(encoding="ascii")
    hole_region_start = zone_hole_original.index("G36*\n")
    hole_region_end = zone_hole_original.index("G37*\n", hole_region_start) + len("G37*\n")
    filled_hole_path = fault_directory / f"zone-hole-filled-{zone_hole_fcu.name}"
    filled_hole_region = (
        "G36*\nX0Y0D02*\nG01*\nX20000000Y0D01*\n"
        "X20000000Y-10000000D01*\nX0Y-10000000D01*\nX0Y0D01*\nG37*\n"
    )
    filled_hole_path.write_text(
        zone_hole_original[:hole_region_start]
        + filled_hole_region
        + zone_hole_original[hole_region_end:],
        encoding="ascii",
    )
    filled_hole_fault = _review(
        _replace_gerber(zone_hole_gerbers, zone_hole_fcu, filled_hole_path),
        zone_hole_d356,
        kicad_version,
    )
    _require_finding(filled_hole_fault, "CROSS_NET_COPPER_CONTACT")

    report = NativeFabricationCopperReceipt(
        schema_version="2",
        status="PASS",
        fixture=_FIXTURE_NAME,
        fixture_sha256=digest(inputs / "board.kicad_pcb"),
        via_fixture=_VIA_FIXTURE_NAME,
        via_fixture_sha256=digest(inputs / "via-board.kicad_pcb"),
        zone_fixture=_ZONE_FIXTURE_NAME,
        zone_fixture_sha256=digest(inputs / "zone-board.kicad_pcb"),
        thermal_zone_fixture=_THERMAL_ZONE_FIXTURE_NAME,
        thermal_zone_fixture_sha256=digest(inputs / "thermal-zone-board.kicad_pcb"),
        zone_hole_fixture=_ZONE_HOLE_FIXTURE_NAME,
        zone_hole_fixture_sha256=digest(inputs / "zone-hole-board.kicad_pcb"),
        kicad_version=kicad_version,
        image=pinned,
        native_artifacts_sha256=first_hashes,
        native_via_artifacts_sha256=via_hashes,
        native_zone_artifacts_sha256=zone_hashes,
        native_thermal_zone_artifacts_sha256=thermal_zone_hashes,
        native_zone_hole_artifacts_sha256=zone_hole_hashes,
        reference_d356_sha256=digest(d356),
        via_d356_sha256=digest(via_d356),
        zone_d356_sha256=digest(zone_d356),
        thermal_zone_d356_sha256=digest(thermal_zone_d356),
        zone_hole_d356_sha256=digest(zone_hole_d356),
        source_gerber_sha256={path.name: digest(path) for path in gerbers},
        mutated_gerber_sha256={
            "missing_pad": digest(missing_pad_path),
            "open": digest(open_path),
            "bridge": digest(bridge_path),
            "partial_via_span": digest(partial_via_path),
            "zone_open": digest(zone_open_path),
            "zone_short": digest(zone_short_path),
            "zone_hole_filled": digest(filled_hole_path),
        },
        faults_keep_reference_unchanged=True,
        repeatable=True,
        source_unchanged=(
            digest(inputs / "board.kicad_pcb") == _FIXTURE_SHA256
            and digest(inputs / "via-board.kicad_pcb") == _VIA_FIXTURE_SHA256
            and digest(inputs / "zone-board.kicad_pcb") == _ZONE_FIXTURE_SHA256
            and digest(inputs / "thermal-zone-board.kicad_pcb") == _THERMAL_ZONE_FIXTURE_SHA256
            and digest(inputs / "zone-hole-board.kicad_pcb") == _ZONE_HOLE_FIXTURE_SHA256
        ),
        control=control,
        via_control=via_control,
        zone_control=zone_control,
        thermal_zone_review=thermal_zone_review,
        zone_hole_control=zone_hole_control,
        missing_pad_fault=missing_pad,
        open_fault=open_fault,
        bridge_fault=bridge_fault,
        partial_via_fault=partial_via_fault,
        zone_open_fault=zone_open_fault,
        zone_short_fault=zone_short_fault,
        zone_hole_filled_fault=filled_hole_fault,
    )
    receipt = log.directory / "fabrication-copper-review.json"
    receipt.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log.event(
        "fabrication-copper-review/compare",
        "PASS",
        kicad_version=kicad_version,
        control=control.status,
        via_control=via_control.status,
        zone_control=zone_control.status,
        thermal_zone_review=thermal_zone_review.status,
        zone_hole_control=zone_hole_control.status,
        missing_pad=missing_pad.findings[0].code,
        open_fault=next(f.code for f in open_fault.findings if f.code == "OPEN_NET_COMPONENTS"),
        bridge_fault=next(
            f.code for f in bridge_fault.findings if f.code == "CROSS_NET_COPPER_CONTACT"
        ),
        partial_via_fault=next(
            f.code for f in partial_via_fault.findings if f.code == "UNSUPPORTED_EVIDENCE"
        ),
        zone_open_fault=next(
            f.code for f in zone_open_fault.findings if f.code == "OPEN_NET_COMPONENTS"
        ),
        zone_short_fault=next(
            f.code for f in zone_short_fault.findings if f.code == "CROSS_NET_COPPER_CONTACT"
        ),
        zone_hole_filled_fault=next(
            f.code for f in filled_hole_fault.findings if f.code == "CROSS_NET_COPPER_CONTACT"
        ),
        receipt=receipt.relative_to(root).as_posix(),
    )
    return receipt


def _review(gerbers: tuple[Path, ...], d356: Path, kicad_version: str) -> FabricationCopperReview:
    return review_fabrication_copper_connectivity(
        gerbers,
        d356,
        kicad_version=kicad_version,
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def _review_artifact_hashes(directory: Path) -> dict[str, str]:
    paths = (*directory.glob("*.gbr"), directory / "board.d356")
    if not (directory / "board.d356").is_file() or len(tuple(directory.glob("*.gbr"))) != 2:
        raise ValueError("Native copper lane needs two Gerbers and one IPC-D-356 file")
    return normalized_fabrication_artifact_hashes(paths)


def _replace_gerber(
    gerbers: tuple[Path, ...], original: Path, replacement: Path
) -> tuple[Path, ...]:
    return tuple(replacement if path == original else path for path in gerbers)


def _require_finding(report: FabricationCopperReview, code: str) -> None:
    if report.status != "REVIEW" or code not in {finding.code for finding in report.findings}:
        raise ValueError(f"Native copper fault did not report {code}: {report.findings}")
