"""Check opt-in assignment coverage for reviewed connector contacts."""

from .connector_coverage_models import ConnectorMappedPinEvidence


def reviewed_contact_assignment_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...],
) -> tuple[str, ...]:
    """Require one native net unless the project explicitly reviewed an open contact."""
    return tuple(
        f"{pin.component_pin} mapped {pin.role or 'unclassified'} requires one native net "
        f"or a reviewed open disposition; observed {', '.join(pin.nets) or 'unassigned'}"
        for pin in pins
        if not pin.unconnected_reason and len(pin.nets) != 1
    )
