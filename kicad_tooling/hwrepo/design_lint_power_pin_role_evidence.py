"""Source-bound evidence for native power-pin role and rail findings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import (
    connector_candidate_references,
    is_return_function,
    power_function_key,
)
from .connector_native_supply_roles import native_connector_supply_key
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_output_inventory import fitted_power_outputs_by_net
from .power_rails import negative_voltage_rail_key
from .return_nets import is_return_like_net_name

NetRole = Literal["return", "positive"]


def opposite_net_role_sources(
    observed: NetlistContract,
    net: str,
    *,
    role: NetRole,
    exclude_pin: str,
) -> tuple[str, ...]:
    """Return bounded label and peer-pin evidence for one apparent net role."""
    reliable = reliable_native_pin_assignments(observed)
    functions = casefolded_unique_index(observed.pin_functions)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    if role == "return":
        if power_function_key(net) is not None:
            return ()
        if is_return_like_net_name(net):
            return ("net_name=return_like",)
        return tuple(
            sorted(
                f"{pin}:native_function={functions[pin.casefold()]}"
                for pin in observed.nets.get(net, ())
                if pin.casefold() != exclude_pin.casefold()
                and reliable.get(pin.casefold()) == net
                and pin.rpartition(".")[0].casefold() not in dnp
                and not pin.startswith("#")
                and is_return_function(functions.get(pin.casefold(), ""))
            )
        )
    if is_return_like_net_name(net):
        return ()
    supply_key = power_function_key(net)
    if supply_key is not None:
        return (f"net_name=positive_supply:{supply_key}",)
    return tuple(
        sorted(
            f"{pin}:native_function={functions[pin.casefold()]}"
            for pin in observed.nets.get(net, ())
            if pin.casefold() != exclude_pin.casefold()
            and reliable.get(pin.casefold()) == net
            and pin.rpartition(".")[0].casefold() not in dnp
            and not pin.startswith("#")
            and power_function_key(functions.get(pin.casefold(), "")) is not None
        )
    )


def _require_current_fitted_pin(
    observed: NetlistContract,
    *,
    pin: str,
    function: str,
) -> str:
    """Check that a source pin still has its recorded function and is populated."""
    if casefolded_unique_index(observed.pin_functions).get(pin.casefold()) != function:
        raise ValueError("Power-pin evidence must match the current native pin function")
    reference = pin.rsplit(".", 1)[0]
    if reference.startswith("#"):
        raise ValueError("Power-pin evidence requires a component pin")
    if reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        raise ValueError("Power-pin evidence requires a fitted component")
    return reference


def _require_unique_pin_net(
    observed: NetlistContract,
    *,
    pin: str,
    net: str,
) -> None:
    if reliable_native_pin_assignments(observed).get(pin.casefold()) != net:
        raise ValueError("Power-pin evidence must match one exact current net assignment")


@dataclass(frozen=True, slots=True)
class NamedSupplyPinNegativeRailEvidence:
    """One fitted supply-function pin on a recognized negative-voltage rail."""

    observed: NetlistContract
    pin: str
    function: str
    net: str
    declared_connectors: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained native pin and rail to remain current."""
        _require_current_fitted_pin(self.observed, pin=self.pin, function=self.function)
        _require_unique_pin_net(self.observed, pin=self.pin, net=self.net)
        if not (
            power_function_key(self.function)
            or native_connector_supply_key(
                self.observed, self.pin, self.function, self.declared_connectors
            )
        ):
            raise ValueError("Negative-rail evidence requires a recognized supply function")
        if negative_voltage_rail_key(self.net) is None:
            raise ValueError("Negative-rail evidence requires a recognized negative rail")

    @property
    def supply_function_key(self) -> str:
        """Return the current bounded native supply-function key."""
        key = power_function_key(self.function) or native_connector_supply_key(
            self.observed, self.pin, self.function, self.declared_connectors
        )
        if key is None:
            raise ValueError("Negative-rail evidence requires a recognized supply function")
        return key

    @property
    def negative_rail_key(self) -> str:
        """Return the current bounded negative-voltage rail key."""
        key = negative_voltage_rail_key(self.net)
        if key is None:
            raise ValueError("Negative-rail evidence requires a recognized negative rail")
        return key


@dataclass(frozen=True, slots=True)
class NamedPowerPinNetRoleConflictEvidence:
    """One fitted native power pin whose assigned net has a conflicting role."""

    observed: NetlistContract
    pin: str
    function: str
    net: str
    reviewed_connector_references: tuple[str, ...] = ()
    opposite_role_sources: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )
        object.__setattr__(self, "opposite_role_sources", tuple(self.opposite_role_sources))
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained pin and conflicting role evidence to remain current."""
        reference = _require_current_fitted_pin(
            self.observed,
            pin=self.pin,
            function=self.function,
        )
        _require_unique_pin_net(self.observed, pin=self.pin, net=self.net)
        supply_key = power_function_key(self.function) or native_connector_supply_key(
            self.observed, self.pin, self.function, self.reviewed_connector_references
        )
        is_return = is_return_function(self.function)
        if supply_key is None and not is_return:
            raise ValueError("Power-role evidence requires a recognized native pin role")
        connector_references = connector_candidate_references(
            self.observed,
            self.reviewed_connector_references,
        )
        if is_return and reference.casefold() in {item.casefold() for item in connector_references}:
            raise ValueError("Connector return pins are owned by connector-specific findings")
        role: NetRole = "return" if supply_key is not None else "positive"
        current_role_sources = opposite_net_role_sources(
            self.observed,
            self.net,
            role=role,
            exclude_pin=self.pin,
        )
        if not current_role_sources or self.opposite_role_sources != current_role_sources:
            raise ValueError("Power-role evidence requires current conflicting net-role evidence")

    @property
    def pin_role(self) -> str:
        """Return the bounded role string used by the existing report projection."""
        supply_key = power_function_key(self.function) or native_connector_supply_key(
            self.observed, self.pin, self.function, self.reviewed_connector_references
        )
        return f"positive_supply:{supply_key}" if supply_key is not None else "return"


@dataclass(frozen=True, slots=True)
class ReturnLikeNetPowerOutputEvidence:
    """Fitted native power-output pins assigned to one return-like net label."""

    observed: NetlistContract
    net: str
    source_pins: tuple[str, ...]

    def __post_init__(self) -> None:
        sources = tuple(sorted(set(self.source_pins), key=str.casefold))
        object.__setattr__(self, "source_pins", sources)
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained output pins to match the current native netlist."""
        sources = self.source_pins
        if not is_return_like_net_name(self.net):
            raise ValueError("Power-output source evidence requires a return-like net label")
        if not sources:
            raise ValueError("Power-output source evidence requires at least one pin")

        expected = fitted_power_outputs_by_net(self.observed).get(self.net, ())
        if expected != sources:
            raise ValueError("Power-output source evidence must match the current native netlist")
