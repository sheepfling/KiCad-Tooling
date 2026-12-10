# Connector peers with missing metadata and all-open contacts

These tooling-owned schematics test whether a contact left open on every
otherwise matching connector peer deserves explicit pinout review when native
pin-function metadata is missing. J1 and J2 use distinct native symbol aliases
but share the same exact `PART_ID`, value, footprint, and complete pin
inventory. Pin 1 is explicitly no-connect on both symbols. Pin 2 uses separate
nets, so neither fixture has a common-net anchor.

| Fixture             | Pin 1                              | Pin 2         | Expected rule result                  |
| ------------------- | ---------------------------------- | ------------- | ------------------------------------- |
| `fault.kicad_sch`   | Both peers unnamed and open        | Separate nets | `REVIEW` for pin 1 by exact `PART_ID` |
| `control.kicad_sch` | Both peers named `UNUSED` and open | Separate nets | No finding; role metadata is complete |

Exact native `PART_ID`, matching value/footprint, and complete inventory are
review clues only. They do not establish interchangeable pin roles or require
either contact to connect. The prompt asks an engineer to check the exact
pinout and project requirement. The fixture does not establish PCB copper or
off-board wiring and is not for manufacture.

SHA-256 source digests:

- `fault.kicad_sch`: `3708760c08331871b2f63e66c8a4ba41b00156fea9076d4dccd25adf9a20b696`
- `control.kicad_sch`: `92e142612cefc40094cdc359811874a97cce0ca8d208575b3a7df9d82aa51f55`

Both files are exported twice with digest-pinned KiCad 10.0.0 and 10.0.5
images. Reproduce the exact-version lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  tests/test_connector_footprint_peer_missing_metadata_all_open_native_fixture_lane.py \
  -m 'design_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_missing_metadata_all_open")'
```

Generated reports remain under ignored `build/` directories.
