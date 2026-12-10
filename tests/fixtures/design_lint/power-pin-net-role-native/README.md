# Named power-pin net-role fixture

This tooling-owned synthetic fixture tests a bounded name/function heuristic.
The embedded two-pin `Lint:PowerRoleComponent` has named `VDD` and `GND`
functions. Its native electrical types are passive so the fixture isolates
the design-lint predicate from ERC power-source rules.

| File                               | Intent                                                                  | Expected result                               |
| ---------------------------------- | ----------------------------------------------------------------------- | --------------------------------------------- |
| `fault.kicad_sch`                  | `VDD` and `GND` are assigned to the net named `GND`                     | Review `U1.1: VDD pin assigned to GND`        |
| `control.kicad_sch`                | `VDD` is assigned to `+3V3`; `GND` is assigned to `GND`                 | No finding from this rule                     |
| `negative-rail-fault.kicad_sch`    | `VDD` is assigned to `-5V`; `GND` stays on `GND`                        | Review `U1.1: VDD pin assigned to -5V`        |
| `com-peer-role-fault.kicad_sch`    | `VDD` and `GND` functions share the ambiguous `COM` net                 | Review both pins using peer-function evidence |
| `com-unanchored-control.kicad_sch` | `VDD` is assigned to `COM` with no opposing native pin role on that net | No finding from this rule                     |

The `COM` pair verifies contextual evidence: the label alone stays unclassified,
while opposite native pin functions on the same net provide a review clue.
This does not assign a global ground role to `COM` or determine whether a
project intends it as common return.

The digest-pinned hosted acceptance lane repeats KiCad 10.0.0 and 10.0.5
netlist exports and compares normalized source evidence for the common-return
fault/control and negative-rail fault/control cases. The latter is a review
candidate, not proof of electrical potential or project intent. A project
owner's pinout and power requirements remain authoritative. No product or
proprietary source is included.

Fixture source SHA-256 values:

| Fixture                            | SHA-256                                                            |
| ---------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`                  | `ece15d4d36c6a9b72f7bda032736301e03f221e00f8b47c9e1542e01fd0b503e` |
| `control.kicad_sch`                | `b62f8049a7e7b9d271073694f521715c94fedf77cb9fff7b38256b5705cab225` |
| `negative-rail-fault.kicad_sch`    | `70aa41e525c95cf9aab3252c71b497fd222d6ee9a0209113f18c08759c1c6141` |
| `com-peer-role-fault.kicad_sch`    | `30b87d1bb2fc9d78e60162b0778769b1993949ebc6f28eb3e9ad55f75308ea09` |
| `com-unanchored-control.kicad_sch` | `5861ceacc058468a8829858f603b05ea23c6f8590d654edc605f1e6e087f6678` |
