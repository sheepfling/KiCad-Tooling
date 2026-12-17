"""Project authored upstream fuse pins into exact net assignments."""

from .component_rating_models import ComponentPowerRatingRequirement


def upstream_fuse_assignments(
    requirement: ComponentPowerRatingRequirement,
) -> tuple[tuple[str, str], ...]:
    """Return the upstream pin assignments when selectivity is configured."""
    rating = requirement.fuse_interrupting
    if rating is None or rating.selectivity is None:
        return ()
    return tuple(
        zip(rating.selectivity.upstream_pins, rating.selectivity.upstream_nets, strict=True)
    )
