# Cross-interface connector domain fixtures

These are tooling-owned synthetic KiCad schematics. The connector identities,
`VBUS` power-input pins, and return labels `USB_GND`, `UART_0V`, and
`RS485_RETURN` are invented for regression coverage; the symbols are
deliberately generic and do not model a manufacturable connector. No
product-board schematic or private project expectation is included.

| File                                | Case                                                                                                                              | Expected result                                                                                                                                 |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `cross-interface-fault.kicad_sch`   | USB, UART, and RS-485 connectors have split `VBUS` inputs and passive `GND` pins 7 and 9 on three distinct return nets; J4 is DNP | Existing `connector.repeated_pin_function` reviews the power-input split; `connector.return_domains_across_interfaces` reviews the return split |
| `cross-interface-control.kicad_sch` | The fitted USB, UART, and RS-485 connector identities assign their `VBUS` inputs and both return pins to common nets; J4 is DNP   | The VBUS and return-domain prompts clear; unrelated signal-pin comparisons are outside this case                                                |

SHA-256 values:

| File                                | SHA-256                                                            |
| ----------------------------------- | ------------------------------------------------------------------ |
| `cross-interface-fault.kicad_sch`   | `3eb67ef6754b73b23d6ddaddbce13b4a3c174f5d2ae7cc37a143628dbe68c089` |
| `cross-interface-control.kicad_sch` | `af19851f835d1586c3912520e491f2010a76007e3beb3eda261063c43b53a779` |

The native regression exports each source twice in digest-pinned KiCad 10.0.0
and 10.0.5 Docker images, requires identical normalized netlists, and checks
the exact connector value, footprint, full pin inventory, `VBUS` and `GND`
functions, electrical types, DNP state, and finding evidence. The power-input
case is covered by the existing `connector.repeated_pin_function` rule; no
separate heuristic rule is needed. It is selectable with `design_lint`,
`connector_lint`, `power_lint`, `return_path_lint`, `native_kicad`, `slow`, and
either exact `design_lint_rule` selector for the two existing rules.

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.return_domains_across_interfaces")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_native_fixture_lane.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.repeated_pin_function")'
```

This fixture validates deterministic schematic-netlist evidence only. It does
not say the three returns should be common, bonded, or isolated, and it does
not test PCB copper continuity, off-board wiring, electrical approval, or
manufacturing readiness.
