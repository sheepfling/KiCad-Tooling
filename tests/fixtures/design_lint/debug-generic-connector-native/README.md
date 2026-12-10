# Synthetic generic connector on MCU debug signals

These tooling-owned schematics exercise
`bus.debug_generic_connector_pair_review`. The fault connects generic connector
contacts J1.1 and J1.2 to native MCU pins with `JTMS/SWDIO` and
`JTCK/SWCLK` functions. The control assigns named debug roles to the same
connector contacts. The prompt asks whether the connector is an intended
debug/programming interface and whether its pinout is documented. It does not
infer connector purpose, missing reset/reference/power pins, common grounds, or
PCB continuity.

The source files are hash-pinned in
`kicad_tooling/ci_hosted_debug_generic_connector_cases.py` and exported twice
with digest-pinned KiCad 10.0.0 and 10.0.5 images. The fixture is synthetic and
is not a manufacturing design.

Run the unit selection with:

```sh
python -I -m pytest -q tests/test_debug_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.debug_generic_connector_pair_review")'
```

The exact native lane uses
`KICAD_RUN_NATIVE_DEBUG_GENERIC_CONNECTOR_FIXTURES=1`.
