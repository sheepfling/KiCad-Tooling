"""Guard ownership of source-bound connector return/signal candidates."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.connector_return_signal_roles import (
    connector_return_protocol_signal_role,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_connector_return_signal_net_candidate_evidence import (
    ConnectorReturnProtocolSignalEvidence,
    ConnectorReturnSignalNetCandidate,
    ConnectorReturnSignalNetEvidence,
    project_connector_return_signal_net_evidence,
)
from kicad_tooling.package_assets import REQUIRED_WHEEL_ASSETS
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

RULE_ID = "connector.return_pin_shares_protocol_signal_net"
PREDICATE_OWNER = (
    "kicad_tooling/hwrepo/connector_return_signal_net.py#return_pin_protocol_signal_net_candidates"
)
EVIDENCE_MODULE = "design_lint_connector_return_signal_net_candidate_evidence.py"
ROLE_MODULE = "connector_return_signal_roles.py"


def test_candidate_predicate_delegates_projection_to_theme_owned_evidence() -> None:
    predicate_path = HWREPO / "connector_return_signal_net.py"
    evidence_path = HWREPO / EVIDENCE_MODULE
    role_path = HWREPO / ROLE_MODULE
    predicate_tree = ast.parse(predicate_path.read_text(encoding="utf-8"))
    evidence_tree = ast.parse(evidence_path.read_text(encoding="utf-8"))
    predicate_calls = tuple(node for node in ast.walk(predicate_tree) if isinstance(node, ast.Call))

    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in predicate_calls
    )
    assert any(
        ast.unparse(node.func) == "ConnectorReturnSignalNetCandidate.from_source_evidence"
        for node in predicate_calls
    )
    assert {
        node.name
        for node in evidence_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef))
    } >= {
        "ConnectorReturnProtocolSignalEvidence",
        "ConnectorReturnSignalNetEvidence",
        "ConnectorReturnSignalNetCandidate",
        "project_connector_return_signal_net_evidence",
        "mapped_connector_return_signal_nets",
    }
    assert line_count(predicate_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(role_path) < IMPLEMENTATION_MAX_LINES


def test_rule_catalog_routes_roles_and_source_evidence_to_their_owners() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    evidence_prefix = f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#"
    role_owner = f"kicad_tooling/hwrepo/{ROLE_MODULE}#connector_return_protocol_signal_role"

    assert rule.implementation_owner == PREDICATE_OWNER
    assert {
        PREDICATE_OWNER,
        role_owner,
        f"{evidence_prefix}ConnectorReturnProtocolSignalEvidence",
        f"{evidence_prefix}ConnectorReturnSignalNetEvidence",
        f"{evidence_prefix}ConnectorReturnSignalNetCandidate",
        f"{evidence_prefix}project_connector_return_signal_net_evidence",
    } <= set(rule.implementation_refs)
    assert (
        "tests.test_connector_return_signal_net."
        "test_candidate_retains_native_source_and_rejects_detached_role_evidence"
    ) in rule.metamorphic_fixtures


def test_typed_owner_is_packaged_and_not_reexported_through_legacy_models() -> None:
    required_assets = {
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}",
        f"kicad_tooling/hwrepo/{ROLE_MODULE}",
    }
    assert required_assets <= REQUIRED_WHEEL_ASSETS
    assert ConnectorReturnProtocolSignalEvidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert ConnectorReturnSignalNetEvidence.__module__.endswith(EVIDENCE_MODULE.removesuffix(".py"))
    assert ConnectorReturnSignalNetCandidate.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert project_connector_return_signal_net_evidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert connector_return_protocol_signal_role.__module__.endswith(
        ROLE_MODULE.removesuffix(".py")
    )
    assert (REPO_ROOT / "kicad_tooling/hwrepo/design-lint-rules.json").is_file()
