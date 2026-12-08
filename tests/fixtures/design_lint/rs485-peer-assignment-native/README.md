# RS-485 peer assignment native fixtures

These tooling-owned synthetic schematics isolate an A/B assignment asymmetry.
Both contain two fitted synthetic transceivers with explicit A and B pin
functions. The control assigns both A pins to `RS485_A` and both B pins to
`RS485_B`. The fault keeps A common and assigns the second B pin to
`RS485_C`.

The finding is `bus.rs485_peer_assignment_divergence` with default `REVIEW`.
It asks for topology review; it does not prove that the endpoints belong to the
same bus or require either line to be common. The fixtures contain no product
design, proprietary project source, or manufacturing data.

Reviewed source hashes:

| Fixture                  | SHA-256                                                            |
| ------------------------ | ------------------------------------------------------------------ |
| `line-control.kicad_sch` | `9cbabdcc48da837c873a61442d226d8d6cffa9fe0ae065e5bbf322169cdc60a1` |
| `line-fault.kicad_sch`   | `279f305b7252ec2296702238e11c57ef3ace368a48b2aab8cf52c1773038b560` |

The hosted exact-version lane exports each schematic twice and checks the
normalized netlist and ERC evidence on KiCad 10.0.0 and 10.0.5. Expected ERC
errors are zero. The lane is selected with
`KICAD_RUN_NATIVE_RS485_PEER_ASSIGNMENT_FIXTURES=1`.
