"""Run one project's fail-closed native KiCad validation operation."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.project_models import (
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
)

from .contracts import repo_path, write_model
from .evidence import capture_source_state
from .evidence import digest as file_digest
from .kicad_compatibility import require_cli_profile
from .native_command import execute, svg_files, write_native_bom
from .native_netlist_evidence import capture_native_netlist_observation
from .native_netlist_evidence_models import NativeNetlistCapture
from .native_project_validation_commands import (
    ValidationContract,
    build_native_project_commands,
)
from .native_project_validation_models import (
    CheckEvidence,
    NativeProjectValidationRequest,
    ValidationSummary,
)
from .native_report_parsing import check_netlist_contract, check_report
from .native_toolchain import cli_executable
from .pcb_dru_compilation import run_pcb_dru_compilation_probe
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_by_manifest,
)
from .project_source_hashes import hash_project_sources
from .source_state_models import (
    SourceHashInventory,
    SourceState,
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
    SourceStateCaptureResult,
)


def _require_validation_source(capture: SourceStateCaptureResult) -> SourceState:
    source = capture.source
    if source is None:
        raise ValueError(
            "Native project validation source capture failed: "
            f"{capture.failure or capture.status.value}"
        )
    return source


def _repository_source_capture_check(
    before: SourceStateCaptureResult,
    after: SourceStateCaptureResult,
) -> tuple[SourceStateCaptureComparison, CheckEvidence]:
    comparison = SourceStateCaptureComparison.from_results(before, after)
    if comparison.status == SourceStateCaptureComparisonStatus.CHANGED:
        error = "Repository source changed during native validation"
    elif comparison.status == SourceStateCaptureComparisonStatus.STABLE:
        error = None
    else:
        error = (
            comparison.before.failure
            or comparison.after.failure
            or "Repository source capture could not be compared"
        )
    check = CheckEvidence(
        status=(
            "PASS" if comparison.status == SourceStateCaptureComparisonStatus.STABLE else "FAIL"
        ),
        error=error,
    )
    return comparison, check


def validate_project(
    root: Path,
    request: NativeProjectValidationRequest,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> ValidationSummary:
    """Run a typed, fail-closed KiCad check for one declared configuration."""
    output = request.output
    cli = request.cli
    config_path = request.config_path
    output.mkdir(parents=True, exist_ok=False)
    root = root.resolve()
    source_before_capture = capture_source_state(root)
    source_before = source_before_capture.source
    checks: dict[str, CheckEvidence] = {}
    before: SourceHashInventory = {}
    source_roots: tuple[str, ...] = ("projects",)
    config: ProjectConfig | None = None
    configuration_sources: ProjectConfigurationSources | None = None
    profile: Literal["training", "development", "production"] | None = None
    not_for_manufacture: bool | None = None
    drc_rules_required = False
    netlist_capture: NativeNetlistCapture | None = None
    selected_config = root / (
        Path("examples/projects/controller/project.json") if config_path is None else config_path
    )
    try:
        source_before = _require_validation_source(source_before_capture)
        if root not in selected_config.resolve().parents:
            raise ValueError("Configuration path must remain inside the repository root")
        if project_configuration_sources is None:
            configuration_sources = capture_project_configuration_by_manifest(root, selected_config)
        else:
            selected_path = selected_config.resolve().relative_to(root).as_posix()
            if selected_path != project_configuration_sources.entry.source.path:
                raise ValueError(
                    "Native validation path differs from the captured project manifest"
                )
            configuration_sources = project_configuration_sources
            configuration_sources.require_current(root, label="Native validation configuration")
        config = configuration_sources.config
        project_configuration_selection = ProjectConfigurationSelection.from_project(
            configuration_sources
        )
        checks["project_configuration_sources"] = CheckEvidence(
            status="PASS",
            files=tuple(configuration_sources.source_hashes),
            source_hashes=configuration_sources.source_hashes,
        )
        validation_contract: ValidationContract = config.validation
        from .governance_lint import lint
        from .product import check as check_product
        from .product import (
            check_harness_interface_contract,
            check_system_wiring_contract,
        )
        from .product_netlist_identity import check_project_netlist_capture
        from .repository import check_repository

        governance = lint(
            root,
            [config.project_id],
            project_configuration_selection=project_configuration_selection,
        )
        repository = check_repository(
            root,
            (config.project_id,),
            project_configuration_selection=project_configuration_selection,
        )
        product_policy = check_product(
            root,
            selected_project_ids=(config.project_id,),
            project_configuration_selection=project_configuration_selection,
        )
        checks["governance"] = CheckEvidence(
            status=governance.status,
            error="; ".join(governance.issues) if governance.issues else None,
        )
        checks["repository"] = CheckEvidence(
            status=repository.status,
            error="; ".join(repository.issues) if repository.issues else None,
        )
        checks["product_policy"] = CheckEvidence(
            status=product_policy.status,
            error=(
                "; ".join(f"{issue.code}: {issue.message}" for issue in product_policy.issues)
                if product_policy.issues
                else None
            ),
        )
        if (
            governance.status != "PASS"
            or repository.status != "PASS"
            or product_policy.status != "PASS"
        ):
            raise ValueError(
                f"Repository preflight failed: {governance.issues}; {repository.issues}; {product_policy.issues}"
            )
        declared_toolchain = configuration_sources.toolchain
        require_cli_profile(declared_toolchain)
        if (
            config.kicad_version != declared_toolchain.kicad_version
            or config.image != declared_toolchain.image
        ):
            raise ValueError(
                f"Configuration toolchain must match declared toolchain {config.toolchain_id}"
            )
        profile = config.assurance_profile
        not_for_manufacture = config.not_for_manufacture
        source_roots = config.source_roots
        before = hash_project_sources(root, source_roots)
        if set(before) != set(config.required_inputs):
            raise ValueError(
                f"Input inventory differs; missing={set(config.required_inputs) - set(before)}, "
                f"extra={set(before) - set(config.required_inputs)}"
            )
        checks["source_scope"] = CheckEvidence(
            status="PASS",
            source_hashes=before,
        )
        executable = cli_executable(cli)
        if executable is None:
            raise ValueError("KiCad executable is missing")
        version = execute((executable, "version"), root, output, "version")
        actual = version.stdout.strip()
        if version.returncode != 0 or actual != config.kicad_version:
            raise ValueError(f"Expected KiCad {config.kicad_version}; observed {actual!r}")
        checks["toolchain"] = CheckEvidence(
            status="PASS",
            observed_version=actual,
            image=config.image,
        )
        base = repo_path(root, config.project)
        commands = build_native_project_commands(base, output, config, validation_contract)
        if config.kind is ProjectKind.SYSTEM_WIRING:
            check_system_wiring_contract(
                root,
                config,
                project_configuration_selection=project_configuration_selection,
            )
            checks["system_contract"] = CheckEvidence(status="PASS")
        elif config.kind is ProjectKind.HARNESS_INTERFACE:
            check_harness_interface_contract(
                root,
                config,
                project_configuration_selection=project_configuration_selection,
            )
            checks["harness_contract"] = CheckEvidence(status="PASS")
        for name, arguments in commands.items():
            command = execute((executable, *arguments), root, output, name)
            evidence = CheckEvidence(status="FAIL", returncode=command.returncode)
            try:
                if command.returncode != 0 and not (
                    name in {"erc", "drc"} and command.returncode == 5
                ):
                    raise ValueError(f"KiCad command failed with {command.returncode}")
                if name in {"erc", "drc"}:
                    kind: Literal["erc", "drc"] = "erc" if name == "erc" else "drc"
                    # KiCad uses exit 5 for findings. Retain their count and report
                    # identity even when the gate correctly rejects the design.
                    findings = check_report(output / f"{name}.json", kind, config)
                    evidence = evidence.model_copy(update={"findings": findings})
                    ignored = (
                        config.validation.expected_ignored_checks.erc
                        if kind == "erc"
                        else config.validation.expected_ignored_checks.drc
                    )
                    evidence = evidence.model_copy(
                        update={
                            "findings": findings,
                            "expected_ignored_checks": ignored,
                        }
                    )
                    if findings:
                        raise ValueError(f"{findings} findings, including exclusions")
                    if command.returncode != 0:
                        raise ValueError(f"KiCad command failed with {command.returncode}")
                elif name == "netlist":
                    validation = validation_contract
                    if not isinstance(
                        validation,
                        (
                            PcbValidationContract,
                            SchematicValidationContract,
                        ),
                    ):
                        raise ValueError("Netlist check requires an electrical component contract")
                    netlist_observation = capture_native_netlist_observation(output / "netlist.xml")
                    netlist_capture = netlist_observation.capture
                    observed_netlist = netlist_observation.netlist
                    check_netlist_contract(observed_netlist, validation)
                    if config.electrical is not None:
                        from .electrical import grounding_checks, load_analysis

                        electrical = load_analysis(root, config)
                        if electrical is not None:
                            ground = grounding_checks(electrical.grounding, observed_netlist)
                            failures = [
                                row.detail
                                for row in ground
                                if row.status not in {"PASS", "NOT_APPLICABLE"}
                            ]
                            checks["grounding"] = CheckEvidence(
                                status="FAIL" if failures else "PASS",
                                error="; ".join(failures) if failures else None,
                            )
                    identity = check_project_netlist_capture(
                        root,
                        config.project_id,
                        netlist_capture,
                        project_configuration_selection=project_configuration_selection,
                    )
                    disposition = (
                        "NOT FOR MANUFACTURE"
                        if config.not_for_manufacture
                        else "ENGINEERING — RELEASE REVIEW REQUIRED"
                    )
                    write_native_bom(output / "bom.csv", validation.components, disposition)
                    evidence = evidence.model_copy(update={"identity_status": identity.status})
                else:
                    evidence = evidence.model_copy(
                        update={
                            "files": tuple(
                                path.relative_to(output).as_posix()
                                for path in svg_files(output, name)
                            )
                        }
                    )
                checks[name] = evidence.model_copy(update={"status": "PASS"})
            except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as exc:
                checks[name] = evidence.model_copy(update={"error": str(exc)})
        if config.kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
            rules_path = base.with_suffix(".kicad_dru")
            if rules_path.is_file():
                drc_rules_required = True
                try:
                    report = run_pcb_dru_compilation_probe(
                        rules_path=rules_path,
                        project_path=base.with_suffix(".kicad_pro"),
                        repository_root=root,
                        output=output,
                        cli=executable,
                        expected_kicad_version=config.kicad_version,
                        image=config.image,
                        execute=execute,
                    )
                    source_hashes = {report.rules_path: report.rules_sha256}
                    if report.project_path is not None and report.project_sha256 is not None:
                        source_hashes[report.project_path] = report.project_sha256
                    checks["drc_rule_compilation"] = CheckEvidence(
                        status=report.status,
                        returncode=report.native_returncode,
                        error=report.issue,
                        findings=report.sentinel_matches,
                        files=(
                            "drc-rule-compilation.json",
                            "drc-rule-compilation/probe-drc.json",
                            "drc-rule-compilation/native-command.command.json",
                        ),
                        source_hashes=source_hashes,
                        observed_version=report.observed_kicad_version,
                        image=report.image,
                    )
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    checks["drc_rule_compilation"] = CheckEvidence(
                        status="FAIL",
                        error=str(exc),
                    )
    except (OSError, ValueError) as exc:
        checks["preflight"] = CheckEvidence(status="FAIL", error=str(exc))

    source_capture, source_capture_check = _repository_source_capture_check(
        source_before_capture,
        capture_source_state(root),
    )
    checks["repository_source_capture"] = source_capture_check

    try:
        after = hash_project_sources(root, source_roots)
        checks["source_unchanged"] = CheckEvidence(
            status="PASS" if before == after else "FAIL",
            source_hashes=after,
        )
    except (OSError, ValueError) as exc:
        checks["source_unchanged"] = CheckEvidence(status="FAIL", error=str(exc))

    if configuration_sources is None:
        checks["project_configuration_sources"] = CheckEvidence(
            status="FAIL",
            error="Project configuration sources were not captured",
        )
    else:
        try:
            configuration_sources.require_current(root)
            checks["project_configuration_sources"] = CheckEvidence(
                status="PASS",
                files=tuple(configuration_sources.source_hashes),
                source_hashes=configuration_sources.source_hashes,
            )
        except (OSError, ValueError) as exc:
            checks["project_configuration_sources"] = CheckEvidence(
                status="FAIL",
                error=str(exc),
                files=tuple(configuration_sources.source_hashes),
                source_hashes=configuration_sources.source_hashes,
            )

    required = {
        "source_scope",
        "toolchain",
        "source_unchanged",
        "repository_source_capture",
        "project_configuration_sources",
    }
    if config is not None and config.kind is ProjectKind.PCB:
        required.update({"erc", "schematic_svg", "drc", "netlist", "pcb_svg"})
    elif config is not None and config.kind is ProjectKind.PCB_ONLY:
        required.update({"drc", "pcb_svg"})
    else:
        required.update({"erc", "schematic_svg"})
        if config is not None and config.kind is ProjectKind.SYSTEM_WIRING:
            required.add("system_contract")
        elif config is not None and config.kind is ProjectKind.HARNESS_INTERFACE:
            required.add("harness_contract")
    if drc_rules_required:
        required.add("drc_rule_compilation")
    if config is not None and config.electrical is not None:
        required.add("grounding")
    if config is not None:
        final_validation: ValidationContract = config.validation
        if (
            config.kind in {ProjectKind.PCB, ProjectKind.SCHEMATIC}
            or config.electrical is not None
            or config.component_identity.required
            or (
                isinstance(final_validation, SchematicValidationContract)
                and final_validation.components
            )
        ):
            required.add("netlist")
    artifact_hashes = {
        path.relative_to(output).as_posix(): file_digest(path)
        for path in sorted(output.rglob("*"))
        if path.is_file()
    }
    if (
        netlist_capture is not None
        and artifact_hashes.get("netlist.xml") != netlist_capture.sha256
        and "netlist" in checks
    ):
        checks["netlist"] = checks["netlist"].model_copy(
            update={
                "status": "FAIL",
                "error": "Native netlist artifact changed after its source-bound checks",
                "identity_status": None,
            }
        )
    status = (
        "PASS"
        if required.issubset(checks)
        and all(evidence.status == "PASS" for evidence in checks.values())
        else "FAIL"
    )
    summary = ValidationSummary(
        schema_version="2" if configuration_sources is not None else "1",
        timestamp_utc=datetime.now(UTC).isoformat(),
        checked_commit=(
            source_before.commit or "LOCAL_UNBOUND"
            if source_before is not None
            else f"SOURCE_CAPTURE_{source_before_capture.status.value}"
        ),
        source=(
            None
            if source_before is None
            else source_before.model_copy(
                update={
                    "clean": source_before.clean
                    and source_capture.status == SourceStateCaptureComparisonStatus.STABLE,
                }
            )
        ),
        source_capture=source_capture,
        project_id=None if config is None else config.project_id,
        pr_head_commit=os.environ.get("PR_HEAD_SHA"),
        assurance_profile=profile,
        not_for_manufacture=not_for_manufacture,
        project_kind=None if config is None else config.kind,
        toolchains_catalog_source=(
            None
            if configuration_sources is None
            else configuration_sources.toolchains_catalog_source
        ),
        project_configuration_identity=(
            None if configuration_sources is None else configuration_sources.identity
        ),
        checks=checks,
        status=status,
        artifacts_sha256=artifact_hashes,
    )
    write_model(output / "summary.json", summary)
    return summary
