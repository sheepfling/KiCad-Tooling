# Synthetic LED limiter cohort trial

These three standalone schematics are tooling-owned synthetic examples. They
contain no product design or proprietary source.

| Fixture                               | Topology                                                                                             | kicad-happy `LR-001` result                                                          |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `fault-direct-across-rails.kicad_sch` | `Device:LED` directly joins `+3V3` and `GND`                                                         | One “no current-limiting resistor found” finding                                     |
| `control-series-resistor.kicad_sch`   | A fitted `1k` resistor is in series from `+3V3` through the LED to `GND`                             | No `LR-001` finding                                                                  |
| `fault-parallel-resistor.kicad_sch`   | LED remains directly across `+3V3` and `GND`; a `1k` resistor is also placed across those same rails | No `LR-001` finding; the candidate treats the parallel resistor as a current limiter |

Fixture SHA-256 values:

| Fixture                               | SHA-256                                                            |
| ------------------------------------- | ------------------------------------------------------------------ |
| `fault-direct-across-rails.kicad_sch` | `998164b255a1ec4c71a1faf1681366ea0bf3e253cc1a9833d3a6c85b838816b8` |
| `control-series-resistor.kicad_sch`   | `00d7ab8dc51351f400f5599526304ab4576ced2d9cd9f583f093cb37705456c3` |
| `fault-parallel-resistor.kicad_sch`   | `b5fef4b342eccddf9b582ad725ee69aa910b595c92f44042e999c6810459cffd` |

The read-only trial used the MIT-licensed `aklofas/kicad-happy` checkout at
commit `a6bba1add1e18b89e3aa0824b9769ed1d9d79174`. It invoked only the
deterministic schematic analyzer and wrote reports under ignored `build/`:

```sh
HAPPY=/path/to/kicad-happy
OUT=build/cohort-led-resistor
mkdir -p "$OUT"
.venv/bin/python -B -I "$HAPPY/skills/kicad/scripts/analyze_schematic.py" \
  tests/fixtures/design_lint/cohort-led-resistor/fault-direct-across-rails.kicad_sch \
  --no-hierarchy --only-deterministic --output "$OUT/fault.json"
.venv/bin/python -B -I "$HAPPY/skills/kicad/scripts/analyze_schematic.py" \
  tests/fixtures/design_lint/cohort-led-resistor/control-series-resistor.kicad_sch \
  --no-hierarchy --only-deterministic --output "$OUT/control.json"
.venv/bin/python -B -I "$HAPPY/skills/kicad/scripts/analyze_schematic.py" \
  tests/fixtures/design_lint/cohort-led-resistor/fault-parallel-resistor.kicad_sch \
  --no-hierarchy --only-deterministic --output "$OUT/parallel.json"
```

The trial demonstrates review coverage on the simple direct-rail case and a
correct no-finding result on the visible series-resistor control. It also
exposes a topology false negative: the detector accepts a parallel resistor
across the same rails as the LED as if it were in series. This does not measure
electrical behavior or establish whether a current-limiting resistor is
required in every assembly. Repeating all three invocations produced the same
filtered LR-001 summaries.

## Native KiCad source-to-netlist and ERC regression

The same three synthetic inputs are exported twice and checked by the local
`component.led_directly_across_supply_and_return` rule. The direct-rail fault
and parallel-resistor fault each produce one LED finding; the series-resistor
control produces none. Parsed netlists are normalized and compared across
repeated exports. Native ERC is also run twice per case. Each version reports
zero error-severity findings for all three topologies, so the heuristic adds a
distinct review prompt on the direct-rail and parallel-resistor faults. The
series-resistor control remains quiet. ERC warning groups are retained below;
they are repeatable synthetic label/library diagnostics and are not counted as
electrical defects by this experiment.

| KiCad  | Pinned image                                                                                         |
| ------ | ---------------------------------------------------------------------------------------------------- |
| 10.0.0 | `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3` |
| 10.0.5 | `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c` |

Normalized typed ERC evidence (the hash is repeated identically by the second
export):

| KiCad  | Fixture                 | Error groups | Warning groups                              | Normalized ERC SHA-256                                           |
| ------ | ----------------------- | ------------ | ------------------------------------------- | ---------------------------------------------------------------- |
| 10.0.0 | Direct-rail fault       | none         | isolated_pin_label ×2, lib_symbol_issues    | 5e73e5cb0fb526d3a779b80df98577720ac8066313bfb606724abcf8df17645a |
| 10.0.0 | Series-resistor control | none         | isolated_pin_label ×2, lib_symbol_issues ×2 | bc53d468a9d13079eff595159b27ad9cfdf44cbf1cbce8e12bab89af0b4b4609 |
| 10.0.0 | Parallel-resistor fault | none         | lib_symbol_issues ×2                        | 77e4ac8f43689513667b91dbfcfbfbc386e8eabd35aa60a25220b86db295a2f1 |
| 10.0.5 | Direct-rail fault       | none         | isolated_pin_label ×2, lib_symbol_issues    | e0bd7bbb682ae8ac7a33212fbdf9dd7b22e4c3746348aa9f19c91021a642c2be |
| 10.0.5 | Series-resistor control | none         | isolated_pin_label ×2, lib_symbol_issues ×2 | d0e32ead20348aa49fb720887726803319597849950017e06dff728f061721b7 |
| 10.0.5 | Parallel-resistor fault | none         | lib_symbol_issues ×2                        | d25645031b42133275c4e6c69b03ae7a7bc3a329efa306f5af000418a6539fcf |

Reproduce the native fixture lane against the public tooling acceptance
checkout:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_LED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest -q tests/test_led_rail_native_fixture_lane.py -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.led_directly_across_supply_and_return")'
```

CI enables this test in the digest-pinned package acceptance step. The
container mounts the synthetic fixture directory read-only, disables network
access, and writes its command receipt, netlists, and ERC reports under ignored
`build/`. This verifies schematic export, repeatable ERC diagnostics, and the
LED review predicate. It does not establish current, current limiting
elsewhere in the assembly, PCB copper, or hardware behavior.

## Independent output-pin extension

`component.led_directly_driven_from_output` is a separate local review
heuristic. The earlier kicad-happy LR-001 trial did not evaluate output-pin
topology. A separate read-only trial below exercises the cohort's broader
LED-audit classification on the same synthetic output-pin fixtures; it does
not make the cohort report equivalent to the local rule. Three tooling-owned
schematics cover the local predicate, with two more covering a project role
for a custom LED symbol:

| Fixture                                                  | Native topology and expected local rule result                                             | SHA-256                                                            |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------ |
| `fault-direct-output.kicad_sch`                          | Native output pin directly shares an LED terminal; other terminal is `GND`; finding        | `a71215195b1273c29ebbe318d52d32ba7db568a8cb49476ed34bea0252fbdfb2` |
| `control-output-series-return-resistor.kicad_sch`        | Output directly shares an LED terminal; fitted resistor lies in the return leg; no finding | `d64eac25b88d7d355e81f8f05001976f15ea989d9b518086499e30e7ef48ba2c` |
| `fault-output-parallel-resistor.kicad_sch`               | Resistor is parallel to the LED across output and `GND`; finding remains                   | `1c37d1e6c7a70f460f4525f25c1d0ebe89dd8db0cbe8e17b415a15827a9422a0` |
| `fault-custom-direct-output.kicad_sch`                   | Custom `Training:LED_5mm`; unmapped it stays outside the rule, exact role map reports      | `2e2d6909d49c5815c5254aea14125ac6243fba0d45307d875c2563d657bc4f7b` |
| `control-custom-output-series-return-resistor.kicad_sch` | Same custom identity with a fitted return-side series resistor; mapped rule is quiet       | `c5a254ead0887da399cd2ace46db4fde8231711abdb602304eac7e1be68ff047` |

The normalized native netlist contracts for both custom fixtures matched
between the two KiCad versions and on repeated exports:

| Fixture                      | Normalized native contract SHA-256                                 |
| ---------------------------- | ------------------------------------------------------------------ |
| Custom direct-output fault   | `6ed038222748a919bd25f72373c631481d4ba027b200d5eb3bfc000c9787ef5b` |
| Custom series-return control | `c4750bf3b29e57ccb44a9edc951512a45298bf213f96aab2348641b6c324a82a` |

The full native lane exports these five output-pin schematics and the original
three rail-based cases twice on digest-pinned KiCad 10.0.0 and 10.0.5. It
verifies that native output pin types and the custom component's exact `PART_ID`,
symbol, footprint, pin names, and electrical types survive XML netlist parsing;
normalized contracts are repeatable; and the explicit project role map reports
the direct custom-symbol fault while the mapped series-return control stays
quiet. Without that map, the custom symbol stays outside the predicate. For the
parallel-output fixture, the lane also asserts from the native netlist that
`U1.1`, `D1.1`, and `R1.1` share a net and that `D1.2` and `R1.2` share the
other. The synthetic unit tests also cover a series-resistor control on the
output side, non-output or missing pin types, DNP endpoints, stale custom
identity mappings, the same-value unrelated-symbol control, unknown rail
names, stable binding digests, and finding configuration. CLI and MCP parity
use one native-style synthetic netlist and the shared typed service.

Reproduce the pinned native checks:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
KICAD_RUN_NATIVE_LED_RAIL_FIXTURES=1 \
.venv/bin/python -I -m pytest -q tests/test_led_rail_native_fixture_lane.py -m 'design_lint and component_lint and native_kicad'
```

These checks establish the bounded schematic-netlist heuristic only. They do
not establish that current limiting is electrically required, that a resistor
value is suitable, or that the physical board, assembly, or runtime behavior is
correct.

## Read-only kicad-happy LED-audit comparison

On 2026-09-30, the pinned MIT-declared kicad-happy commit
`a6bba1add1e18b89e3aa0824b9769ed1d9d79174` was run twice against the three
output-pin fixtures using its deterministic schematic analyzer. The tested
`analyze_schematic.py` SHA-256 was
`beea21348a0794bd3ce02ea85cb537ff8efe7e63bad70bc7773d7bbe4e484315`, and the
`domain_detectors.py` SHA-256 was
`753b6212198964f02501fc3239305f133efdd89e23250fc6a2525b81451d168b`. Reports
were written under ignored `build/cohort-led-output-review-20260930/`; each
repeated report was byte-identical.

| Fixture                                           | kicad-happy LED-audit result                | First report SHA-256                                               |
| ------------------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------ |
| `fault-direct-output.kicad_sch`                   | `LA-AUD`, `ic_direct`, driver `U1`          | `40704b4fbf8b5f50b47b2582eff8b0133e6985cbec78bf713a7f202887e3f9e1` |
| `control-output-series-return-resistor.kicad_sch` | `LA-AUD`, `resistor_limited`, resistor `R1` | `b0ca7b618bee239748afc7181349943a492719c77bc188af79996600c8dec637` |
| `fault-output-parallel-resistor.kicad_sch`        | `LA-AUD`, `resistor_limited`, resistor `R1` | `602797b1bbdc38fa1172c8d92c8825dee12e070d9e5ad14ed6b7569db4e1f72f` |

The `LA-AUD` classifier distinguishes the direct-drive fault from the
series-return control, but it also labels the parallel-resistor fault
`resistor_limited`. Its one-hop resistor scan does not distinguish a resistor
in series with the LED from one connected in parallel across the LED's same two
nets. The local `component.led_directly_driven_from_output` rule still reports
the parallel case. The cohort report is also coarser: it classifies an IC as
the LED driver but does not identify the native output pin type or bind the
finding to its pin/net evidence. No electrical current, resistor adequacy, or
design intent was established.
The table filters to the LED-audit classifier; each full report also contains
unrelated sourcing, datasheet, and lifecycle findings for the intentionally
sparse synthetic schematic.

## Output-driven LED ERC comparison

LINT-470 compares `component.led_directly_driven_from_output` with native ERC
on the three standard-symbol output fixtures. The direct-output fault and
parallel-resistor fault retain the review finding; the visible series-return
resistor control is quiet. ERC is run twice for each source on both pinned
KiCad versions. Every report has zero error-severity findings and a stable
normalized digest. The warning groups below come from the synthetic fixture's
label/library setup and are retained as context, not treated as electrical
faults.

| KiCad  | Fixture               | ERC error groups | ERC warning groups                           | Normalized ERC SHA-256                                             |
| ------ | --------------------- | ---------------- | -------------------------------------------- | ------------------------------------------------------------------ |
| 10.0.0 | Direct-output fault   | none             | `isolated_pin_label`, `lib_symbol_issues` ×2 | `b16b010572e3b1135f48bba0eeb4977707c53822039e9d59e49286353bd6f282` |
| 10.0.0 | Series-return control | none             | `isolated_pin_label`, `lib_symbol_issues` ×3 | `f18c5e748a8576d0bb7c76bd6d5adbbaf8cc788e443e68686571314202d91e72` |
| 10.0.0 | Parallel-output fault | none             | `lib_symbol_issues` ×3                       | `e518c80d425455998be2c96e4a136fe9d3a5a8dae3132ba3b7ff855b3a1eab34` |
| 10.0.5 | Direct-output fault   | none             | `isolated_pin_label`, `lib_symbol_issues` ×2 | `3924499a73c8af1863255312046afd14249f2e6d6dac0c09c46fadbddec507d6` |
| 10.0.5 | Series-return control | none             | `isolated_pin_label`, `lib_symbol_issues` ×3 | `bad8c7b45c7ce5d7f977938babafbf2b1c41a4f8926eb2e53fb32d4fa57c3b2d` |
| 10.0.5 | Parallel-output fault | none             | `lib_symbol_issues` ×3                       | `738042afb6084a8d9e2dca979fa19f0e28bd4f631e6a3f3e1375259283a4fc12` |

The normalized digest is identical across the first and repeat ERC export for
each row. This is a bounded comparison of three schematic topologies. It does
not prove that a series resistor is required or adequate, that the direct-drive
fault is unsafe in every circuit, or that a mapped current-controlled sink is
valid. The native lane does not use product-board sources.

Run the exact output-driven comparison with:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
KICAD_RUN_NATIVE_LED_RAIL_FIXTURES=1 \
.venv/bin/python -I -m pytest -q tests/test_led_rail_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.led_directly_driven_from_output")'
```

## Explicit current-controlled-sink path

`control-current-sink-output.kicad_sch` and
`control-current-sink-two-channel.kicad_sch` are tooling-owned native source
fixtures with synthetic identities only. U1 directly drives one or two LED K
pins while each LED A pin connects to `+5V`. Without a project-authored path
map, LINT-063 keeps its review prompt. A map that names the exact U1
`PART_ID`, native pin function and electrical type, and each source-to-LED
A-to-K topology suppresses only those exact prompts. A partial two-channel map
covers its one mapped LED while leaving the other channel reviewable. A stale
driver identity, changed pin signature, or reversed LED polarity leaves the
matching review visible in the typed regression tests.

The digest-pinned native lane exports the two-channel schematic with no map,
an exact one-channel map, and a complete two-channel map. The partial-map case
must clear D1's prompt while retaining D2's; both exact KiCad versions repeat
the same parsed netlist evidence for each case.

Fixture SHA-256:

| Fixture                                      | SHA-256                                                            |
| -------------------------------------------- | ------------------------------------------------------------------ |
| `control-current-sink-output.kicad_sch`      | `86affad528ccdb8019d7f88b0c89abc1583be353f6834e6ff01c0beb2d5f3d17` |
| `control-current-sink-two-channel.kicad_sch` | `43531d103ffc0b8c905626b879e065ee12fb5a2078aca8fa2cfa67fbe7677f77` |

The synthetic map tests explicit project metadata and native connectivity; it
does not establish current regulation, safe operating limits, brightness,
component suitability, or physical board behavior. The exact-source export is
registered in the digest-pinned native LED fixture lane.

Reproduce the read-only comparison from the repository root:

```sh
HAPPY=/private/tmp/kicad-happy-lint-trial
OUT=build/cohort-led-output-review-20260930
mkdir -p "$OUT"
for CASE in fault-direct-output control-output-series-return-resistor fault-output-parallel-resistor; do
  for RUN in first repeat; do
    .venv/bin/python -B -I "$HAPPY/skills/kicad/scripts/analyze_schematic.py" \
      "tests/fixtures/design_lint/cohort-led-resistor/$CASE.kicad_sch" \
      --no-hierarchy --only-deterministic --output "$OUT/$CASE-$RUN.json"
  done
done
```
