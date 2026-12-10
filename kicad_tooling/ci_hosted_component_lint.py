"""Shared exact-version native acceptance for component design-lint fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

from .ci_hosted_component_lint_models import (
    ComponentLintErcRunEvidence,
    ComponentLintFixtureCase,
    ComponentLintFixtureEvidence,
    ComponentLintFixtureLaneResult,
    ComponentLintFixtureRunEvidence,
)
from .ci_hosted_native_fixture_models import (
    FixtureSourceEvidence,
    NativeNetlistRunEvidence,
    NativeRun,
    NativeRunPair,
)
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.contracts import read_kicad_erc_report, write_model
from .hwrepo.design_lint import evaluate
from .hwrepo.design_lint_policy_models import DesignLintPolicy
from .hwrepo.design_lint_report_models import DesignLintFinding, DesignLintReport
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.native_erc_report import KiCadErcReport
from .hwrepo.native_report_parsing import read_netlist


def _normalized_erc_digest(report: KiCadErcReport) -> str:
    violations: list[
        tuple[
            str,
            str,
            str | None,
            tuple[tuple[str | None, int | float | None, int | float | None], ...],
        ]
    ] = []
    for item in report.violations:
        details = tuple(
            sorted(
                ((detail.description, detail.x, detail.y) for detail in item.items),
                key=lambda detail: json.dumps(
                    detail,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ),
            )
        )
        violations.append((item.type, item.severity, item.description, details))
    violations.sort(
        key=lambda violation: json.dumps(
            violation,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    )
    payload = json.dumps(
        {"kicad_version": report.kicad_version, "violations": violations},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _repeatable_findings(report: DesignLintReport) -> tuple[DesignLintFinding, ...]:
    """Compare rule output independently of source-bound export digests."""
    normalized: list[DesignLintFinding] = []
    for finding in report.findings:
        evidence = dict(finding.evidence)
        if "netlist_sha256" in evidence:
            evidence["netlist_sha256"] = ("<source-bound-netlist>",)
        normalized.append(
            finding.model_copy(
                update={
                    "fingerprint": "<source-bound-fingerprint>",
                    "evidence": evidence,
                }
            )
        )
    return tuple(normalized)


def component_lint_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
    fixture_prefix: str,
    project_id_prefix: str,
    rule_id: str,
    cases: tuple[ComponentLintFixtureCase, ...],
    policy: DesignLintPolicy | None = None,
) -> ComponentLintFixtureLaneResult:
    """Return each report together with source and repeatable native evidence."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image or config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError("Component lint fixtures require pinned KiCad 10.0.0/10.0.5 images")
    case_ids = tuple(case.case_id for case in cases)
    if not case_ids or len(set(case_ids)) != len(case_ids):
        raise ValueError("Every native design-lint fixture requires a distinct case ID")

    fixture_root = (tooling_checkout_root() / "tests/fixtures/design_lint").resolve()
    sources: list[tuple[ComponentLintFixtureCase, FixtureSourceEvidence]] = []
    for case in cases:
        source_path = fixture_root.joinpath(*case.fixture_path.parts).resolve(strict=True)
        try:
            source_path.relative_to(fixture_root)
        except ValueError as error:
            raise ValueError("Component lint fixture resolves outside the fixture root") from error
        if not source_path.is_file():
            raise ValueError(f"Component lint fixture is not a regular file: {case.fixture_path}")
        sources.append(
            (
                case,
                FixtureSourceEvidence(
                    path=source_path,
                    sha256=digest(source_path),
                ),
            )
        )

    scratch = Path(tempfile.mkdtemp(prefix=f"{fixture_prefix}-", dir=log.directory.resolve()))
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")

    source_lines = [
        'mkdir -p "$HOME"\n',
        'actual="$(kicad-cli version)"\n',
        'printf "kicad_version=%s\\n" "$actual"\n',
        f'test "$actual" = "{config.kicad_version}"\n',
    ]
    for case in cases:
        relative = case.fixture_path.as_posix()
        source_lines.append(f"printf 'exporting_fixture=%s\\n' {shlex.quote(relative)}\n")
        for run in ("first", "repeat"):
            netlist_output = shlex.quote(f"/output/{case.case_id}.{run}.netlist.xml")
            erc_output = shlex.quote(f"/output/{case.case_id}.{run}.erc.json")
            fixture_source = shlex.quote(f"/fixtures/{relative}")
            source_lines.extend(
                (
                    (
                        "kicad-cli sch export netlist --format kicadxml --output "
                        f"{netlist_output} {fixture_source}\n"
                    ),
                    (
                        "kicad-cli sch erc --format json --severity-all --output "
                        f"{erc_output} {fixture_source}\n"
                    ),
                )
            )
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
        f"HOME=/tmp/kicad-{fixture_prefix}",
        "-v",
        f"{fixture_root}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned_image(config.image),
        "-ec",
        "".join(source_lines),
    )
    log.event(
        f"{fixture_prefix}/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=config.image,
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    receipt_sha256 = digest(receipt)
    if command.returncode != 0 or command.error is not None:
        raise ValueError(f"Native component lint export failed: {command.stderr or command.error}")
    for case, source in sources:
        if digest(source.path) != source.sha256:
            raise ValueError(f"Component lint fixture source changed during export: {case.case_id}")
    log.event(
        f"{fixture_prefix}/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=config.image,
        source_hashes=",".join(f"{case.case_id}:{source.sha256}" for case, source in sources),
        command_receipt=receipt.relative_to(root).as_posix(),
        command_receipt_sha256=receipt_sha256,
    )

    selected_policy = policy if policy is not None else DesignLintPolicy()
    fixture_evidence: list[ComponentLintFixtureEvidence] = []
    for case, source in sources:

        def read_run(
            run: NativeRun,
            fixture_case: ComponentLintFixtureCase = case,
        ) -> ComponentLintFixtureRunEvidence:
            netlist_path = output / f"{fixture_case.case_id}.{run}.netlist.xml"
            erc_path = output / f"{fixture_case.case_id}.{run}.erc.json"
            observed = read_netlist(netlist_path)
            netlist = NativeNetlistRunEvidence.from_contract(
                observed,
                netlist_sha256=digest(netlist_path),
            )
            erc = read_kicad_erc_report(erc_path)
            if erc.kicad_version != config.kicad_version:
                raise ValueError("Component lint ERC report differs from selected KiCad version")
            errors = tuple(sorted(item.type for item in erc.violations if item.severity == "error"))
            erc_evidence = ComponentLintErcRunEvidence(
                report=erc,
                normalized_sha256=_normalized_erc_digest(erc),
                error_types=errors,
            )
            if errors:
                raise ValueError(f"Native component lint fixture has ERC errors: {errors}")
            project_id = f"{project_id_prefix}-{fixture_case.case_id}"
            lint_report = evaluate(
                project_id,
                ContractCoachReport(
                    status="READY_FOR_REVIEW",
                    project_id=project_id,
                    observed=observed,
                    netlist_sha256=netlist.netlist_sha256,
                ),
                selected_policy,
            )
            return ComponentLintFixtureRunEvidence(
                netlist=netlist,
                erc_report=erc_evidence,
                lint_report=lint_report,
            )

        first = read_run("first")
        repeat = read_run("repeat")
        if first.netlist.normalized_sha256 != repeat.netlist.normalized_sha256:
            raise ValueError(
                f"Native component lint {case.case_id} netlist differs after normalization"
            )
        if first.erc_report.normalized_sha256 != repeat.erc_report.normalized_sha256:
            raise ValueError(
                f"Native component lint {case.case_id} ERC differs after normalization"
            )
        if first.lint_report.status != repeat.lint_report.status or _repeatable_findings(
            first.lint_report
        ) != _repeatable_findings(repeat.lint_report):
            raise ValueError(
                f"Native component lint {case.case_id} finding differs between repeats"
            )
        findings = tuple(item for item in first.lint_report.findings if item.rule_id == rule_id)
        if tuple(item.subject for item in findings) != case.expected_subjects:
            raise ValueError(
                f"Native component lint {case.case_id} target findings differ from expectation"
            )
        log.event(
            f"{fixture_prefix}/{case.case_id}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=config.image,
            source_sha256=source.sha256,
            normalized_netlist_sha256=first.netlist.normalized_sha256,
            repeat_normalized_netlist_sha256=repeat.netlist.normalized_sha256,
            normalized_erc_sha256=first.erc_report.normalized_sha256,
            repeat_normalized_erc_sha256=repeat.erc_report.normalized_sha256,
            rule_findings="; ".join(item.subject for item in findings) if findings else "none",
            erc_errors="none",
            repeatable="true",
        )
        fixture_evidence.append(
            ComponentLintFixtureEvidence(
                case=case,
                source=source,
                runs=NativeRunPair(first=first, repeat=repeat),
            )
        )
    for item in fixture_evidence:
        if digest(item.source.path) != item.source.sha256:
            raise ValueError(
                f"Component lint fixture source changed during review: {item.case.case_id}"
            )
    if digest(receipt) != receipt_sha256:
        raise ValueError("Component lint command receipt changed during fixture review")
    return ComponentLintFixtureLaneResult(
        project=project,
        kicad_version=config.kicad_version,
        image=config.image,
        command_receipt=receipt.resolve(),
        command_receipt_sha256=receipt_sha256,
        fixtures=tuple(fixture_evidence),
    )
