"""Guard named pin metadata across connector peer evidence owners."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.connector_numeric_peer_open_evidence import (
    ConnectorNumericPeerOpenEvidence,
    ConnectorNumericPeerPinMetadata,
    complete_connector_numeric_peer_pin_metadata,
)
from kicad_tooling.hwrepo.model_primitives import Reference
from tests.lint_architecture_support import HWREPO

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def test_numeric_peer_metadata_has_named_fields_at_both_owners() -> None:
    expected = Mapping[Reference, ConnectorNumericPeerPinMetadata]

    assert get_type_hints(complete_connector_numeric_peer_pin_metadata, include_extras=True)[
        "return"
    ] == (expected | None)
    assert (
        get_type_hints(ConnectorNumericPeerOpenEvidence, include_extras=True)["pin_metadata"]
        == expected
    )

    source = (HWREPO / "connector_numeric_peer_open_outliers.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_candidate_for_peer_scope"
    )
    metadata_arguments = [
        argument
        for argument in (*builder.args.posonlyargs, *builder.args.args, *builder.args.kwonlyargs)
        if argument.arg == "pin_metadata"
    ]

    assert len(metadata_arguments) == 1
    assert metadata_arguments[0].annotation is not None
    assert ast.unparse(metadata_arguments[0].annotation) == (
        "Mapping[Reference, ConnectorNumericPeerPinMetadata]"
    )
