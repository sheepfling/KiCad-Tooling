"""Join the public Alphus rule catalog to KiCad Tooling's configured gate policy."""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

from pydantic import ValidationError

from .quality_gate_catalog_models import (
    AlphusCatalogResponse,
    CiEnforcement,
    ConsumerPolicy,
    ConsumerRollout,
    GateProfileAssignment,
    QualityGateCatalog,
    QualityGateCatalogSources,
    QualityGateEntry,
    QualityGateInputs,
)


class QualityGateCatalogError(ValueError):
    """Raised when public catalog or consumer policy inputs cannot be joined safely."""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise QualityGateCatalogError(f"cannot read {path}: {exc}") from exc


def _validated_inputs(path: Path) -> tuple[QualityGateInputs, bytes]:
    raw = _read_bytes(path)
    try:
        document = tomllib.loads(raw.decode("utf-8"))
        inputs = QualityGateInputs.model_validate(
            {"files": document["files"], "orchestration": document["orchestration"]},
            strict=False,
        )
    except (KeyError, UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as exc:
        raise QualityGateCatalogError(f"invalid quality-gates.toml inputs: {exc}") from exc
    return inputs, raw


def _run_public_catalog(root: Path, config_path: Path) -> bytes:
    command = [
        sys.executable,
        "-I",
        "-m",
        "alphus",
        "--root",
        str(root),
        "--config",
        str(config_path),
        "--catalog",
        "--json",
    ]
    try:
        result = subprocess.run(command, cwd=root, capture_output=True, check=False)
    except OSError as exc:
        raise QualityGateCatalogError(f"could not start Alphus catalog command: {exc}") from exc
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise QualityGateCatalogError(
            f"Alphus catalog command failed with exit code {result.returncode}: {stderr}"
        )
    return result.stdout


def _profile_assignments(
    inputs: QualityGateInputs, policy: ConsumerPolicy
) -> dict[str, tuple[GateProfileAssignment, ...]]:
    steps_by_name = {step.name: step for step in inputs.orchestration.steps}
    if len(steps_by_name) != len(inputs.orchestration.steps):
        raise QualityGateCatalogError("quality-gates.toml contains duplicate step names")
    profiles_by_name = {profile.name: profile for profile in inputs.orchestration.profiles}
    policies_by_name = {profile.name: profile for profile in policy.profiles}
    if len(profiles_by_name) != len(inputs.orchestration.profiles):
        raise QualityGateCatalogError("quality-gates.toml contains duplicate profile names")
    if len(policies_by_name) != len(policy.profiles):
        raise QualityGateCatalogError("quality-gate-consumer.toml contains duplicate profile names")
    if set(profiles_by_name) != set(policies_by_name):
        missing = sorted(set(profiles_by_name) - set(policies_by_name))
        stale = sorted(set(policies_by_name) - set(profiles_by_name))
        raise QualityGateCatalogError(
            f"consumer profile policy drift; missing={missing}, stale={stale}"
        )

    result: dict[str, list[GateProfileAssignment]] = defaultdict(list)
    for name, profile in profiles_by_name.items():
        for step_name in profile.steps:
            step = steps_by_name.get(step_name)
            if step is None:
                raise QualityGateCatalogError(
                    f"profile {name!r} references unknown step {step_name!r}"
                )
            result[step.rule].append(
                GateProfileAssignment(
                    profile=name,
                    rollout=step.rollout or "not_specified",
                    ci_enforcement=policies_by_name[name].ci_enforcement,
                )
            )
    return {
        selector: tuple(sorted(rows, key=lambda row: row.profile))
        for selector, rows in result.items()
    }


def load_quality_gate_catalog(root: Path) -> QualityGateCatalog:
    """Capture the public Alphus catalog and join it to typed local policy."""

    repository = root.resolve()
    config_path = repository / "quality-gates.toml"
    policy_path = repository / "quality-gate-consumer.toml"
    ci_path = repository / "scripts" / "ci.py"
    inputs, config_bytes = _validated_inputs(config_path)
    policy_bytes = _read_bytes(policy_path)
    ci_bytes = _read_bytes(ci_path)
    try:
        consumer_policy = ConsumerPolicy.model_validate(
            tomllib.loads(policy_bytes.decode("utf-8")), strict=False
        )
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as exc:
        raise QualityGateCatalogError(f"invalid quality-gate-consumer.toml: {exc}") from exc

    catalog_bytes = _run_public_catalog(repository, config_path)
    try:
        public_catalog = AlphusCatalogResponse.model_validate_json(catalog_bytes)
    except ValidationError as exc:
        raise QualityGateCatalogError(
            f"Alphus returned an unsupported public catalog: {exc}"
        ) from exc
    rules_by_selector = {rule.selector: rule for rule in public_catalog.rules}
    if len(rules_by_selector) != len(public_catalog.rules):
        raise QualityGateCatalogError("Alphus public catalog contains duplicate selectors")

    assignments = _profile_assignments(inputs, consumer_policy)
    missing = sorted(set(assignments) - set(rules_by_selector))
    if missing:
        raise QualityGateCatalogError(
            f"configured selectors are absent from the public catalog: {missing}"
        )

    entries = tuple(
        QualityGateEntry(
            selector=rule.selector,
            summary=rule.summary,
            applies_to=rule.applies_to,
            domains_advisory=rule.domains,
            plugin=rule.plugin,
            policy_section=rule.policy_section,
            output_shape=rule.output_shape,
            requires_files=rule.requires_files,
            profile_assignments=assignments.get(rule.selector, ()),
        )
        for rule in sorted(public_catalog.rules, key=lambda item: item.selector)
    )
    configured_count = sum(bool(entry.profile_assignments) for entry in entries)
    sources = QualityGateCatalogSources(
        repository_root=str(repository),
        quality_gates_path="quality-gates.toml",
        quality_gates_sha256=_digest(config_bytes),
        consumer_policy_path="quality-gate-consumer.toml",
        consumer_policy_sha256=_digest(policy_bytes),
        ci_entrypoint_path="scripts/ci.py",
        ci_entrypoint_sha256=_digest(ci_bytes),
        alphus_catalog_sha256=_digest(catalog_bytes),
    )
    return QualityGateCatalog(
        schema_version=1,
        morphology_status="not_exposed_by_public_catalog",
        domain_tags_are_advisory=public_catalog.domain_tags_are_advisory,
        sources=sources,
        file_scope=inputs.files,
        total_gate_count=len(entries),
        configured_gate_count=configured_count,
        selected_gate_count=len(entries),
        gates=entries,
    )


def filter_quality_gates(
    catalog: QualityGateCatalog,
    *,
    selector: str | None = None,
    applies_to: str | None = None,
    domain: str | None = None,
    plugin: str | None = None,
    policy_section: str | None = None,
    profile: str | None = None,
    rollout: ConsumerRollout | None = None,
    ci_enforcement: CiEnforcement | None = None,
) -> tuple[QualityGateEntry, ...]:
    """Filter gates using exact public fields and explicit consumer assignments."""

    def matches(entry: QualityGateEntry) -> bool:
        return (
            (selector is None or entry.selector.casefold() == selector.casefold())
            and (
                applies_to is None
                or applies_to.casefold() in {value.casefold() for value in entry.applies_to}
            )
            and (
                domain is None
                or domain.casefold() in {value.casefold() for value in entry.domains_advisory}
            )
            and (
                plugin is None
                or ("built-in" if entry.plugin is None else entry.plugin).casefold()
                == plugin.casefold()
            )
            and (
                policy_section is None
                or entry.policy_section.casefold() == policy_section.casefold()
            )
            and (
                profile is None
                or any(
                    item.profile.casefold() == profile.casefold()
                    for item in entry.profile_assignments
                )
            )
            and (
                rollout is None
                or any(item.rollout == rollout for item in entry.profile_assignments)
            )
            and (
                ci_enforcement is None
                or any(item.ci_enforcement == ci_enforcement for item in entry.profile_assignments)
            )
        )

    return tuple(entry for entry in catalog.gates if matches(entry))
