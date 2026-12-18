"""Typed power sequence contract records."""

from __future__ import annotations

import hashlib
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, NetName, NonEmptyText, Reference, StrictModel
from .power_sequence_bias_models import PowerGoodPullupRequirement
from .power_sequence_join_models import PowerSequenceJoinDeadline
from .power_sequence_path_models import PowerSequencePathDeadline
from .power_sequence_shutdown import PowerShutdownTiming
from .power_sequence_timing_models import PowerDependencyTiming, PowerStageTiming
from .power_sequence_voltage_models import (
    PowerGoodFallTime,
    PowerGoodPowerOffLimits,
    PowerGoodReceiverLowLimits,
    PowerGoodReceiverVoltage,
    PowerGoodRiseTime,
)


class PowerSequenceEndpointRequirement(StrictModel):
    """One project-authored regulator endpoint in a power-sequence map."""

    reference: Identifier
    pin: Reference
    symbol: NonEmptyText
    footprint: NonEmptyText
    net: NetName
    part_id: Identifier | None = None
    native_function: NonEmptyText | None = None
    native_electrical_type: NonEmptyText | None = None

    @model_validator(mode="after")
    def endpoint_pin_belongs_to_component(self) -> PowerSequenceEndpointRequirement:
        if (
            "." not in self.pin
            or self.pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
        ):
            raise ValueError("Power-sequence endpoint pin must belong to its declared component")
        return self


class PowerSequenceStageRequirement(StrictModel):
    """Exact output and optional enable/power-good pins for one named rail stage."""

    id: Identifier
    output: PowerSequenceEndpointRequirement
    power_good: PowerSequenceEndpointRequirement | None = None
    enable: PowerSequenceEndpointRequirement | None = None
    enable_control: Literal["netlist", "firmware", "external", "always_on", "unmodeled"]
    basis: NonEmptyText
    timing: PowerStageTiming | None = Field(default=None, exclude_if=lambda value: value is None)

    power_good_pullup: PowerGoodPullupRequirement | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def stage_endpoints_match_component(self) -> PowerSequenceStageRequirement:
        endpoints = tuple(
            item for item in (self.output, self.power_good, self.enable) if item is not None
        )
        identity = (
            self.output.reference,
            self.output.symbol,
            self.output.footprint,
            self.output.part_id,
        )
        if any(
            (item.reference, item.symbol, item.footprint, item.part_id) != identity
            for item in endpoints
        ):
            raise ValueError("Power-sequence stage endpoints must identify the same component")
        pins = [item.pin.casefold() for item in endpoints]
        if len(set(pins)) != len(pins):
            raise ValueError("Power-sequence stage endpoint pins must be unique")
        if self.enable_control == "netlist" and self.enable is None:
            raise ValueError(
                "A netlist-controlled power-sequence stage requires an enable endpoint"
            )
        if self.timing is not None and self.power_good is None:
            raise ValueError("Stage timing requires a mapped power-good endpoint")
        if self.power_good_pullup is not None:
            if self.power_good is None:
                raise ValueError("Power-good pull-up requires a mapped power-good endpoint")
            if self.power_good_pullup.supply_net == self.power_good.net:
                raise ValueError("Power-good pull-up supply must differ from the signal net")
            if self.power_good_pullup.reference.casefold() == self.output.reference.casefold():
                raise ValueError("Power-good pull-up must be a separate component")
        return self


class PowerSequenceDependencyRequirement(StrictModel):
    """One required upstream power-good to downstream enable dependency."""

    id: Identifier
    predecessor_stage: Identifier
    successor_stage: Identifier
    signal_net: NetName
    basis: NonEmptyText
    timing: PowerDependencyTiming | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    shutdown_timing: PowerShutdownTiming | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    receiver_voltage: PowerGoodReceiverVoltage | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    receiver_low_limits: PowerGoodReceiverLowLimits | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    rise_time: PowerGoodRiseTime | None = Field(default=None, exclude_if=lambda v: v is None)
    fall_time: PowerGoodFallTime | None = Field(default=None, exclude_if=lambda v: v is None)

    power_off_limits: PowerGoodPowerOffLimits | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def distinct_stages(self) -> PowerSequenceDependencyRequirement:
        if self.predecessor_stage.casefold() == self.successor_stage.casefold():
            raise ValueError("A power-sequence dependency must connect two different stages")
        return self


class PowerSequenceMap(StrictModel):
    """Project-authored power-good-to-enable dependencies; no pin-name inference."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    stages: Annotated[tuple[PowerSequenceStageRequirement, ...], Field(min_length=2)]
    dependencies: Annotated[tuple[PowerSequenceDependencyRequirement, ...], Field(min_length=1)]
    path_deadlines: tuple[PowerSequencePathDeadline, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    join_deadlines: tuple[PowerSequenceJoinDeadline, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def unique_resolved_dependencies(self) -> PowerSequenceMap:
        stage_ids = {item.id.casefold() for item in self.stages}
        if len(stage_ids) != len(self.stages):
            raise ValueError("Power-sequence stage IDs must be unique")
        identities: dict[str, tuple[str, str, str | None]] = {}
        pin_nets: dict[str, str] = {}
        pin_metadata: dict[tuple[str, str], str] = {}
        outputs: set[str] = set()
        pullups: dict[str, tuple[str, PowerGoodPullupRequirement]] = {}
        pullup_by_signal: dict[str, str] = {}
        for stage in self.stages:
            output_pin = stage.output.pin.casefold()
            if output_pin in outputs:
                raise ValueError("Power-sequence stage output pins must be unique")
            outputs.add(output_pin)
            pullup = stage.power_good_pullup
            if pullup is not None and stage.power_good is not None:
                reference = pullup.reference.casefold()
                signal = stage.power_good.net
                if pullup_by_signal.setdefault(signal, reference) != reference:
                    raise ValueError(
                        "Parallel power-good pull-ups on one signal require a separate model"
                    )
                pullup_identity = (stage.power_good.net, pullup)
                if pullups.setdefault(reference, pullup_identity) != pullup_identity:
                    raise ValueError("Shared power-good pull-up declarations must agree")
            for endpoint in (stage.output, stage.power_good, stage.enable):
                if endpoint is None:
                    continue
                reference = endpoint.reference.casefold()
                identity = (endpoint.symbol, endpoint.footprint, endpoint.part_id)
                if identities.setdefault(reference, identity) != identity:
                    raise ValueError("Power-sequence component identities must agree across stages")
                pin = endpoint.pin.casefold()
                if pin_nets.setdefault(pin, endpoint.net) != endpoint.net:
                    raise ValueError("Power-sequence pin net assignments must agree across stages")
                for field, value in (
                    ("function", endpoint.native_function),
                    ("electrical_type", endpoint.native_electrical_type),
                ):
                    if value is not None and pin_metadata.setdefault((pin, field), value) != value:
                        raise ValueError("Power-sequence pin metadata must agree across stages")
        if pullups.keys() & identities.keys():
            raise ValueError("Power-good pull-ups cannot also be mapped regulator stages")
        dependency_ids = [item.id.casefold() for item in self.dependencies]
        if len(set(dependency_ids)) != len(dependency_ids):
            raise ValueError("Power-sequence dependency IDs must be unique")
        dependency_pairs = [
            (item.predecessor_stage.casefold(), item.successor_stage.casefold())
            for item in self.dependencies
        ]
        if len(set(dependency_pairs)) != len(dependency_pairs):
            raise ValueError("Power-sequence stage dependency pairs must be unique")
        stages = {item.id.casefold(): item for item in self.stages}
        for item in self.dependencies:
            predecessor = stages.get(item.predecessor_stage.casefold())
            successor = stages.get(item.successor_stage.casefold())
            if predecessor is None or successor is None:
                raise ValueError("Power-sequence dependencies must name declared stages")
            if predecessor.power_good is None:
                raise ValueError(
                    f"Power-sequence predecessor {predecessor.id} requires a mapped power-good endpoint"
                )
            if successor.enable is None:
                raise ValueError(
                    f"Power-sequence successor {successor.id} requires a mapped enable endpoint"
                )
            if successor.enable_control == "always_on":
                raise ValueError(
                    f"Power-sequence successor {successor.id} cannot be always on "
                    "and require an upstream power-good dependency"
                )
            if item.power_off_limits is not None and predecessor.power_good_pullup is None:
                raise ValueError("Power-off limits require a mapped predecessor pull-up")
            if (
                item.receiver_voltage is not None
                and item.receiver_low_limits is not None
                and item.receiver_low_limits.low_maximum_v > item.receiver_voltage.high_required_v
            ):
                raise ValueError("Receiver low threshold must not exceed its high threshold")
            if item.rise_time is not None and (
                item.receiver_voltage is None
                or predecessor.power_good_pullup is None
                or predecessor.power_good_pullup.supply_voltage is None
            ):
                raise ValueError("Rise-time check requires pull-up supply and receiver high bounds")
            if item.fall_time is not None and (
                predecessor.power_good_pullup is None
                or predecessor.power_good_pullup.supply_voltage is None
            ):
                raise ValueError("Fall-time check requires pull-up supply bounds")
            if item.fall_time is not None and predecessor.power_good_pullup is not None:
                supply = predecessor.power_good_pullup.supply_voltage
                if supply is not None and supply.minimum_v < 0:
                    raise ValueError("Fall-time check requires a nonnegative pull-up supply")
            if (
                item.fall_time is not None
                and item.receiver_low_limits is not None
                and item.fall_time.low_required_v > item.receiver_low_limits.low_maximum_v
            ):
                raise ValueError(
                    "Fall-time threshold must reach the reviewed receiver low threshold"
                )
            if (
                item.rise_time is not None
                and item.receiver_voltage is not None
                and item.rise_time.initial_minimum_v >= item.receiver_voltage.high_required_v
            ):
                raise ValueError(
                    "Rise-time initial voltage must be below the receiver high threshold"
                )
            if item.receiver_low_limits is not None and (
                predecessor.power_good_pullup is None
                or predecessor.power_good_pullup.supply_voltage is None
                or predecessor.power_good_pullup.sink_limits is None
            ):
                raise ValueError(
                    "Receiver low check requires predecessor pull-up supply and sink limits"
                )
            if item.receiver_voltage is not None and (
                predecessor.power_good_pullup is None
                or predecessor.power_good_pullup.supply_voltage is None
            ):
                raise ValueError(
                    "Receiver voltage check requires predecessor pull-up supply bounds"
                )
            if item.timing is not None and predecessor.timing is None:
                raise ValueError(
                    "Timed power-sequence dependencies require predecessor timing bounds"
                )
            if (
                item.timing is not None
                and item.timing.enable_deadline_ms is not None
                and predecessor.timing is not None
                and predecessor.timing.power_good_latest_ms is None
            ):
                raise ValueError("Enable deadline requires latest predecessor power-good time")
            if predecessor.power_good.net != item.signal_net:
                raise ValueError("Power-sequence dependency net must match its power-good endpoint")
            if successor.enable.net != item.signal_net:
                raise ValueError("Power-sequence dependency net must match its enable endpoint")
        from .power_sequence_paths import power_sequence_path_bounds

        if len({path.id.casefold() for path in self.path_deadlines}) != len(self.path_deadlines):
            raise ValueError("Power-sequence path deadline IDs must be unique")
        for path in self.path_deadlines:
            power_sequence_path_bounds(self, path)
        from .power_sequence_joins import power_sequence_join_bounds

        if len({join.id.casefold() for join in self.join_deadlines}) != len(self.join_deadlines):
            raise ValueError("Power-sequence join IDs must be unique")
        for join in self.join_deadlines:
            power_sequence_join_bounds(self, join)
        return self


def power_sequence_map_sha256(sequence_map: PowerSequenceMap) -> Digest:
    """Return the canonical digest used to bind power-sequence findings and reports."""
    omitted = {
        index: {
            role: {
                field
                for field in ("native_function", "native_electrical_type")
                if getattr(endpoint, field) is None
            }
            for role in ("output", "power_good", "enable")
            if (endpoint := getattr(stage, role)) is not None
        }
        for index, stage in enumerate(sequence_map.stages)
    }
    return hashlib.sha256(
        sequence_map.model_dump_json(exclude={"stages": omitted}).encode("utf-8")
    ).hexdigest()
