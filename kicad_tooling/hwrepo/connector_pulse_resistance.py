"""Select a conservative resistance for transient contact heating."""

from .connector_contact_loss import ConnectorContactLossLimit
from .connector_contact_pulse_loss import ConnectorPulseLossLimit


def transient_contact_loss(
    dc: ConnectorContactLossLimit, pulse: ConnectorPulseLossLimit | None
) -> ConnectorContactLossLimit:
    """Include the reviewed pulse resistance when it exceeds the DC bound."""
    if pulse is None or pulse.maximum_resistance_ohms <= dc.maximum_resistance_ohms:
        return dc
    return dc.model_copy(update={"maximum_resistance_ohms": pulse.maximum_resistance_ohms})
