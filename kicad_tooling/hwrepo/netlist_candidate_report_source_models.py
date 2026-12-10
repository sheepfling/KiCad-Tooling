"""Typed retained native-netlist inputs used by candidate report validators."""

from __future__ import annotations

from .model_primitives import Digest, StrictModel
from .netlist_contract_models import NetlistContract


class NetlistCandidateReportSourceScan(StrictModel):
    """One normalized netlist source shared by independent candidate replay routes."""

    netlist_sha256: Digest | None
    observed_netlist: NetlistContract
