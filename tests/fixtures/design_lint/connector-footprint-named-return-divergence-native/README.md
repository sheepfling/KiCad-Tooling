# Synthetic connector return split fixtures

These native schematic fixtures exercise
`connector.footprint_named_return_assignment_divergence` with two fitted
connector instances that have distinct native symbols and matching value,
footprint, pin inventory, and passive `GND` pin metadata.

The fault assigns the return pin to different exact net names. The control
assigns both return pins to the same net. Both fixtures are synthetic and were
created for this tooling regression; they do not represent a product board.
The rule defaults to `off` because similar connectors can have intentionally
isolated return domains. Enabling it prompts review and does not recommend
joining nets or prove copper continuity.

| Fixture             | Return pin 1                          | Pin 2         | Expected result  |
| ------------------- | ------------------------------------- | ------------- | ---------------- |
| `fault.kicad_sch`   | `RETURN_DOMAIN_A` / `RETURN_DOMAIN_B` | Common anchor | Review candidate |
| `control.kicad_sch` | Common `GND` net                      | Common anchor | No finding       |

SHA-256:

- `fault.kicad_sch`: `d456e780726dfcdb0fd347e371254ae4627d35a59efe54307beeb01ae77eb5c2`
- `control.kicad_sch`: `8c4ca2961ed18776b4a26c76dafafb9e980736b1d0a47c7408130436fc9e7af4`

The native lane exports both schematics repeatedly with digest-pinned KiCad
10.0.0 and 10.0.5 Docker images.
