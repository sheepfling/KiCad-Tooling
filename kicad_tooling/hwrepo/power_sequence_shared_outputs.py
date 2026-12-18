"""Check native output types for explicitly mapped shared power-good signals."""

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .power_sequence_models import PowerSequenceMap, PowerSequenceStageRequirement


def shared_power_good_issues(
    sequence: PowerSequenceMap, stage: PowerSequenceStageRequirement, observed: NetlistContract
) -> tuple[str, ...]:
    """Require sinking outputs for a mapped wired power-good signal with a pull-up."""
    if stage.power_good is None or stage.power_good_pullup is None:
        return ()
    signal = stage.power_good.net
    peers = tuple(
        {
            peer.power_good.pin.casefold(): peer.power_good
            for peer in sequence.stages
            if peer.power_good is not None and peer.power_good.net == signal
        }.values()
    )
    if len(peers) < 2:
        return ()
    issues: list[str] = []
    for peer in sorted(peers, key=lambda item: item.pin.casefold()):
        native_type = lookup_unique_casefold(observed.pin_electrical_types, peer.pin)
        if native_type != "open_collector":
            issues.append(
                f"Shared power-good {signal} requires native open_collector at {peer.pin}; "
                f"observed {native_type or '<unknown>'}"
            )
    return tuple(issues)
