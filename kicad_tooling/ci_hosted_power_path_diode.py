"""Exercise mapped diode direction against pinned native fixture exports."""

from .ci_hosted_power_path_parallel_diodes import check_native_parallel_diode
from .ci_hosted_power_path_requirements import power_path_requirement_map
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.power_path_diode_direction import diode_direction_issues
from .hwrepo.power_path_models import PowerPathElementRequirement


def check_native_diode_direction(case: str, observed: NetlistContract) -> None:
    """Compare the authored forward direction with each native diode fixture."""
    if case not in {"diode-control", "diode-reverse-fault", "schottky-diode-control"}:
        return
    reversed_ = case == "diode-reverse-fault"
    element = PowerPathElementRequirement(
        reference="D1",
        symbol="Device:D_Schottky" if case == "schottky-diode-control" else "Device:D",
        footprint="Synthetic:Diode",
        side_a_pin="D1.1" if reversed_ else "D1.2",
        side_b_pin="D1.2" if reversed_ else "D1.1",
        side_a_net="VIN",
        side_b_net="VLOAD",
        entry_diode_role="anode",
    )
    issues = diode_direction_issues(element, observed)
    if reversed_:
        if len(issues) != 1 or "diode direction differs" not in issues[0]:
            raise ValueError("Native reversed diode did not fail the direction check")
    elif issues:
        raise ValueError(f"Native diode direction control failed: {issues}")
    if case == "diode-control":
        check_native_parallel_diode(power_path_requirement_map(), observed)
