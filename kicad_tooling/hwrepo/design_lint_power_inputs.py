"""Typed inputs owned by the design-lint power candidate theme."""

from __future__ import annotations

from dataclasses import dataclass

from .component_role_models import ComponentRoleMap
from .design_lint_policy_models import DesignLintPolicy
from .ic_decoupling_models import IcDecouplingMap
from .led_current_models import LedCurrentMap
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .oscillator_output_path_models import OscillatorOutputPathMap
from .power_path_models import PowerPathMap
from .power_sequence_models import PowerSequenceMap
from .regulator_passive_models import RegulatorPassiveTopologyMap


@dataclass(frozen=True, slots=True)
class PowerCandidateInputs:
    """Authored power, role, decoupling, and sequencing requirements."""

    component_role_map: ComponentRoleMap | None
    power_path_map: PowerPathMap | None
    power_sequence_map: PowerSequenceMap | None
    oscillator_output_path_map: OscillatorOutputPathMap | None
    ic_decoupling_map: IcDecouplingMap | None
    regulator_passive_topology_map: RegulatorPassiveTopologyMap | None = None
    led_current_map: LedCurrentMap | None = None

    def require_policy_projection(self, policy: DesignLintPolicy) -> None:
        """Require every authored power map to match the admitted policy snapshot."""
        if self.component_role_map != policy.component_role_map:
            raise ValueError("Prepared power candidates must use the current component-role map")
        if (
            self.power_path_map != policy.power_path_map
            or self.power_sequence_map != policy.power_sequence_map
            or self.oscillator_output_path_map != policy.oscillator_output_path_map
            or self.ic_decoupling_map != policy.ic_decoupling_map
            or self.regulator_passive_topology_map != policy.regulator_passive_topology_map
            or self.led_current_map != policy.led_current_map
        ):
            raise ValueError("Prepared power candidates must match the admitted policy maps")


@dataclass(frozen=True, slots=True)
class PowerCandidateScanInputs:
    """Bind power requirements and shared scan evidence at the theme boundary."""

    observed: NetlistContract
    power: PowerCandidateInputs
    reviewed_connector_references: tuple[str, ...] = ()
    peer_unconnected_power_output_pins: frozenset[str] = frozenset()
    netlist_sha256: Digest | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )
        object.__setattr__(
            self,
            "peer_unconnected_power_output_pins",
            frozenset(self.peer_unconnected_power_output_pins),
        )
