"""Shared digest-pinned native PCB export fixtures for report tests."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.evidence import capture_source_state, digest, require_source_state_capture
from kicad_tooling.hwrepo.exports import verify_exports
from kicad_tooling.hwrepo.native_dependencies import prepare_native_dependencies
from kicad_tooling.hwrepo.native_dependency_models import NativeDependencyPreparationRequest
from kicad_tooling.hwrepo.part_catalog_models import PartRecord, PartsCatalog, PartStatus
from kicad_tooling.hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from kicad_tooling.hwrepo.pin_connectivity_models import PinConnectivityAnalysis
from kicad_tooling.hwrepo.project_configuration_sources import capture_project_configuration_by_id
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_contract_models import EvidenceFile
from kicad_tooling.hwrepo.release_native_runner import run_native
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from tests.pcb_export_lint_support import (
    FIXTURE_ROOT,
    commit_synthetic_checkout,
    declare_synthetic_release_settings,
    declare_synthetic_return_requirements,
    run_pcb_export_lint_cli,
    run_pcb_export_lint_mcp,
)
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

PROJECT_ID = "controller"
VERSION = "10.0.5"
IMAGE = PINNED_NATIVE_KICAD_IMAGES[VERSION]
PINNED_NATIVE_IMAGE_CASES = tuple(PINNED_NATIVE_KICAD_IMAGES.items())
SCHEMATIC_FIXTURE = (
    Path(__file__).parent / "fixtures/design_lint/component-voltage-ratings/power-control.kicad_sch"
)
PART_ID = "RES-SYNTHETIC-0603"
OPEN_RULE = "pcb.export_copper_open"
SHORT_RULE = "pcb.export_copper_short"
PLATED_RULE = "pcb.export_plated_span"
CONTACT_RULE = "pcb.export_contact_identity"
RETURN_RULE = "pcb.export_return_domain"


def _fixture_schematic() -> bytes:
    source = SCHEMATIC_FIXTURE.read_text(encoding="utf-8")
    return source.replace("synthetic-component-power-rating", PROJECT_ID).encode("utf-8")


def _install_training_part_catalog(root: Path) -> None:
    write_model(
        root / "catalog/parts.json",
        PartsCatalog(
            schema_version="1",
            parts=(
                PartRecord(
                    id=PART_ID,
                    revision="A",
                    description="Synthetic resistor for native export fixture",
                    part_class="resistor",
                    unit="each",
                    manufacturer="Synthetic Fixture",
                    mpn="SYNTH-0603-10K",
                    datasheet_url="https://example.invalid/synthetic-resistor",
                    lifecycle="fixture-only",
                    status=PartStatus.TRAINING,
                ),
            ),
        ),
    )


def direct_return_domain(
    domain_id: str,
    pads: tuple[str, ...],
    *,
    basis: str,
    net: str = "RETURN_A",
) -> PcbReturnDomainRequirement:
    return PcbReturnDomainRequirement(
        id=domain_id,
        basis=basis,
        topology="direct",
        endpoints=tuple(
            PcbReturnEndpointRequirement(
                pad=pad,
                net=net,
                footprint="Synthetic:ReturnContact",
            )
            for pad in pads
        ),
    )


def prepare_native_project(
    tmp_path: Path,
    domains: tuple[PcbReturnDomainRequirement, ...],
    *,
    pcb_source: bytes | None = None,
    gerber_layers: tuple[str, ...] = ("F.Cu", "B.Cu"),
    additional_rules: tuple[DesignLintRuleOverride, ...] = (),
    pin_relationships: PinConnectivityAnalysis | None = None,
    kicad_version: str = VERSION,
    image: str = IMAGE,
) -> tuple[Path, ElectricalAnalysisContract, ReleaseExportSettings]:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=OPEN_RULE,
                mode="review",
                reason="Synthetic native export fault/control regression",
            ),
            DesignLintRuleOverride(
                rule_id=SHORT_RULE,
                mode="review",
                reason="Synthetic native cross-net bridge fault/control regression",
            ),
            DesignLintRuleOverride(
                rule_id=PLATED_RULE,
                mode="review",
                reason="Synthetic native plated-span fault/control regression",
            ),
            DesignLintRuleOverride(
                rule_id=CONTACT_RULE,
                mode="review",
                reason="Synthetic native contact-identity fault/control regression",
            ),
            DesignLintRuleOverride(
                rule_id=RETURN_RULE,
                mode="review",
                reason="Synthetic project-authored return-domain fault/control regression",
            ),
            *additional_rules,
        )
    )
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        kicad_version=kicad_version,
        image=image,
        schematic_source=_fixture_schematic(),
        pcb_source=(
            pcb_source
            if pcb_source is not None
            else (FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes()
        ),
    )
    (root / ".gitignore").write_text("build/\n*.kicad_prl\n", encoding="utf-8")
    _install_training_part_catalog(root)
    settings = declare_synthetic_release_settings(root, gerber_layers=gerber_layers)
    requirements = declare_synthetic_return_requirements(root, domains)
    if pin_relationships is not None:
        requirements = requirements.model_copy(update={"pin_connectivity": pin_relationships})
        write_model(root / "projects/controller/tests/electrical.json", requirements)
    commit_synthetic_checkout(root)
    return root, requirements, settings


def inspect_both_surfaces(
    tmp_path: Path,
    root: Path,
    export_receipt: str,
    electrical_receipt: str,
) -> tuple[int, PcbGerberX2ReviewReport, PcbGerberX2ReviewReport]:
    cli_code, cli = run_pcb_export_lint_cli(
        tmp_path,
        root,
        export_receipt,
        electrical_receipt,
    )
    mcp = run_pcb_export_lint_mcp(root, export_receipt, electrical_receipt)
    return cli_code, cli, mcp


def capture_native_release_export(
    root: Path,
    *,
    image: str = IMAGE,
) -> tuple[Path, ReleaseExportReport]:
    sources = capture_project_configuration_by_id(root, PROJECT_ID)
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic native release export requires committed source",
    )
    if not source.clean or source.commit is None:
        raise ValueError("Synthetic native release export requires a clean commit")
    dependencies = Path("build/release-deps/pcb-export-lint-native")
    prepare_native_dependencies(
        NativeDependencyPreparationRequest(root=root, image=image, output=dependencies)
    )
    output = root / "build/exports/pcb-export-lint-native/files"
    run_native(
        root,
        sources.project,
        output,
        cli=None,
        dependencies=dependencies,
        export_only=True,
        project_configuration_sources=sources,
        expected_source_commit=source.commit,
    )
    receipt = output / "exports.json"
    report = read_model(receipt, ReleaseExportReport)
    verified = verify_exports(
        root,
        EvidenceFile(path=receipt.relative_to(root).as_posix(), sha256=digest(receipt)),
        source,
        PROJECT_ID,
        sources.project.config,
        project_configuration_sources=sources,
    )
    if report != verified:
        raise AssertionError("Native release export changed during host verification")
    return receipt, report


def replace_copied_release_artifact(
    export_receipt: Path,
    artifact_path: str,
    fault_fixture: Path,
) -> Path:
    """Replace one copied release artifact and update its retained digest."""
    report = read_model(export_receipt, ReleaseExportReport)
    gerber = export_receipt.parent / artifact_path
    if artifact_path not in report.artifacts_sha256 or not gerber.is_file():
        raise AssertionError(f"Native export receipt does not contain {artifact_path}")
    gerber.write_bytes(fault_fixture.read_bytes())
    refresh_release_artifact_hash(export_receipt, artifact_path)
    return gerber


def refresh_release_artifact_hash(export_receipt: Path, artifact_path: str) -> Path:
    """Bind one deliberately mutated copied artifact to its new digest."""
    report = read_model(export_receipt, ReleaseExportReport)
    artifact = export_receipt.parent / artifact_path
    if artifact_path not in report.artifacts_sha256 or not artifact.is_file():
        raise AssertionError(f"Native export receipt does not contain {artifact_path}")
    artifact_hashes = dict(report.artifacts_sha256)
    artifact_hashes[artifact_path] = digest(artifact)
    write_model(export_receipt, report.model_copy(update={"artifacts_sha256": artifact_hashes}))
    return artifact
