"""Schema gates for source-bound component-map evidence in lint reports."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
)
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.crystal_network_models import CrystalNetworkCoverageReport
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    ConnectorReturnCoverageEvidence,
    HeuristicCoverageEvidence,
    NetlistCoverageEvidence,
    ReportFindingContext,
    ReportSourceIdentityEvidence,
    SourceBoundEvidenceValidationInput,
    validate_source_bound_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_pcb_coverage_evidence import PcbCoverageEvidence
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_rule_coverage_evidence import (
    PcbDrcRuleCoverageEvidence,
)
from kicad_tooling.hwrepo.external_protection_models import (
    ExternalProtectionCoverageEntry,
    ExternalProtectionCoverageReport,
)
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbSignalPathRuleCoverageReport,
)
from kicad_tooling.hwrepo.pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from kicad_tooling.hwrepo.rc_filter_models import RcFilterCoverageReport
from kicad_tooling.hwrepo.regulator_feedback_models import RegulatorFeedbackCoverageReport
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerCoverageReport
from tests.design_lint_evidence_fixtures import (
    crystal_coverage,
    rc_filter_coverage,
    regulator_coverage,
    signal_divider_coverage,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]

_REPORT_NETLIST_HASH = "a" * 64
_INTERFACE_CATALOG_HASH = "c" * 64
_AUTHORED_MAP_HASH = "e" * 64


def _source_input_with_active_map_coverage(
    coverage: object,
) -> SourceBoundEvidenceValidationInput:
    i2c = coverage if isinstance(coverage, I2cAddressCoverageReport) else I2cAddressCoverageReport()
    crystal = (
        coverage
        if isinstance(coverage, CrystalNetworkCoverageReport)
        else CrystalNetworkCoverageReport()
    )
    regulator = (
        coverage
        if isinstance(coverage, RegulatorFeedbackCoverageReport)
        else RegulatorFeedbackCoverageReport()
    )
    divider = (
        coverage
        if isinstance(coverage, SignalDividerCoverageReport)
        else SignalDividerCoverageReport()
    )
    rc_filter = (
        coverage if isinstance(coverage, RcFilterCoverageReport) else RcFilterCoverageReport()
    )
    distribution = (
        coverage
        if isinstance(coverage, ConnectorReturnDistributionCoverageReport)
        else ConnectorReturnDistributionCoverageReport()
    )
    return SourceBoundEvidenceValidationInput(
        source_identity=ReportSourceIdentityEvidence(
            project_id="synthetic-source-evidence",
            source_hashes={},
            netlist_sha256=_REPORT_NETLIST_HASH,
            connectivity_snapshot=None,
        ),
        finding_context=ReportFindingContext(findings=(), complete=False),
        netlist_coverage=NetlistCoverageEvidence(
            i2c_address=i2c,
            external_protection=(
                coverage
                if isinstance(coverage, ExternalProtectionCoverageReport)
                else ExternalProtectionCoverageReport()
            ),
            crystal_network=crystal,
            regulator_feedback=regulator,
            signal_divider=divider,
            rc_filter=rc_filter,
        ),
        connector_return=ConnectorReturnCoverageEvidence(
            distribution=distribution,
            interface_catalog_sha256=_INTERFACE_CATALOG_HASH,
        ),
        pcb_coverage=PcbCoverageEvidence(
            component_inventory=PcbComponentInventoryCoverageReport(),
            rf_module_antenna=PcbRfModuleAntennaCoverageReport(),
            touch_pad_clearance=PcbTouchPadClearanceCoverageReport(),
        ),
        pcb_drc_rule_coverage=PcbDrcRuleCoverageEvidence(
            differential_pair=PcbDifferentialPairRuleCoverageReport(),
            signal_path=PcbSignalPathRuleCoverageReport(),
        ),
        heuristic_coverage=HeuristicCoverageEvidence(
            control_input_bias=ControlInputBiasHeuristicCoverage(),
            i2c_pullup=I2cPullupHeuristicCoverage(),
        ),
        mapped_check_runs=(),
        component_map_identity_required=True,
        external_protection_map_identity_required=True,
    )


def test_schema_10_requires_authored_map_identity_and_schema_9_stays_readable() -> None:
    coverage = I2cAddressCoverageReport(status="COMPLETE", netlist_sha256=_REPORT_NETLIST_HASH)
    legacy = DesignLintReport.model_validate(
        {
            "schema_version": "9",
            "status": "PASS",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "i2c_address_coverage": coverage,
        }
    )
    assert legacy.schema_version == "9"

    with pytest.raises(ValueError, match="must bind its authored map hash in schema 10"):
        DesignLintReport.model_validate(
            {
                "schema_version": "10",
                "status": "PASS",
                "project_id": "synthetic-source-evidence",
                "netlist_sha256": _REPORT_NETLIST_HASH,
                "i2c_address_coverage": coverage,
            }
        )

    current = DesignLintReport.model_validate(
        {
            "schema_version": "10",
            "status": "PASS",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "i2c_address_coverage": I2cAddressCoverageReport(
                status="COMPLETE",
                map_sha256=_AUTHORED_MAP_HASH,
                netlist_sha256=_REPORT_NETLIST_HASH,
            ),
        }
    )
    assert current.schema_version == "10"


def test_schema_11_requires_external_protection_map_state_and_accepts_explicit_no_map() -> None:
    missing_map_state = ExternalProtectionCoverageReport(
        status="UNDECLARED",
        netlist_sha256=_REPORT_NETLIST_HASH,
        entries=(
            ExternalProtectionCoverageEntry(
                connector_reference="J1",
                connector_pin="J1.1",
                status="UNDECLARED",
            ),
        ),
    )
    legacy = DesignLintReport.model_validate(
        {
            "schema_version": "10",
            "status": "BLOCKED",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "issues": ("Legacy report fixture",),
            "external_protection_coverage": missing_map_state,
        }
    )
    assert legacy.schema_version == "10"

    with pytest.raises(ValueError, match="record whether an authored map was configured"):
        DesignLintReport.model_validate(
            {
                "schema_version": "11",
                "status": "BLOCKED",
                "project_id": "synthetic-source-evidence",
                "netlist_sha256": _REPORT_NETLIST_HASH,
                "issues": ("Synthetic blocked evidence",),
                "external_protection_coverage": missing_map_state,
            }
        )

    current = DesignLintReport.model_validate(
        {
            "schema_version": "11",
            "status": "BLOCKED",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "issues": ("Synthetic blocked evidence",),
            "external_protection_coverage": missing_map_state.model_copy(
                update={"authored_map_configured": False}
            ),
        }
    )
    assert current.schema_version == "11"


@pytest.mark.parametrize(
    ("coverage", "coverage_name"),
    (
        pytest.param(
            I2cAddressCoverageReport(status="COMPLETE", netlist_sha256=_REPORT_NETLIST_HASH),
            "I2C address",
            id="i2c-address",
        ),
        pytest.param(
            crystal_coverage(_REPORT_NETLIST_HASH).model_copy(update={"map_sha256": None}),
            "Crystal network",
            id="crystal-network",
        ),
        pytest.param(
            regulator_coverage(_REPORT_NETLIST_HASH).model_copy(update={"map_sha256": None}),
            "Regulator feedback",
            id="regulator-feedback",
        ),
        pytest.param(
            signal_divider_coverage(_REPORT_NETLIST_HASH).model_copy(update={"map_sha256": None}),
            "Signal divider",
            id="signal-divider",
        ),
        pytest.param(
            rc_filter_coverage(_REPORT_NETLIST_HASH).model_copy(update={"map_sha256": None}),
            "RC filter",
            id="rc-filter",
        ),
        pytest.param(
            ConnectorReturnDistributionCoverageReport(
                status="COMPLETE",
                map_sha256=_AUTHORED_MAP_HASH,
                netlist_sha256=_REPORT_NETLIST_HASH,
                interface_catalog_sha256=_INTERFACE_CATALOG_HASH,
            ).model_copy(update={"map_sha256": None}),
            "Connector return-distribution",
            id="connector-return-distribution",
        ),
    ),
)
def test_schema_10_requires_map_identity_for_every_active_component_route(
    coverage: object, coverage_name: str
) -> None:
    with pytest.raises(
        ValueError,
        match=f"{coverage_name} coverage must bind its authored map hash in schema 10",
    ):
        validate_source_bound_evidence(_source_input_with_active_map_coverage(coverage))
