"""Bind reviewed hold-up load endpoints to native capacitor nets."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .power_paths import power_path_endpoint_issues


def hold_up_load_path_checks(
    requirement: ComponentVoltageRatingRequirement, observed: NetlistContract, base: str
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    for name, envelope in (
        ("hold-up", requirement.hold_up_envelope),
        ("constant-power", requirement.constant_power_hold_up),
    ):
        if envelope is None or envelope.load_endpoint is None:
            continue
        endpoint = envelope.load_endpoint
        issues = list(power_path_endpoint_issues(endpoint, observed))
        if endpoint.net not in requirement.nets:
            issues.append("load endpoint must meet a capacitor net")
        if endpoint.reference.casefold() == requirement.reference.casefold():
            issues.append("load endpoint cannot be the capacitor")
        if envelope.return_endpoint is not None:
            return_pin = envelope.return_endpoint
            issues.extend(power_path_endpoint_issues(return_pin, observed))
            if return_pin.net not in requirement.nets:
                issues.append("load return must meet the other capacitor net")
        checks.append(
            ElectricalCheck(
                id=f"{base}/{name}-load-path",
                status="FAIL" if issues else "PASS",
                detail=f"{endpoint.reference}: {'; '.join(issues)}."
                if issues
                else f"{endpoint.pin} matches the reviewed {name} load endpoint.",
            )
        )
    return tuple(checks)
