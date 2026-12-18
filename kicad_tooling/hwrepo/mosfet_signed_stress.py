"""Evaluate optional reviewed signed MOSFET terminal-voltage limits."""

from .electrical_report_models import ElectricalCheck
from .mosfet_stress_models import MosfetSignedRating, MosfetVoltageInterval
from .rating_utilization import exact_measure, finite_fraction_display


def signed_voltage_check(
    positive: MosfetVoltageInterval,
    negative: MosfetVoltageInterval,
    rating: MosfetSignedRating,
    *,
    check_id: str,
) -> ElectricalCheck:
    """Check the complete conservative signed interval against inclusive limits."""
    minimum = exact_measure(positive.minimum_v) - exact_measure(negative.maximum_v)
    maximum = exact_measure(positive.maximum_v) - exact_measure(negative.minimum_v)
    passed = minimum >= exact_measure(rating.minimum_v) and maximum <= exact_measure(
        rating.maximum_v
    )
    low = finite_fraction_display(minimum)
    high = finite_fraction_display(maximum)
    low_text = f"{low:g}" if low is not None else "outside report range"
    high_text = f"{high:g}" if high is not None else "outside report range"
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"Conservative signed interval [{low_text}, {high_text}] V; "
            f"reviewed limits [{rating.minimum_v:g}, {rating.maximum_v:g}] V. "
            f"Rating basis: {rating.basis}."
        ),
    )
