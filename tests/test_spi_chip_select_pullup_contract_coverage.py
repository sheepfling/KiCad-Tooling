"""SPI visible pull-up requirement coverage regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.spi_chip_select_bias_models import (
    SpiChipSelectPullupAnalysis,
    SpiChipSelectPullupRequirement,
)
from kicad_tooling.hwrepo.spi_chip_select_pullup_coverage import (
    spi_chip_select_pullup_contract_coverage_candidates,
)
from kicad_tooling.hwrepo.spi_models import SpiAnalysis
from kicad_tooling.hwrepo.spi_participants import SpiRosterContext
from tests.design_lint_fixtures.buses import spi_active_low_select_netlist
from tests.electrical_spi_support import spi_chip_select_pullup_analysis

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.spi_chip_select_pullup_contract_coverage"
NETLIST_SHA256 = "a" * 64
CONTRACT_PATH = "projects/synthetic-spi/electrical.json"
CONTRACT_SHA256 = "b" * 64


def _roster(analysis: SpiAnalysis | None = None, *, state: str = "required") -> SpiRosterContext:
    return SpiRosterContext(
        state=state,
        analysis=analysis,
        source_path=CONTRACT_PATH if state == "required" else None,
        source_sha256=CONTRACT_SHA256 if state == "required" else None,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_visible_chip_select_pullup_without_requirement_emits_review_evidence() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    findings = spi_chip_select_pullup_contract_coverage_candidates(
        observed,
        _roster(
            analysis=spi_chip_select_pullup_analysis().model_copy(
                update={"chip_select_pullups": None}
            )
        ),
        NETLIST_SHA256,
    )

    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.evidence["signal_net"] == ("SPI_CS_N",)
    assert finding.evidence["active_low_chip_select_pins"] == ("U2.1",)
    assert finding.evidence["visible_pullup_paths"] == ("R1=10000Ω to +3V3",)
    assert finding.evidence["spi_requirements_status"] == ("NOT_CONFIGURED",)
    assert finding.evidence["electrical_requirements_path"] == (CONTRACT_PATH,)
    assert finding.evidence["electrical_requirements_sha256"] == (CONTRACT_SHA256,)
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    assert "does not establish that an external pull-up is required" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_pending_contract_prompts_but_explicit_not_applicable_suppresses() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    pending_analysis = spi_chip_select_pullup_analysis().model_copy(
        update={
            "chip_select_pullups": AnalysisPending(
                reason="Review reset-time SPI chip-select bias requirements."
            )
        }
    )
    not_applicable_analysis = spi_chip_select_pullup_analysis().model_copy(
        update={
            "chip_select_pullups": AnalysisNotApplicable(
                mode="not_applicable", reason="External bias is outside this schematic scope."
            )
        }
    )

    pending = spi_chip_select_pullup_contract_coverage_candidates(
        observed, _roster(analysis=pending_analysis), NETLIST_SHA256
    )
    not_applicable = spi_chip_select_pullup_contract_coverage_candidates(
        observed, _roster(analysis=not_applicable_analysis), NETLIST_SHA256
    )

    assert len(pending) == 1
    assert pending[0].evidence["spi_requirements_status"] == ("PENDING",)
    assert not not_applicable


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_pin_path_rail_and_resistance_requirement_suppresses_candidate() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    roster = _roster(analysis=spi_chip_select_pullup_analysis())

    assert not spi_chip_select_pullup_contract_coverage_candidates(observed, roster, NETLIST_SHA256)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "requirement_update",
    [
        {"endpoint_pins": ("U2.9",)},
        {"resistor_references": ("R2",)},
        {"rail_net": "+5V"},
        {"minimum_resistance_ohms": 20_000, "maximum_resistance_ohms": 30_000},
    ],
)
def test_pin_path_rail_or_value_drift_prompts_for_review(requirement_update) -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    valid = spi_chip_select_pullup_analysis()
    coverage = valid.chip_select_pullups
    assert isinstance(coverage, SpiChipSelectPullupAnalysis)
    base = coverage.requirements[0]
    drifted = SpiChipSelectPullupRequirement.model_validate(
        base.model_copy(update=requirement_update).model_dump(mode="python")
    )
    analysis = valid.model_copy(
        update={"chip_select_pullups": SpiChipSelectPullupAnalysis(requirements=(drifted,))}
    )

    findings = spi_chip_select_pullup_contract_coverage_candidates(
        observed, _roster(analysis=analysis), NETLIST_SHA256
    )

    assert len(findings) == 1
    assert findings[0].evidence["authored_pullup_requirements"]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_or_dnp_pullup_does_not_duplicate_existing_missing_path_prompt() -> None:
    missing = spi_active_low_select_netlist()
    dnp = spi_active_low_select_netlist(resistor_values=("10k",), resistor_dnp=("R1",))
    roster = _roster(analysis=None)

    assert not spi_chip_select_pullup_contract_coverage_candidates(missing, roster, NETLIST_SHA256)
    assert not spi_chip_select_pullup_contract_coverage_candidates(dnp, roster, NETLIST_SHA256)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_finding_fingerprint_is_stable_under_native_mapping_order() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "components": dict(reversed(tuple(observed.components.items()))),
        }
    )
    roster = _roster(analysis=None)

    first = spi_chip_select_pullup_contract_coverage_candidates(observed, roster, NETLIST_SHA256)
    second = spi_chip_select_pullup_contract_coverage_candidates(reordered, roster, NETLIST_SHA256)

    assert tuple(map(fingerprint, first)) == tuple(map(fingerprint, second))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_hash_is_required_before_emitting_candidate() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))

    assert not spi_chip_select_pullup_contract_coverage_candidates(
        observed, _roster(analysis=None), None
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_policy_can_keep_review_block_or_turn_rule_off() -> None:
    observed = spi_active_low_select_netlist(resistor_values=("10k",))
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-spi",
        observed=observed,
        netlist_sha256=NETLIST_SHA256,
    )
    roster = _roster(analysis=None)

    reviewed = evaluate("synthetic-spi", coach, DesignLintPolicy(), spi_roster=roster)
    assert next(item for item in reviewed.findings if item.rule_id == RULE_ID).mode == "review"

    for mode, disposition in (("block", "OPEN"), ("off", "RULE_OFF")):
        report = evaluate(
            "synthetic-spi",
            coach,
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE_ID,
                        mode=mode,
                        reason=f"Synthetic project selects {mode}",
                    ),
                )
            ),
            spi_roster=roster,
        )
        finding = next(item for item in report.findings if item.rule_id == RULE_ID)
        assert finding.mode == mode
        assert finding.disposition == disposition
