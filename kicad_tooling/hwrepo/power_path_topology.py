"""Net spans in an explicitly ordered power path."""

from .power_path_models import PowerPathRequirement


def mapped_power_spans(path: PowerPathRequirement) -> tuple[tuple[str, str], ...]:
    """Return the full path first, followed by every proper contiguous span."""
    nets = (path.start.net, *(element.side_b_net for element in path.elements))
    full = (nets[0], nets[-1])
    return (
        full,
        *(
            (first, second)
            for index, first in enumerate(nets)
            for second in nets[index + 1 :]
            if (first, second) != full
        ),
    )
