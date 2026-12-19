"""Review explicitly named native nets with one fitted physical pin."""

from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name


def schematic_named_single_pin_net_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on named singleton nets with reliable physical pin evidence."""
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    symbols = {
        reference.casefold(): symbol for reference, symbol in observed.component_symbols.items()
    }
    candidates: list[Candidate] = []
    for net, pins in sorted(observed.nets.items()):
        if len(pins) != 1 or is_native_unconnected_net_name(net):
            continue
        name = net.strip().casefold()
        if not name or name.startswith("net-("):
            continue
        (pin,) = pins
        reference, separator, _ = pin.rpartition(".")
        symbol = symbols.get(reference.casefold())
        if (
            not separator
            or not symbol
            or symbol.casefold().startswith("power:")
            or reference.casefold() in dnp
            or reliable.get(pin.casefold()) != net
        ):
            continue
        candidates.append(
            Candidate(
                rule_id="schematic.named_single_pin_net",
                subject=f"named singleton net: {net}",
                message=(
                    "This named native net has one fitted physical pin. Review the intended "
                    "connection or document an external connection or test point."
                ),
                evidence={"net": (net,), "pin": (pin,), "symbol": (symbol,)},
            )
        )
    return tuple(candidates)
