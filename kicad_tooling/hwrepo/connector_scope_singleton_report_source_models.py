"""Typed saved-report source for connector comparison-scope singleton review."""

from __future__ import annotations

from .model_primitives import Digest, StrictModel
from .netlist_contract_models import NetlistContract


class ConnectorScopeSingletonReportSourceScan(StrictModel):
    """One normalized native netlist used with report-retained connector coverage."""

    netlist_sha256: Digest | None
    observed_netlist: NetlistContract
