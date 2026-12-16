"""Record native ripple-loss fixture results with source evidence."""

from .ci_hosted_component_ripple_loss import native_ripple_loss_status
from .ci_hosted_support import HostedLog
from .hwrepo.netlist_contract_models import NetlistContract


def log_ripple_loss_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, allowance, expected in (("control", 0.125, "PASS"), ("fault", 0.12, "FAIL")):
        status = native_ripple_loss_status(observed, allowance)
        if status != expected:
            raise ValueError("Native ripple loss did not distinguish the expected limit")
        log.event(
            f"component-voltage-rating-fixture/ripple-loss-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            ripple_loss_status=status,
            loss_allowance_w=allowance,
        )
