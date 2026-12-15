# Cross-interface connector return-domain fixtures

These are tooling-owned synthetic KiCad schematics. The labels `USB_GND`,
`UART_0V`, and `RS485_RETURN` and the connector identities are invented for
regression coverage; the symbols are deliberately generic and do not model a
manufacturable connector. No product-board schematic or private project
expectation is included.

| File                                | Case                                                                                                                   | Expected result                                                                             |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `cross-interface-fault.kicad_sch`   | Three fitted connector identities assign passive `GND` pins 7 and 9 to three distinct unindexed return nets; J4 is DNP | One opt-in `connector.return_domains_across_interfaces` REVIEW with only J1–J3 pin evidence |
| `cross-interface-control.kicad_sch` | The fitted USB, UART, and RS-485 connector identities assign both return pins to `COMMON_RETURN`; J4 is DNP            | No finding for the new rule                                                                 |

SHA-256 values:

| File                                | SHA-256                                                            |
| ----------------------------------- | ------------------------------------------------------------------ |
| `cross-interface-fault.kicad_sch`   | `7c19d8c89cb6cc5ebf21bc9d9e8ed0f4672abd9ff8573984f09999a710756cfc` |
| `cross-interface-control.kicad_sch` | `3a868d8c6db8d6170aa16cbf83992ed6636000ef9982b906e30b652e4e6a1aad` |

The native regression exports each source twice in digest-pinned KiCad 10.0.0
and 10.0.5 Docker images, requires identical normalized netlists, and checks
the exact connector value, footprint, full pin inventory, return function,
passive electrical type, DNP state, and finding evidence. It is selectable with
`design_lint`, `connector_lint`, `return_path_lint`, `native_kicad`,
`slow`, and `design_lint_rule(rule_id="connector.return_domains_across_interfaces")`.

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.return_domains_across_interfaces")'
```

This fixture validates deterministic schematic-netlist evidence only. It does
not say the three returns should be common, bonded, or isolated, and it does
not test PCB copper continuity, off-board wiring, electrical approval, or
manufacturing readiness.
