# Synthetic NC-named pin assignment fixtures

These tooling-owned synthetic schematics test an opt-in review prompt for a
component pin whose native symbol function is exactly `NC`. They contain no
product source, private project expectation, or proprietary example.

- `fault.kicad_sch` assigns U1.1 to `NC_ASSIGNED_TEST`.
- `control.kicad_sch` leaves the same NC-named U1.1 pin explicitly marked
  no-connect.

Source SHA-256:

| Fixture             | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `81ff9fceeac308fd064248040cadbbbcf551bd8b519644dad4eb310a9a38c486` |
| `control.kicad_sch` | `2cfa86e93100508e38c0560313179c5a14170e2642ec7e4317ee75154590deb8` |

The exact-version lane exports each schematic and ERC report twice on the
digest-pinned KiCad 10.0.0 and 10.0.5 images. The exported netlist preserves
U1.1's `NC` function and assignment in the fault. ERC reports no pin-specific
NC diagnostic for that assignment. The heuristic is a review cue only: `NC`
meaning is component-specific, and the netlist cannot establish PCB copper
continuity or a required connection.

Run the native lane with:

```sh
KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_component_nc_named_pin_native.py \
  -m 'design_lint_rule(rule_id="component.nc_named_pin_assigned")'
```
