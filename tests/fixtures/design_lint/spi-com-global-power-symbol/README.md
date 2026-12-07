# Synthetic SPI COM power-symbol fixture

These tooling-authored schematics isolate the source-context requirement for
`bus.spi_signal_on_named_rail`. Both assign `U1.1` (`SPI1_SCK`) to the same
local `COM` label and keep `U1.2` (`SPI1_MOSI`) on `SPI1_MOSI`.

| Source              | Purpose                                                                           | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol with exact value `COM`; request REVIEW.         | `6171b741b2d132c052346dcf03647f37b8f2d54f42b9162566ace2a2812ac731` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global symbol; stay quiet. | `9320c79a24356bb7e2b23b66dba797f0678bcf9edc691b5d6e51c38b8cbc9be7` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks unchanged net assignments, zero active
ERC errors, repeatable normalized netlists, and REVIEW only for the
global-symbol fault. A separate CLI/MCP parity test checks the same
source-bound request through project inspection.

- KiCad 10.0.0:
  `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3`
- KiCad 10.0.5:
  `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c`

The global `COM` symbol is only a name clue. It does not establish that the
net is board ground, prove net potential, require any SPI relationship, verify
PCB copper or physical continuity, or prove a defect. Bare `COM`, `com`,
`COM1`, and `SPI_COM` remain unclassified without the exact placed global
symbol.

Run the focused regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_spi_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_spi.py::test_spi_com_power_symbol_cli_mcp_parity \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'

DOCKER_CONTEXT=desktop-linux KICAD_RUN_NATIVE_SPI_SIGNAL_NAMED_RAIL_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_spi_signal_named_rail_native_fixture_lane.py \
  -k spi_com_global_power_symbol \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'
```
