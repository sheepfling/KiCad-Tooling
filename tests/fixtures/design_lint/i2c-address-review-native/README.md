# Synthetic I2C address review fixtures

These tooling-authored schematics contain two synthetic I2C responders on one
shared SDA/SCL segment. They exercise address-map mismatch and duplicate static
address review using native KiCad netlists. They contain no product design data.

`distinct-addresses.kicad_sch` straps U1.3 low and U2.3 high. The exact
project-authored map resolves U1 to `0x50` and U2 to `0x51`; this is the quiet
control. A deliberately stale map that expects U1 at `0x50` while its strap is
high emits one `bus.i2c_address_mismatch` REVIEW candidate and no collision.

`duplicate-addresses.kicad_sch` straps both responders low. Its exact map
resolves both to `0x50` and emits one `bus.i2c_address_collision` REVIEW
candidate. The different-address schematic is the valid collision control.

Source SHA-256 values:

- `distinct-addresses.kicad_sch`
  - SHA-256: `fb429a8f28fe156a712898f9d3ed072bb05e4b248d1a9e2f14384752b1b27520`
- `duplicate-addresses.kicad_sch`
  - SHA-256: `18211baae291801a60a1b8cf213ee99266fb321a6b4f8f579f545be2bfa44754`

The opt-in native lane checks exact digest-pinned KiCad 10.0.0 and 10.0.5
exports, repeats each export, confirms normalized netlist digests, and evaluates
the existing typed address-map service against the native observations. The
lane validates source-to-netlist evidence for these synthetic cases. It does
not verify commercial part pinouts, external devices, mux isolation, firmware
address selection, or any real board.

Run the focused native lane with:

```sh
KICAD_RUN_NATIVE_I2C_ADDRESS_REVIEW_FIXTURES=1 \
  python -I -m pytest tests/test_i2c_address_review_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad'
```
