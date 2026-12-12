"""Return-domain projections keep report fields tied to typed scanner records."""

from __future__ import annotations

from collections.abc import MutableMapping
from operator import setitem
from typing import cast

import pytest

from kicad_tooling.hwrepo.connector_return_pins import (
    ConnectorReturnCoverage,
    connectors_without_connected_return,
)
from kicad_tooling.hwrepo.design_lint_return_candidate_evidence import (
    ConnectorNoReturnEvidence,
    NumberedReturnEvidence,
    ReturnCandidateSource,
    ReturnDomainCandidate,
    UnroledReturnLabelsEvidence,
    connector_return_named_net_candidates,
    project_return_candidate_evidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.return_net_models import ReturnNetGroup
from kicad_tooling.hwrepo.return_nets import (
    return_label_groups_without_pin_roles,
    return_net_groups,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]


def _numbered_source() -> NumberedReturnEvidence:
    observed = NetlistContract(
        components={},
        nets={"GNDA1": ("J1.1",), "GNDA2": ("J2.1",)},
    )
    (group,) = return_net_groups(observed)
    return NumberedReturnEvidence(observed=observed, group=group)


def _unroled_source() -> UnroledReturnLabelsEvidence:
    observed = NetlistContract(
        components={},
        nets={"GNDA": ("J1.1",), "GNDD": ("J2.1",)},
    )
    (group,) = return_label_groups_without_pin_roles(observed)
    return UnroledReturnLabelsEvidence(observed=observed, group=group)


def _connector_no_return_source(*, return_net: str = "SIGNAL_RETURN") -> ConnectorNoReturnEvidence:
    observed = NetlistContract(
        components={},
        nets={"SDA": ("J1.1",), "SCL": ("J1.2",), return_net: ("J1.3",)},
        component_symbols={"J1": "Connector:MultiPin"},
        pin_functions={"J1.1": "SDA", "J1.2": "SCL"},
    )
    (coverage,) = connectors_without_connected_return(observed, ("J1",))
    return ConnectorNoReturnEvidence(
        observed=observed,
        connector_coverage=None,
        reviewed_connector_references=("J1",),
        coverage=coverage,
        return_named_net_candidates=connector_return_named_net_candidates(coverage),
    )


@pytest.mark.parametrize(
    ("source", "rule_id", "evidence"),
    [
        pytest.param(
            _connector_no_return_source(return_net="SIGNAL"),
            "connector.no_connected_return",
            {"J1.1": ("SDA",), "J1.2": ("SCL",), "J1.3": ("SIGNAL",)},
            id="connector-without-return-role",
        ),
        pytest.param(
            _connector_no_return_source(return_net="GND_SIGNAL"),
            "connector.no_connected_return",
            {
                "J1.1": ("SDA",),
                "J1.2": ("SCL",),
                "J1.3": ("GND_SIGNAL",),
                "return_named_net_candidates": ("J1.3: GND_SIGNAL",),
            },
            id="connector-return-label-needs-role",
        ),
        pytest.param(
            _numbered_source(),
            "net.numbered_returns",
            {"GNDA1": ("J1.1",), "GNDA2": ("J2.1",)},
            id="numbered-returns",
        ),
        pytest.param(
            _unroled_source(),
            "net.return_labels_without_pin_roles",
            {"GNDA": ("J1.1",), "GNDD": ("J2.1",)},
            id="unroled-return-labels",
        ),
    ],
)
def test_return_projection_preserves_the_typed_source_and_report_fields(
    source: ReturnCandidateSource,
    rule_id: str,
    evidence: dict[str, tuple[str, ...]],
) -> None:
    projection = project_return_candidate_evidence(source)
    candidate = ReturnDomainCandidate.from_source_evidence(
        source,
        subject=(
            source.group.stem
            if isinstance(source, (NumberedReturnEvidence, UnroledReturnLabelsEvidence))
            else "review return domain"
        ),
        message="inspect the interface",
    )

    assert projection.rule_id == rule_id
    assert dict(projection.evidence) == evidence
    assert candidate.source_evidence is source
    assert candidate.rule_id == rule_id
    assert dict(candidate.evidence) == evidence


def test_return_candidate_rejects_a_report_projection_mismatch() -> None:
    source = _numbered_source()

    with pytest.raises(ValueError, match="typed source projection"):
        ReturnDomainCandidate(
            rule_id="net.numbered_returns",
            subject="review",
            message="inspect",
            evidence={"GNDA1": ("OTHER",)},
            source_evidence=source,
        )


def test_numbered_return_evidence_rejects_a_group_from_another_netlist() -> None:
    source = _numbered_source()
    stale_group = source.group
    changed_source = source.observed.model_copy(
        update={"nets": {"GNDA1": ("J1.1",), "GNDA2": ("J3.1",)}}
    )

    with pytest.raises(ValueError, match="current netlist"):
        NumberedReturnEvidence(observed=changed_source, group=stale_group)


def test_numbered_return_projection_revalidates_the_retained_source() -> None:
    source = _numbered_source()
    changed_source = source.observed.model_copy(
        update={"nets": {"GNDA1": ("J1.1",), "GNDA2": ("J3.1",)}}
    )
    object.__setattr__(source, "observed", changed_source)

    with pytest.raises(ValueError, match="current netlist"):
        project_return_candidate_evidence(source)


def test_unroled_return_evidence_rejects_a_group_from_another_netlist() -> None:
    source = _unroled_source()
    stale_group = source.group
    changed_source = source.observed.model_copy(update={"nets": {"GNDA": ("J1.1",)}})

    with pytest.raises(ValueError, match="current netlist"):
        UnroledReturnLabelsEvidence(observed=changed_source, group=stale_group)


def test_unroled_return_projection_revalidates_the_retained_source() -> None:
    source = _unroled_source()
    changed_source = source.observed.model_copy(update={"nets": {"GNDA": ("J1.1",)}})
    object.__setattr__(source, "observed", changed_source)

    with pytest.raises(ValueError, match="current netlist"):
        project_return_candidate_evidence(source)


def test_connector_no_return_evidence_rejects_a_group_from_another_netlist() -> None:
    source = _connector_no_return_source()
    changed_source = source.observed.model_copy(
        update={"nets": {"SDA": ("J1.1",), "SCL": ("J1.2",)}}
    )

    with pytest.raises(ValueError, match="current native netlist"):
        ConnectorNoReturnEvidence(
            observed=changed_source,
            connector_coverage=source.connector_coverage,
            reviewed_connector_references=source.reviewed_connector_references,
            coverage=source.coverage,
            return_named_net_candidates=source.return_named_net_candidates,
        )


def test_connector_no_return_projection_revalidates_the_retained_source() -> None:
    source = _connector_no_return_source()
    changed_source = source.observed.model_copy(
        update={"nets": {"SDA": ("J1.1",), "SCL": ("J1.2",)}}
    )
    object.__setattr__(source, "observed", changed_source)

    with pytest.raises(ValueError, match="current native netlist"):
        project_return_candidate_evidence(source)


def test_connector_no_return_labels_must_match_the_retained_netlist() -> None:
    source = _connector_no_return_source(return_net="GND_SIGNAL")

    with pytest.raises(ValueError, match="return labels"):
        ConnectorNoReturnEvidence(
            observed=source.observed,
            connector_coverage=source.connector_coverage,
            reviewed_connector_references=source.reviewed_connector_references,
            coverage=source.coverage,
            return_named_net_candidates=(),
        )


def test_connector_return_scan_copies_and_freezes_its_pin_map() -> None:
    input_map = {"J1.1": ("SDA",)}
    source = ConnectorReturnCoverage("J1", "Connector:MultiPin", 3, input_map)
    input_map["J1.1"] = ("OTHER",)

    assert source.pins == {"J1.1": ("SDA",)}
    with pytest.raises(TypeError):
        setitem(cast(MutableMapping[str, tuple[str, ...]], source.pins), "J1.2", ("SCL",))


def test_return_net_group_copies_and_freezes_its_net_map() -> None:
    input_map = {"GNDA1": ("J1.1",)}
    source = ReturnNetGroup(stem="GNDA", nets=input_map)
    input_map["GNDA1"] = ("J2.1",)

    assert source.nets == {"GNDA1": ("J1.1",)}
    assert source.model_dump_json() == '{"stem":"GNDA","nets":{"GNDA1":["J1.1"]}}'
    with pytest.raises(TypeError):
        setitem(cast(MutableMapping[str, tuple[str, ...]], source.nets), "GNDA2", ("J2.1",))
