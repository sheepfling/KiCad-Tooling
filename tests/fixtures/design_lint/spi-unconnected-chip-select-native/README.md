# Synthetic SPI open chip-select fixtures

These tooling-owned schematics test `bus.spi_unconnected_chip_select`.
`fault.kicad_sch` leaves U1 pin 1 (`NSS`) explicitly unconnected while pin 2
(`MOSI`) is assigned. `control.kicad_sch` assigns both pins. Both files carry a
`NOT FOR MANUFACTURE` title-block comment and contain no external project data.

| Source              | SHA-256                                                                  |
| ------------------- | ------------------------------------------------------------------ |
| `control.kicad_sch` | `8263c0a0fe3c82bd40cb0dd4def3027f00d4cd58655826a736f8698e8c3ceddb` |
| `fault.kicad_sch`   | `bcde539461f1e70b57ad104d9aef1b5e852d133989ca7da01a35ef7dab5d4268` |

The native lane runs repeated netlist and ERC exports using the digest-pinned
KiCad 10.0.0 and 10.0.5 images. It expects no finding for the connected
control and `U1.1: NSS` for the fault, with no native ERC errors. Select it with
`KICAD_RUN_NATIVE_SPI_UNCONNECTED_CHIP_SELECT_FIXTURES=1` and
`tests/test_spi_unconnected_chip_select_native_fixture_lane.py`.
