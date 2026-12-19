"""Coordinate an exact connector contact with a mapped series fuse."""

from pydantic import Field, model_validator

from .component_rating_models import ComponentPowerRatingAnalysis
from .connector_fuse_peak_models import ConnectorFusePeakLimit
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, Identifier, NonEmptyText, Reference, StrictModel
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .rating_utilization import exact_measure


class ConnectorFuseWithstand(StrictModel):
    """Reviewed contact withstand for a named fuse and contact fault path."""

    fuse_requirement_id: Identifier
    fuse_terminal_pin: Reference
    fault_path_basis: NonEmptyText
    minimum_fault_current_a: ElectricalPositive
    maximum_fault_current_a: ElectricalPositive
    maximum_contact_fault_duration_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    duration_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    peak_limit: ConnectorFusePeakLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    minimum_contact_withstand_a2s: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_fault_range(self) -> "ConnectorFuseWithstand":
        if not is_native_pin_reference(self.fuse_terminal_pin):
            raise ValueError("Fuse terminal must identify one exact reference and pin number")
        if (self.maximum_contact_fault_duration_s is None) != (self.duration_basis is None):
            raise ValueError("Contact fault duration requires a reviewed basis")
        if self.minimum_fault_current_a > self.maximum_fault_current_a:
            raise ValueError("Contact fault-current range must be ordered")
        return self


def connector_fuse_withstand_check(
    limit: ConnectorFuseWithstand,
    contact_net: str,
    fuse_requirements: ComponentPowerRatingAnalysis | None,
    observed: NetlistContract,
    check_id: str,
    *,
    applicable: bool,
) -> ElectricalCheck:
    """Compare total clearing I²t only for a verified directly connected fuse."""
    from .component_power_ratings import component_power_rating_checks

    def unavailable(detail: str) -> ElectricalCheck:
        return ElectricalCheck(id=check_id, status="FAIL", detail=detail)

    if not applicable or fuse_requirements is None:
        return unavailable("Contact identity and a reviewed fuse analysis are required.")
    matches = tuple(
        item
        for item in fuse_requirements.requirements
        if item.id.casefold() == limit.fuse_requirement_id.casefold()
    )
    if len(matches) != 1:
        return unavailable("The referenced fuse requirement is missing or ambiguous.")
    fuse = matches[0]
    rating = fuse.fuse_interrupting
    if rating is None or rating.clearing is None:
        return unavailable("The referenced fuse has no reviewed total-clearing bound.")
    if rating.bypass is None:
        return unavailable("A reviewed fuse bypass screen is required for contact coordination.")
    # Evaluate the existing native identity, interrupting and clearing scope checks.
    checks = component_power_rating_checks(
        fuse_requirements.model_copy(update={"requirements": (fuse,)}), observed
    )
    prefix = f"component-power-rating/{fuse.id}/"
    required = (
        "identity",
        "pin-1",
        "pin-2",
        "fuse-circuit-scope",
        "fuse-interrupting-current",
        "fuse-clearing-scope",
        "fuse-clearing-withstand",
        "fuse-resistive-bypass",
    )
    if rating.clearing.curve_intervals:
        required += ("fuse-clearing-curve-coverage", "fuse-clearing-curve-bound")
    if rating.clearing.peak is not None and rating.clearing.peak.intervals:
        required += ("fuse-clearing-peak-coverage", "fuse-clearing-peak-bound")
    by_id = {row.id: row.status for row in checks}
    if any(by_id.get(prefix + name) != "PASS" for name in required):
        return unavailable("Fuse identity, assignment or clearing scope is incomplete or failed.")
    reliable = exact_native_pin_assignments(observed)
    if any(
        reliable.get(native_pin_key(pin)) != net
        for pin, net in zip(fuse.pins, fuse.nets, strict=True)
    ):
        return unavailable("Native fuse terminal connectivity is incomplete or inconsistent.")
    if not any(
        native_pin_key(pin) == native_pin_key(limit.fuse_terminal_pin) and net == contact_net
        for pin, net in zip(fuse.pins, fuse.nets, strict=True)
    ):
        return unavailable("The reviewed contact net does not meet the specified fuse terminal.")
    if not (
        rating.clearing.minimum_fault_current_a <= limit.minimum_fault_current_a
        and limit.maximum_fault_current_a <= rating.clearing.maximum_fault_current_a
    ):
        return unavailable("Fuse clearing scope does not cover the contact fault-current range.")
    clearing = exact_measure(rating.clearing.maximum_total_clearing_a2s)
    withstand = exact_measure(limit.minimum_contact_withstand_a2s)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if clearing <= withstand else "FAIL",
        detail=f"Fuse {fuse.reference} total clearing {rating.clearing.maximum_total_clearing_a2s:g} A²s "
        f"against contact withstand {limit.minimum_contact_withstand_a2s:g} A²s. Basis: {limit.basis}. "
        f"Fault path basis: {limit.fault_path_basis}. Contact fault range: "
        f"{limit.minimum_fault_current_a:g}–{limit.maximum_fault_current_a:g} A.",
        observed=rating.clearing.maximum_total_clearing_a2s,
        unit="A²s",
    )


def connector_fuse_duration_check(
    limit: ConnectorFuseWithstand,
    fuse_requirements: ComponentPowerRatingAnalysis | None,
    observed: NetlistContract,
    check_id: str,
    *,
    withstand_verified: bool,
) -> ElectricalCheck | None:
    """Compare reviewed clearing time only within the verified contact fault scope."""
    if limit.maximum_contact_fault_duration_s is None:
        return None
    if not withstand_verified or fuse_requirements is None:
        return ElectricalCheck(
            id=check_id, status="FAIL", detail="Verified fuse withstand scope is required."
        )
    from .component_power_ratings import component_power_rating_checks

    matches = tuple(
        item
        for item in fuse_requirements.requirements
        if item.id.casefold() == limit.fuse_requirement_id.casefold()
    )
    if len(matches) != 1:
        return ElectricalCheck(
            id=check_id, status="FAIL", detail="The referenced fuse is missing or ambiguous."
        )
    fuse = matches[0]
    rating = fuse.fuse_interrupting
    timing = rating.clearing_time if rating is not None else None
    if timing is None:
        return ElectricalCheck(
            id=check_id, status="FAIL", detail="Reviewed fuse clearing time is required."
        )
    checks = component_power_rating_checks(
        fuse_requirements.model_copy(update={"requirements": (fuse,)}), observed
    )
    prefix = f"component-power-rating/{fuse.id}/"
    statuses = {row.id: row.status for row in checks}
    required = ("fuse-clearing-time-scope", "fuse-clearing-time")
    if timing.curve_intervals:
        required += ("fuse-clearing-time-curve-coverage", "fuse-clearing-time-curve-bound")
    if any(statuses.get(prefix + name) != "PASS" for name in required):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="Fuse clearing-time evidence is incomplete or failed.",
        )
    if not (
        timing.minimum_fault_current_a <= limit.minimum_fault_current_a
        and limit.maximum_fault_current_a <= timing.maximum_fault_current_a
    ):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="Fuse clearing time does not cover the contact fault range.",
        )
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if timing.maximum_total_clearing_time_s <= limit.maximum_contact_fault_duration_s
        else "FAIL",
        detail=f"Fuse clearing time {timing.maximum_total_clearing_time_s:g} s against contact limit "
        f"{limit.maximum_contact_fault_duration_s:g} s. Basis: {limit.duration_basis}.",
        observed=timing.maximum_total_clearing_time_s,
        unit="s",
    )
