# Generic I3C connector review fixtures

This tooling-owned synthetic pair exercises an explicit I3C endpoint attached
to a connector with generic contacts. The fault uses `Pin_1` and `Pin_2` on
the exact `I3C0_SDA` and `I3C0_SCL` nets. The control labels those two
connector functions with the same I3C roles. Net labels are neutral `DATA_A`
and `DATA_B`, so the review depends on native pin-function evidence rather
than rail or protocol-looking net names.

The rule asks for connector pinout review. It does not infer connector purpose,
require common grounds or power, or establish external wiring or PCB copper
continuity. Both schematics are exported twice and checked against exact,
digest-pinned KiCad 10.0.0 and 10.0.5 images.

| Fixture             | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `117111097b15aacc24cb5984dc9b7a86dd688d4274e7f2691473f9e4131a539c` |
| `control.kicad_sch` | `f5080a40c5dd72d186bd9578eb73ffa16a27094008adf1af7066f81b3a5650b6` |

Run from the tooling checkout with its development environment installed and
`KICAD_TEMPLATE_ROOT` set to a separate public `KiCad-Test` checkout:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
KICAD_RUN_NATIVE_I3C_GENERIC_CONNECTOR_FIXTURES=1 \
.venv/bin/python -I -m pytest -q \
  tests/test_i3c_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'
```

Only these synthetic schematics are mounted into the native container. No
product board or external project source is part of the fixtures.
