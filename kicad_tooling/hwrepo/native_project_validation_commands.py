"""Build exact native command plans for each supported KiCad project kind."""

from __future__ import annotations

from pathlib import Path
from typing import TypeAlias

from kicad_tooling.hwrepo.project_models import (
    HarnessInterfaceValidationContract,
    PcbOnlyValidationContract,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
    SystemWiringValidationContract,
)

ValidationContract: TypeAlias = (
    PcbValidationContract
    | PcbOnlyValidationContract
    | SchematicValidationContract
    | SystemWiringValidationContract
    | HarnessInterfaceValidationContract
)


def build_native_project_commands(
    base: Path,
    output: Path,
    config: ProjectConfig,
    validation_contract: ValidationContract,
) -> dict[str, tuple[str, ...]]:
    """Return the stable ERC, DRC, netlist, and visual-export command roster."""
    commands: dict[str, tuple[str, ...]] = {}
    if config.kind is ProjectKind.PCB:
        if not isinstance(validation_contract, PcbValidationContract):
            raise ValueError("PCB project requires a PCB validation contract")
        commands.update(
            {
                "erc": (
                    "sch",
                    "erc",
                    "--format",
                    "json",
                    "--severity-all",
                    "--exit-code-violations",
                    "--output",
                    str(output / "erc.json"),
                    str(base.with_suffix(".kicad_sch")),
                ),
                "schematic_svg": (
                    "sch",
                    "export",
                    "svg",
                    "--output",
                    str(output / "schematic"),
                    str(base.with_suffix(".kicad_sch")),
                ),
                "drc": (
                    "pcb",
                    "drc",
                    "--format",
                    "json",
                    "--severity-all",
                    "--exit-code-violations",
                    "--schematic-parity",
                    "--refill-zones",
                    "--output",
                    str(output / "drc.json"),
                    str(base.with_suffix(".kicad_pcb")),
                ),
                "netlist": (
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "--output",
                    str(output / "netlist.xml"),
                    str(base.with_suffix(".kicad_sch")),
                ),
                "pcb_svg": (
                    "pcb",
                    "export",
                    "svg",
                    "--layers",
                    "F.Cu,F.SilkS,Edge.Cuts,Cmts.User",
                    "--output",
                    str(output / "pcb.svg"),
                    str(base.with_suffix(".kicad_pcb")),
                ),
            }
        )
    elif config.kind is ProjectKind.PCB_ONLY:
        if not isinstance(validation_contract, PcbOnlyValidationContract):
            raise ValueError("PCB-only project requires a PCB-only validation contract")
        commands.update(
            {
                "drc": (
                    "pcb",
                    "drc",
                    "--format",
                    "json",
                    "--severity-all",
                    "--exit-code-violations",
                    "--refill-zones",
                    "--output",
                    str(output / "drc.json"),
                    str(base.with_suffix(".kicad_pcb")),
                ),
                "pcb_svg": (
                    "pcb",
                    "export",
                    "svg",
                    "--layers",
                    "F.Cu,F.SilkS,Edge.Cuts,Cmts.User",
                    "--output",
                    str(output / "pcb.svg"),
                    str(base.with_suffix(".kicad_pcb")),
                ),
            }
        )
    else:
        commands.update(
            {
                "erc": (
                    "sch",
                    "erc",
                    "--format",
                    "json",
                    "--severity-all",
                    "--exit-code-violations",
                    "--output",
                    str(output / "erc.json"),
                    str(base.with_suffix(".kicad_sch")),
                ),
                "schematic_svg": (
                    "sch",
                    "export",
                    "svg",
                    "--output",
                    str(output / "schematic"),
                    str(base.with_suffix(".kicad_sch")),
                ),
            }
        )
    if (
        config.kind in {ProjectKind.PCB, ProjectKind.SCHEMATIC}
        or config.electrical is not None
        or config.component_identity.required
        or (
            isinstance(validation_contract, SchematicValidationContract)
            and validation_contract.components
        )
    ):
        commands["netlist"] = (
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "--output",
            str(output / "netlist.xml"),
            str(base.with_suffix(".kicad_sch")),
        )
    return commands
