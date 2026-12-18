"""Validate consistent identities and pin assignments across decoupling requirements."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .ic_decoupling_models import IcDecouplingRequirement


def validate_ic_decoupling_identities(requirements: tuple["IcDecouplingRequirement", ...]) -> None:
    """Reject contradictory declarations for a shared IC or physical pin."""
    identities: dict[str, tuple[str, str, str, str | None]] = {}
    nets: dict[str, str] = {}
    ic_refs = {item.ic_reference.casefold() for item in requirements}
    for item in requirements:
        identity = (
            item.expected_ic_symbol,
            item.expected_ic_footprint,
            item.expected_ic_value,
            item.expected_ic_part_id,
        )
        if identities.setdefault(item.ic_reference.casefold(), identity) != identity:
            raise ValueError("Decoupling requirements must agree on shared IC identity")
        for pin, net in (
            (item.power_pin, item.power_net),
            (item.return_pin, item.return_net),
            *((cap.power_pin, item.power_net) for cap in item.capacitors),
            *((cap.return_pin, item.return_net) for cap in item.capacitors),
        ):
            if pin is not None and nets.setdefault(pin.casefold(), net) != net:
                raise ValueError(f"Decoupling declarations disagree on net for {pin}")
        if any(cap.reference.casefold() in ic_refs for cap in item.capacitors):
            raise ValueError("A mapped IC cannot also be a decoupling capacitor")
