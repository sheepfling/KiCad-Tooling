# Synthetic CAN COM power-symbol fixture

These tooling-authored schematics isolate the source-context requirement for
`bus.can_signal_on_named_rail`. Both assign `U1.1` (`CAN1_TX`) to the same
local `COM` label and keep `U1.2` (`CAN1_RX`) on `CAN1_RX`.

| Source              | Purpose                                                                                 | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol whose exact value is `COM`; request REVIEW.           | `c57b8b91dcde3e6664c06b326e51425408a67c75bd9477f84af87947da5635dd` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global power symbol; stay quiet. | `34923a91594650d5436801ff7c0f0802bb5a8b09ae54b357fd8bd56dcfce57df` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks unchanged net assignments, zero active
ERC errors, repeatable normalized netlists, REVIEW only for the global-symbol
fault, and CLI/MCP parity through project inspection.

- KiCad 10.0.0:
  `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3`
- KiCad 10.0.5:
  `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c`

The global `COM` symbol is only a name clue. It does not establish that the
net is board ground, prove net potential, require any CAN relationship, verify
PCB copper or physical continuity, or prove a defect. Bare `COM`, `com`,
`COM1`, and `CAN_COM` remain unclassified without the exact placed global
symbol.

Run the focused regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_can_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_can_module_named_rail.py::test_can_com_power_symbol_cli_mcp_parity \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'

DOCKER_CONTEXT=desktop-linux KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_can_signal_named_rail_native_fixture_lane.py \
  -k can_com_global_power_symbol \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'
```
