# Add a design-lint rule

This is the contributor path for adding a reusable rule. For project-side rule
modes and review behavior, see [Design lint](DESIGN_LINT.md). For proposed
electrical rules, ordering, and acceptance evidence, see the
[design-lint backlog](DESIGN_LINT_BACKLOG.md). This guide covers where code,
metadata, evidence, and focused checks belong.

## Establish the route

1. Start with the capability map and the [data-routing decision](DESIGN_LINT_DATA_ROUTING.md).
   Name the authored intent, observed evidence, producer, source identity, and
   the meaning of absent, pending, stale, or unsupported inputs.
2. Choose one declared theme: `components`, `connectors`, `interfaces`,
   `power`, `returns`, `schematic`, or `pcb`. Extend that theme's predicate
   owner and scanner; do not put an individual rule check in the shared
   candidate aggregator, evaluator, or compatibility facade.
3. Give the predicate typed inputs for the source and policy it consumes.
   Keep a typed candidate or source record when it explains the finding, then
   project the established public evidence and fingerprint fields from that
   record. Do not pass an untyped mapping through candidate, evaluation, or
   report phases.

Do not add a rule solely to exercise an architecture seam. For a rule that
needs a new source, map the source and its absence behavior before changing the
central request or report contracts.

## Register ownership and behavior

Add the rule ID to the closed `DesignLintRuleId` type and add its metadata to
`kicad_tooling/hwrepo/design-lint-rules.json`. Active metadata declares the
theme, default mode, predicate, evidence limits, and one
`implementation_owner` in the theme's module family. The owner must be the
module-level function that contains the predicate. Put adapters and shared
coordination in `implementation_refs`; they are not predicate owners.

Register catalog references for a fault and a valid control. Add a metamorphic
case when input ordering, aliases, evidence changes, or another transformation
must preserve or change the result in a defined way. Reference collected
pytest functions, not only modules. Keep substantial native KiCad source in
separate files under `tests/fixtures/`; project manifests and expectations stay
in the project repository.

## Make the rule selectable

The catalog references drive three different checks:

- `design_lint` selects the rule's catalogued fault, control, and metamorphic
  fixtures.
- The theme marker (`component_lint`, `connector_lint`, `interface_lint`,
  `power_lint`, `return_path_lint`, `schematic_lint`, or `pcb_lint`) selects
  the narrow behavior area.
- `design_lint_rule(rule_id="...")` selects one rule. Add `parity_lint` for
  CLI/MCP comparison and `native_kicad` only to tests that run the exact native
  KiCad tool.

For example, the command below selects one synthetic interface rule:

```sh
.venv/bin/python -I -m pytest tests/test_i2c_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_unconnected_pin")'
```

Use behavior-organized test modules. The physical test-directory layout is not
required to mirror the Python package.

## Verify each layer

Run the catalog, fixture reachability, owner, and selector checks after
registering a rule:

```sh
.venv/bin/python -I -m pytest \
  tests/test_design_lint_catalog.py \
  tests/test_design_lint_catalog_integrity.py \
  tests/test_design_lint_fixture_reachability.py \
  tests/test_design_lint_architecture_rule_selectors.py \
  tests/test_design_lint_architecture_pytest_markers.py
```

Then run the focused rule suite and any CLI/MCP parity suite affected by the
change. Run the exact native fixture lane only when the suite actually invokes
the pinned KiCad executable; mocked native orchestration remains synthetic.
Review Alphus Python, test-quality, architecture, and module-role profiles as
separate review gates in [Alphus quality checks](ALPHUS_QUALITY_GATES.md).
Their findings do not replace rule-level source, fault/control, catalog, and
surface-parity evidence.
