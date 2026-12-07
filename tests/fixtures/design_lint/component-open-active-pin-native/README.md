# Synthetic open active IC pin

These schematic fixtures are tooling-owned synthetic inputs. They contain no
product board source, project-specific expectations, or proprietary examples.

Both schematics contain one synthetic UART controller symbol and a generic
header. The controller's native input function is `UART1_RX`. The fault omits
only the wire and label at U1.2; the control assigns that pin to `UART_RX`.
This isolates an open named active pin on a native symbol that occurs once in
the fitted non-connector inventory.

Source SHA-256:

- `control.kicad_sch`: `7bffa34d78b42b9a033633ef6a789a990b9b14cde155397778a2d699203205d3`
- `fault.kicad_sch`: `67a14c4df0f547b196b89891d0ae15ef01c9f5bd065fc972a3a84e8cc7fce3f1`

The native fixture lane exports each source twice with digest-pinned KiCad
10.0.0 and 10.0.5 images, verifies the expected U1.2 assignment and native
function/type/inventory, and checks identical normalized netlists across
repeats. The review rule must be explicitly enabled in the synthetic policy.
The check does not distinguish a KiCad no-connect marker from an omitted
connection, infer a required net, or prove PCB copper continuity.

Run the rule's exact native lane with:

```sh
KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_component_unreviewed_open_active_pin_native.py \
  -m 'design_lint_rule(rule_id="component.unreviewed_open_named_active_pin")'
```
