# Synthetic connector return split fixtures

These native schematic fixtures exercise
`connector.footprint_named_return_assignment_divergence` with two-peer and
three-peer groups of fitted connector instances. The peers share exact value,
footprint, complete pin inventory, and passive `GND` pin metadata, and include
distinct native symbols.

The two-peer fault assigns the return pin to different exact net names, and its
control assigns both return pins to the same net. The three-peer fault assigns
each return pin to its own exact net while pin 2 is a common-net anchor; its
control assigns all three return pins to one net with the same anchor. All four
fixtures are synthetic and do not represent a product board.
The rule defaults to `off` because similar connectors can have intentionally
isolated return domains. Enabling it prompts review and does not recommend
joining nets or prove copper continuity.

| Fixture                        | Return pin 1                                              | Pin 2         | Expected result  |
| ------------------------------ | --------------------------------------------------------- | ------------- | ---------------- |
| `fault.kicad_sch`              | `RETURN_DOMAIN_A` / `RETURN_DOMAIN_B`                     | Common anchor | Review candidate |
| `control.kicad_sch`            | Common `GND` net                                          | Common anchor | No finding       |
| `three-peer-fault.kicad_sch`   | `RETURN_DOMAIN_A` / `RETURN_DOMAIN_B` / `RETURN_DOMAIN_C` | Common anchor | Review candidate |
| `three-peer-control.kicad_sch` | Common `GND` net across J1–J3                             | Common anchor | No finding       |

SHA-256:

- `fault.kicad_sch`: `d456e780726dfcdb0fd347e371254ae4627d35a59efe54307beeb01ae77eb5c2`
- `control.kicad_sch`: `8c4ca2961ed18776b4a26c76dafafb9e980736b1d0a47c7408130436fc9e7af4`
- `three-peer-fault.kicad_sch`: `e660e07659ff2403110e1ee10bf1b2380b63a266a2cdc2c6cef876f51f4cfc9e`
- `three-peer-control.kicad_sch`: `5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf`

The native lane exports both schematics repeatedly with digest-pinned KiCad
10.0.0 and 10.0.5 Docker images.
