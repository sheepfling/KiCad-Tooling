# Synthetic I2C address-pin coverage fixture

`address-target.kicad_sch` is a tooling-authored one-responder schematic with
native `SDA`, `I2C_SCL`, `A0`, and `A1` pin functions. The authored map fault
declares `A0` only; the valid control maps both address bits. Both contracts
run against the same schematic source so the fault is the missing map entry,
not a fabricated electrical claim.
The source SHA-256 is
`fe753827cc816f0152d36714a36c95e2bc677ffd98b0e368b0e154133444a2e4`.

The opt-in exact-version lane exports the source twice with digest-pinned KiCad
10.0.0 and 10.0.5. It checks repeated normalized netlists, exact symbol and
pin-function metadata, and the complete native pin inventory. The partial map
must produce one REVIEW candidate localized to U1.4; the complete map must be
quiet. This confirms deterministic source handling and map-coverage behavior;
it does not prove that the exported pin functions match a commercial part or
that the project address map is electrically correct.

Run the focused native lane with:

```sh
KICAD_RUN_NATIVE_I2C_ADDRESS_PIN_COVERAGE_FIXTURES=1 \
  python -I -m pytest tests/test_i2c_unmapped_address_pins_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_unmapped_address_pin")'
```
