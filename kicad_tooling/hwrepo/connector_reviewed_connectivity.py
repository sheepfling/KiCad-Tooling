"""Check opt-in assignment coverage for reviewed connector contacts."""

from .connector_coverage_models import ConnectorMappedPinEvidence


def reviewed_contact_assignment_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...],
) -> tuple[str, ...]:
    """Require one native net unless the project explicitly reviewed an open contact."""
    issues: list[str] = []
    for pin in pins:
        if pin.unconnected_reason:
            if pin.nets:
                issues.append(
                    f"{pin.component_pin} reviewed open contact has native net assignments"
                )
        elif len(pin.nets) != 1:
            issues.append(
                f"{pin.component_pin} mapped {pin.role or 'unclassified'} requires one native net "
                f"or a reviewed open disposition; observed {', '.join(pin.nets) or 'unassigned'}"
            )
    return tuple(issues)
