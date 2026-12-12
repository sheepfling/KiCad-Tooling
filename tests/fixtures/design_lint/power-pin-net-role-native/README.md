# Named power-pin net-role fixture

This tooling-owned synthetic fixture tests a bounded name/function heuristic.
The embedded two-pin `Lint:PowerRoleComponent` has named `VDD` and `GND`
functions. Its native electrical types are passive so the fixture isolates
the design-lint predicate from ERC power-source rules.

| File                              | Intent                                                  | Expected result                             |
| --------------------------------- | ------------------------------------------------------- | ------------------------------------------- |
| `fault.kicad_sch`                 | `VDD` and `GND` are assigned to the net named `GND`     | Review `U1.1: VDD pin assigned to GND`      |
| `control.kicad_sch`               | `VDD` is assigned to `+3V3`; `GND` is assigned to `GND` | No finding from this rule                   |
| `return-positive-fault.kicad_sch` | `VDD` and `GND` are assigned to `+3V3`                  | Review `U1.2: GND pin assigned to +3V3`     |
| `negative-rail-fault.kicad_sch`   | `VDD` is assigned to `-5V`; `GND` stays on `GND`        | Review `U1.1: VDD pin assigned to -5V`      |
| `vminus-rail-fault.kicad_sch`     | `VDD` is assigned to the exact symbolic label `V-`      | Review `U1.1: VDD pin assigned to V-`       |
| `return-source-fault.kicad_sch`   | Native `power_out` pin `U1.1` is assigned to `VSS`      | Review the return-like/generated-rail label |
| `return-source-control.kicad_sch` | Native `power_out` pin `U1.1` is assigned to `+3V3`     | No return-label source finding              |

The digest-pinned hosted acceptance lane repeats KiCad 10.0.0 and 10.0.5
netlist exports and compares normalized source evidence for both pin-role
conflict directions, the valid control, numeric and symbolic negative-rail
faults with the shared control, and return-like-label source cases.
The return-label prompt asks whether a VSS/GND-like label denotes a reference
or a generated rail; it does not decide potential or required connectivity. A
project owner's pinout and power requirements remain authoritative. No product
or proprietary source is included.

Fixture source SHA-256 values:

| Fixture                           | SHA-256                                                            |
| --------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`                 | `ece15d4d36c6a9b72f7bda032736301e03f221e00f8b47c9e1542e01fd0b503e` |
| `control.kicad_sch`               | `b62f8049a7e7b9d271073694f521715c94fedf77cb9fff7b38256b5705cab225` |
| `return-positive-fault.kicad_sch` | `11a1687993cd34c7dc7f1fac77c94aba470252f0d27c8c5ac3a4a92fdf678a0c` |
| `negative-rail-fault.kicad_sch`   | `70aa41e525c95cf9aab3252c71b497fd222d6ee9a0209113f18c08759c1c6141` |
| `vminus-rail-fault.kicad_sch`     | `52423ba08a7221338070b9f37bacdd7bae843fb8870477d28ffff3bc3c527251` |
| `return-source-fault.kicad_sch`   | `9f88d092e1802deaa1cfbadce0ccb9222ec0649486440b39c6a4529937a6deb9` |
| `return-source-control.kicad_sch` | `bd6b8887944521ce16dbcc7ecda334355de5f7f8622bb215fa7f31945f1b8f7b` |
