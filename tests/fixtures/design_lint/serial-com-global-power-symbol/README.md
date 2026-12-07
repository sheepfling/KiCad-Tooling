# Synthetic serial COM power-symbol fixture

These tooling-authored schematics isolate one contextual name clue for
`bus.serial_signal_on_named_rail`. Both assign `U1.1` (`USART1_TX`) to the same
local `COM` label and keep `U1.2` (`USART1_RX`) on `USART1_RX`.

| Source              | Purpose                                                                                 | SHA-256                                                            |
| ------------------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | Adds a placed global power symbol whose exact value is `COM`; request REVIEW.           | `9827f3d9a93f342bbe2b7f922a7f7a0dc42e1513937b75d7ae6b7ea6f3a1d0af` |
| `control.kicad_sch` | Keeps the same bare local `COM` label without a placed global power symbol; stay quiet. | `54bb3eee6cf6a1b1a504733b0e1fc795c850a5b9acc82d4859de2212f57dfbc8` |

The native lane repeats netlist and ERC exports with digest-pinned KiCad
10.0.0 and 10.0.5 images. It checks identical net assignments, zero active
ERC errors, repeatable normalized netlists, and REVIEW only for the source-tree
contextual fault. Project inspection binds the placed symbol name to the
current source hashes and native netlist digest.

- KiCad 10.0.0:
  `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3`
- KiCad 10.0.5:
  `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c`

A global `COM` symbol is a name clue. It does not prove board ground, net
potential, required signal connectivity, PCB copper continuity, or a defect.
Bare `COM`, `com`, `COM1`, and `USB_COM` remain unclassified without an exact
placed global `COM` symbol.

Run the focused synthetic and cross-surface cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_serial_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_serial_com_power_symbol.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_signal_on_named_rail")'

KICAD_RUN_NATIVE_SERIAL_COM_POWER_SYMBOL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_serial_com_power_symbol_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.serial_signal_on_named_rail")'
```
