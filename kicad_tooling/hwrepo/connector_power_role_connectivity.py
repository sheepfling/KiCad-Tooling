"""Check opt-in connector supply and return assignments against native evidence."""

from .connector_coverage_models import ConnectorMappedPinEvidence


def connector_power_role_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Require one assigned net for each reviewed supply or return contact."""
    return tuple(
        f"{pin.component_pin} mapped {pin.role} requires one native net assignment; "
        f"observed {', '.join(pin.nets) or 'unassigned'}"
        for pin in pins
        if pin.role in {"supply", "return"} and len(pin.nets) != 1
    )
