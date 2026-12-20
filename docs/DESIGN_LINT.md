# Design lint and project review decisions

Design lint finds patterns that merit review in a source-bound KiCad netlist. It
cannot infer whether matching connector pins should share a net. The project
repository owns the pinout, electrical requirements, and decisions about each
finding. Tooling owns the rules and report format.

## Inspect a board-only project

A project with kind `pcb_only` can run the board-rule review lane against a
native validation summary. The summary must bind the current source inventory,
exact KiCad version and image, completed all-severity DRC command, and DRC report.
No schematic netlist is required or inferred.

```sh
python -I -m kicad_tooling.design_lint --root /path/to/checkout \
  --project PROJECT_ID --native-summary build/native/PROJECT_ID/summary.json
```

The lane reviews supported project settings, zone settings, custom DRC rules,
and native DRC configuration. Other configured maps are reported as blocked
until their evidence can be evaluated in this lane. A lint `PASS` covers
these lint checks only. Inspect the separate native status and DRC findings
before making any release decision. Exact ignores and rule overrides follow
the same project-owned policy as schematic-backed projects.

Run the focused regressions with

```sh
python -I -m pytest tests/test_design_lint_board_only_inspection.py \
  tests/test_design_lint_board_only_policy.py tests/test_design_lint_board_only_controls.py \
  tests/test_design_lint_board_only_policy_owners.py -m 'design_lint and pcb_lint'
```

CLI and MCP parity is covered by
`tests/test_design_lint_board_only_parity.py` under `parity_lint`.

## Configure component topology screens

The following screens are off by default. Enable a screen in the project-owned
design-lint policy when its topology is relevant. Use `review` to collect
findings, `block` when the project has reviewed a requirement for the check,
and `off` to record an explicit decision. Each decision requires a reason.
An exact fingerprint ignore applies to one observed finding. Changed evidence
can produce a new fingerprint and reopen review.

For example, a project can enable a fuse bypass screen with

```json
{
  "schema_version": "1",
  "rules": [
    {
      "rule_id": "component.fuse_zero_ohm_bypass",
      "mode": "review",
      "reason": "Review fitted links across protection devices"
    }
  ]
}
```

| Rule                                     | Review prompt                                                  |
| ---------------------------------------- | -------------------------------------------------------------- |
| `component.capacitor_rail_bridge`        | Capacitor across distinct voltage labels                       |
| `component.series_element_rail_bridge`   | Series element across distinct voltage labels                  |
| `component.low_resistance_ground_bridge` | Low resistance between voltage and ground                      |
| `component.low_resistance_rail_bridge`   | Low resistance between distinct voltage labels                 |
| `component.diode_forward_rail_bridge`    | Diode forward-oriented across labelled potentials              |
| `component.inductor_ground_bridge`       | Inductor between voltage and ground                            |
| `component.ferrite_ground_bridge`        | Ferrite between voltage and ground                             |
| `component.fuse_ground_bridge`           | Fuse between voltage and ground                                |
| `component.zero_ohm_ground_bridge`       | Zero-ohm link between voltage and ground                       |
| `component.zero_ohm_rail_bridge`         | Zero-ohm link between distinct voltage labels                  |
| `component.fuse_zero_ohm_bypass`         | Zero-ohm link directly across a fuse                           |
| `component.fuse_low_resistance_bypass`   | Low-value resistor directly across a fuse                      |
| `component.parallel_fuses`               | Fitted fuses sharing both nets                                 |
| `component.antiparallel_diodes`          | Diodes oppositely oriented across the same nets                |
| `component.opposed_series_diodes`        | Diodes sharing like terminals at a private junction            |
| `component.opposed_polarized_capacitors` | Polarized capacitors facing opposite ways across the same nets |

These screens use bounded symbol, population and native connectivity evidence.
Voltage labels and resistance thresholds are screening clues. Intentional
protection, filtering, and bidirectional circuits can match. Review the
schematic, component ratings and operating conditions before blocking a rule.
The screens do not establish PCB copper continuity or manufacturing approval.

For focused regression testing, run

```sh
.venv/bin/python -I -m pytest tests/test_component_topology_dispatch.py \
  tests/test_component_topology_policy.py -m 'design_lint and component_lint'
```

## Review local and global label scope

`schematic.mixed_label_scope` is off by default. Enable `review` to
identify local and global labels with identical text on one sheet. Evidence
includes source hashes, label UUIDs and the sheet occurrence. A shared
spelling can be intentional. Hierarchical labels are outside this check.

## Review similar net-label spellings

`schematic.net_label_typo` is off by default. Enable `review` in project
policy to screen same-scope native labels of at least five characters for
one alphabetic substitution or adjacent transposition. Numeric differences,
generated names and case-only differences are excluded. Similar labels can
be intentional. The check does not infer connectivity.

## Review named single-pin nets

`schematic.named_single_pin_net` prompts for an explicitly named native net
with one reliably assigned fitted physical pin. Generated names, power
symbols, unconnected pins and ambiguous assignments are excluded. Test
points and external connections may legitimately be single-pin nets.
The rule is off by default. Project policy may select `review` or `block`,
or ignore an exact finding with a reason. The check does not establish the required external wiring.

Run the focused synthetic tests with

```sh
.venv/bin/python -I -m pytest tests/test_schematic_named_single_pin_nets.py \
  -m 'design_lint and schematic_lint'
```

The pinned native lane uses `KICAD_RUN_NATIVE_NAMED_SINGLE_PIN_FIXTURES=1`
with `tests/test_schematic_named_single_pin_native.py`.

## Review nearly identical net names

`schematic.net_name_spelling_collision` reports distinct native electrical
net names that differ only by case or surrounding whitespace. Generated
unconnected-pin names are excluded. The finding lists each original name
and its pins so a reviewer can check whether the separation is intentional.

The default is `REVIEW`. Project policy can set the rule to `block` or
`off`, or ignore an individual finding by its fingerprint with a reason.
A changed pin membership changes the evidence and reopens the finding.
The rule does not establish that the nets should be joined. Use an
independently authored connectivity contract when that relationship is known.

Synthetic fault and control schematics exercise the native export on the
pinned KiCad versions. To run the focused deterministic regressions, use

```sh
.venv/bin/python -I -m pytest tests/test_schematic_net_name_collisions.py \
  -m 'design_lint and schematic_lint'
```

The native lane uses `KICAD_RUN_NATIVE_NET_NAME_COLLISION_FIXTURES=1` with
`tests/test_schematic_net_name_collision_native.py`. It requires the
corresponding exact KiCad toolchain.

## Check project-authored thermal-pad via coverage

`pcb.thermal_via_coverage` compares a project's explicit requirement for an
exact component, footprint, pad, net, copper stack, search radius, and minimum
count of connected through-vias with the source-bound native PCB snapshot and
the current schematic netlist. It reports incomplete coverage as `REVIEW` by
default; project policy may select `block` or `off`. A matching native PCB net
is insufficient if the current schematic assigns the pad to a different net.
The minimum counts distinct native via centers. Coincident via records and
their multiplicity cannot increase the count.
Set `minimum_via_spacing_um` to screen all counted via-center pairs against
an inclusive project-authored spacing limit. This screen uses center distances.
Set `minimum_radius_um` to exclude vias closer than the authored inner radius
from the pad center. The inner and outer boundaries are inclusive. This does
not establish whether a via is inside the physical pad outline.
Optional `minimum_via_diameter_um`, `minimum_via_drill_um`, and
`minimum_via_annular_ring_um` screen nominal native dimensions against inclusive
project limits. The annular ring is half the difference between the via diameter
and drill diameter. These limits do not establish fabrication tolerances.
Set `maximum_via_drill_um` to enforce an inclusive upper drill bound as well.
Set `require_layer_specific_via_dimensions` to use the narrowest native copper
land for diameter and annular limits. This requires schema 18 layer widths
for each counted through-via. Missing widths exclude the via from coverage.
Set `minimum_via_spread_um2` to require a minimum convex-hull area of the
counted via centers. Collinear centers have zero area. A hull can cover empty
space and does not establish uniform distribution or heat flow.
Set `maximum_via_link_um` to require the counted centers to form one spatial
group through inclusive pairwise links. Links can be transitive. This is a
placement screen and does not establish a copper path between vias.
Set `inner_via_radius_um` and `minimum_inner_vias` together to require a
minimum number of distinct counted centers in a tighter inclusive radius.
The inner limit must lie within the configured search annulus.
Set `maximum_nearest_via_distance_um` to require at least one counted via
within the inclusive center-to-center distance from the pad. This can detect
a central gap even when the via centroid is centered.
Set `maximum_via_centroid_offset_um` to bound the distance between the pad
center and the mean of distinct counted via centers. The comparison uses exact
integer arithmetic and includes the limit. This measure does not weight vias by
diameter or establish thermal balance.
Set `minimum_occupied_quadrants` to require one through four occupied
board-axis quadrants around the pad center. Only counted via centers contribute.
Centers on either axis do not occupy a quadrant. The screen depends on board
orientation and does not establish uniform spacing or heat flow.
Set `via_aspect_limit` with a reviewed `drill_depth_um` and
`maximum_ratio_milli` to screen nominal drill depth divided by native drill
diameter. A ratio of 5:1 is represented by 5000. The inclusive comparison uses
integer arithmetic. The authored depth must reflect the fabrication process.
Set `required_direct_plane_layers` to require the mapped pad itself to touch
filled copper on its exact net on each listed copper layer. This checks native
pad-to-island contact, not a remote connection through a via or track. It does
not establish the plane's area or thermal performance.
Set `shared_plane_pads` to require each listed fitted pad to touch the same
filled island as the target on every required layer. Matching net names alone
cannot satisfy this check.
Set `minimum_direct_plane_area_um2` to screen the largest directly touched
filled island on each required layer. Hole areas are subtracted. The result
measures the whole island, not its local neck width or thermal resistance.
When combined with `shared_plane_pads`, each shared island must meet the area
minimum itself. Set `require_common_plane_island` to require all mapped peers
to touch one common qualifying island per required layer. Without this option,
each peer may share a different island with the target. Saved evidence retains
the exact shared zone, layer, and island identities.

This rule makes no universal assumption about via counts, radius, heat flow,
current capacity, or thermal adequacy. Projects must state the requirement from
an independently reviewed design basis. The check does not calculate junction
temperature or copper thermal resistance, and a passing report does not prove
fabricated copper continuity or manufacturing suitability. Off-grid, irregular
pad contours and process constraints such as via-in-pad are outside this
predicate.

The fault/control sources are synthetic and tooling-owned. Focus the deterministic
and CLI/MCP checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_thermal_via_coverage.py tests/test_pcb_thermal_via_mcp_parity.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.thermal_via_coverage")'
```

Run the exact native fault/control cases in Docker on the digest-pinned KiCad
10.0.0 and 10.0.5 images with:

```sh
KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_thermal_via_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.thermal_via_coverage")'
```

Native version coverage validates the evidence adapter for those exact tool
images; it does not establish the authored requirement's engineering basis.

## Review separately numbered power rails

`net.numbered_power_rails` finds groups such as `+5V_1`/`5V-2`,
`CH2_VDD`/`CH3_VDD`, and explicitly negative numeric-voltage labels such as
`-5V_1`/`-5.0V-2` or `CH2_-5V`/`CH3_-5.0V`. It asks whether similarly named
rails are meant to share a domain. The finding defaults to `REVIEW`; it never
directs KiCad to join nets. Independently authored project requirements must
state required connectivity, and a reviewer must decide whether a separation
is intentional.

Recognition is intentionally narrow. Numeric suffixes need a separator;
numeric channel prefixes are limited to `P`, `CH`, and `RAIL`; negative
channel-prefix labels need a non-hyphen separator before the minus sign.
Unrecognized aliases such as `VEE1`/`VEE2` and symbolic `V-`, compact forms,
and custom rails remain outside the check. Even a recognized `-5V` label does not prove actual
voltage, source capability, compatible domains, PCB copper, or continuity.
Project policy can set the rule to `block` or `off`, or ignore an exact finding
fingerprint.

Synthetic fault, valid-control, policy, ordering, and common-net regressions
are selectable with:

```sh
.venv/bin/python -I -m pytest tests/test_design_lint_numbered_power_rails.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="net.numbered_power_rails")'
```

The exact native fixture exports a negative-rail fault and same-net control
twice with KiCad 10.0.0 and 10.0.5. It uses the digest-pinned native connector
fixture lane and is described in the
[fixture README](../tests/fixtures/design_lint/negative-numbered-power-rails/README.md).
This confirms the source adapter's supported native versions, not the
electrical intent or value of the heuristic.

## Review incomplete complementary pairs

`bus.complementary_pair_assignment` recognizes bounded pin-function pairs
within one component instance, including Ethernet `TD+`/`TD-`, `TDP`/`TDN`, `RD+`/`RD-`,
and `RDP`/`RDN` spellings. It also recognizes exact USB-C SuperSpeed
`SSTX1/2+/-` and `SSRX1/2+/-` lane names, including `StdA_` and `StdB_`
prefixes; each direction and lane is paired separately. It reports a missing counterpart, an open or
ambiguous assignment, or both pair members assigned to the same schematic net.
It defaults to `review`: Ethernet PHY variants, intentionally unused pairs,
and project-specific naming still need review. The rule does not infer which
connector should attach to which PHY, validate polarity, or establish PCB
routing or continuity. Built-in aliases use the native pin-function inventory
and do not depend on a library symbol ID being present in normalized evidence.
Project-authored aliases remain bound to exact native symbol identities; when
that identity is missing or stale, the project alias map blocks lint for review.

Synthetic tests cover each built-in Ethernet spelling. The exact
KiCad 10.0.0/10.0.5 native fixture includes an open `TDN` fault beside a
complete `TDP`/`TDN` control and a complete receive pair:

```sh
.venv/bin/python -I -m pytest tests/test_design_lint_complementary_pairs.py \
  tests/test_complementary_pair_native_fixture_lane.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.complementary_pair_assignment")'
```

The native export requires the public template checkout and its digest-pinned
toolchain, as described in the
[fixture README](../tests/fixtures/design_lint/complementary-pair-native/README.md).
The same native gate also checks all four indexed USB-C SuperSpeed pairs, with
a TX1 same-net fault and a distinct-net control. Generic `TX1+/TX1-` names and
lane indices outside 1 and 2 remain unclassified.

## Review USB SuperSpeed pin and net-label mismatches

`bus.usb_c_superspeed_lane_label_mismatch` compares explicit `StdA_` and
`StdB_` `SSTX`/`SSRX` lane 1/2 connector functions, and exact U/IC `TX`/`RX`
lane 1/2 functions, with net-label segments that explicitly encode USB or
SuperSpeed direction, lane, and polarity. For example, it can compare an IC
`TX1_P` pin with `USBC0_TX1_P` even when the full net name includes a sheet
path. A mismatch in lane, TX/RX direction, or polarity creates one `REVIEW`
finding for the affected pin. Generic U/IC `TX`/`RX` aliases are considered
only with an explicit USB or SuperSpeed label; generic lane functions on other
references stay quiet. Neutral labels, unsupported lanes, open or multiply
assigned pins, DNP endpoints, and unrecognized labels stay quiet. These names
are clues for review; they do not establish the correct pinout, USB port
identity, lane mapping, USB compliance, routed copper, or physical continuity.
Project policy can set the rule to `block` or `off`, or ignore an exact finding
fingerprint.

Synthetic regressions cover lane swaps, polarity and direction mismatches,
neutral and ambiguous controls, DNP/open/ambiguous boundaries, policy, and
ordering. The exact KiCad 10.0.0/10.0.5 native fixture checks swapped TX1/TX2
labels on connector and IC pin functions beside correct controls,
independently of pair-completeness findings. A CLI/MCP parity case checks that
both surfaces return the same IC-pin finding:

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_superspeed_lane_labels.py -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_superspeed_lane_label_mismatch")'

KICAD_RUN_NATIVE_COMPLEMENTARY_PAIR_FIXTURES=1 .venv/bin/python -I -m pytest tests/test_complementary_pair_native_fixture_lane.py -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_superspeed_lane_label_mismatch")'

KICAD_TEMPLATE_ROOT=/path/to/public/KiCad-Team-Workflow-Template .venv/bin/python -I -m pytest tests/test_design_lint_mcp_parity_usb_ic_lane_labels.py -m 'parity_lint and design_lint and interface_lint'
```

## Review unassigned USB 2.0 data pins

`bus.usb_unconnected_data_pin` recognizes a bounded set of native USB 2.0
D+/D− pin-function aliases when exactly one side of a uniquely identified pair
is unassigned and the other has exactly one net assignment on the same fitted
component. Entirely open pairs and ambiguous role, inventory, or net evidence
are skipped. The finding includes the paired pin and its net. It defaults to
`off`, since a USB-capable part or connector may intentionally leave a data pin
unused. A project can enable `review`, promote the candidate to `block`, or
disable or exactly ignore it. The check does not infer bus membership, pair
endpoints across components, require a connection, or establish PCB routing.
Vendor-specific aliases and USB SuperSpeed pins are outside this rule. See the
[source-hashed native fixture note](../tests/fixtures/design_lint/usb-unconnected-data-native/README.md)
for its explicit no-connect fault and connected control.

```sh
.venv/bin/python -I -m pytest tests/test_unconnected_usb_data.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_unconnected_data_pin")'
```

## Review an open I2C pin beside its assigned pair member

`bus.i2c_unconnected_pin` reports a recognized SDA or SCL pin only when the
same fitted component has exactly one recognized pin for each role, and the
other pin has exactly one net assignment. An entirely open pair is skipped.
The rule defaults to `off` because function names do not prove that the bus is
used or that both directions are required; projects can enable `review`,
promote it to `block`, disable it, or add an exact fingerprint ignore. The
check does not establish pull-up adequacy, endpoint intent, PCB routing, or
external continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/i2c-unconnected-pin-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i2c_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_unconnected_pin")'
```

## Review an open CAN/FDCAN direction pin beside its paired function

`bus.can_unconnected_direction_pin` recognizes bounded CAN/FDCAN TX/RX
function names and reports one unassigned direction only when the same fitted
component and parsed channel have exactly one TX and one RX function, the
native function inventory matches its pin-number inventory, and the other pin
has exactly one net assignment. It skips entirely open channels, DNP
components, incomplete inventories, repeated role pins, and ambiguous
multi-net assignments. The rule defaults to `off` because a
receive-only or transmit-only channel can be intentional; projects can enable
`review`, promote it to `block`, disable it, or add an exact fingerprint
ignore. It does not establish firmware use, endpoint intent, PCB routing, or
physical continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/can-unconnected-direction-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_unconnected_direction_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_unconnected_direction_pin")'
```

## Review an open RS-485 data pin beside its paired role

`bus.rs485_unconnected_data_pin` recognizes bounded D/DI driver-input and
R/RO receiver-output functions on a fitted IC whose native value or symbol
identity explicitly identifies an RS-485 transceiver. It reports one open
role only when the counterpart has one net assignment and the complete native
pin-function inventory matches the pin-number inventory. The rule defaults to
`off` because transmit-only or receive-only operation can be intentional.
Projects can enable `review`, promote the prompt to `block`, disable it, or
ignore an exact finding. It does not establish interface use, firmware behavior,
PCB routing, or physical continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/rs485-unconnected-data-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_unconnected_data_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_unconnected_data_pin")'
```

For exact-native acceptance, set `KICAD_RUN_NATIVE_RS485_UNCONNECTED_DATA_PIN_FIXTURES=1`
and select `tests/test_rs485_unconnected_data_pins_native_fixture_lane.py`.

## Review open UART/USART function pins on partially connected channels

`bus.serial_unconnected_pin` recognizes bounded UART/USART TX/RX pin functions when a pin has no
exported net assignment and another pin on the same fitted component and parsed channel has exactly
one assignment. A channel with no assigned member is skipped, since a function name alone does not
show that the channel is used. The rule defaults to `off`; projects can enable `review`, promote it
to `block`, disable it, or add an exact fingerprint ignore. An open pin may be intentional, so the
finding asks for review and does not require a connection or establish firmware use, endpoint
intent, PCB routing, or continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/serial-peer-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_serial_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_unconnected_pin")'
```

## Review open SPI data pins on partially connected channels

`bus.spi_unconnected_data_pin` recognizes bounded MOSI/MISO-family pin functions on fitted U/IC
references. It reports an unassigned data pin only when another data pin on that same IC and parsed
channel has exactly one net assignment. Entirely open channels, DNP parts, connector references,
unsupported functions, and ambiguous assignments are skipped. The rule defaults to `off`; projects
can enable `review`, promote it to `block`, disable it, or add an exact fingerprint ignore. A
one-way SPI device may intentionally leave a data direction unused, so the finding asks for review
and does not require a connection or establish firmware use, endpoint intent, PCB routing, or
continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/spi-unconnected-data-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_spi_unconnected_data_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_unconnected_data_pin")'
```

`bus.spi_unconnected_clock_pin` recognizes bounded SPI clock functions on fitted U/IC references. It
reviews an open clock only when another clock, data, or chip-select pin on that same component and
parsed channel has one unambiguous net assignment. Entirely open channels, DNP parts, connector
references, unsupported functions, and ambiguous assignments are skipped. The default is `off`;
project policy can enable review, promote it to block, disable it, or ignore an exact finding. An
unused clock can be intentional, so this does not require a connection or establish firmware use,
endpoint intent, PCB routing, or continuity. See the
[source-hashed native fault and control](../tests/fixtures/design_lint/spi-unconnected-clock-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_spi_unconnected_clock_pin.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_unconnected_clock_pin")'
```

## Review an open SPI chip-select on an active channel

`bus.spi_unconnected_chip_select` reports an unassigned chip-select function
on a fitted U/IC only when another recognized clock, data, or select pin on the
same component and parsed SPI channel has exactly one net assignment. The
candidate and its active-peer pins are bound to the current native netlist.
Incomplete IC pin inventory, DNP parts, all-open channels, activity on another
channel, and multiply assigned pins are skipped. Other references keep the
existing bounded name-only prompt. The default is `review`; project policy can
promote it to `block`, turn it off, or ignore an exact finding fingerprint.
This is evidence that one channel has assignments, not proof that the open
select is required, that firmware uses SPI, or that the path reaches a device.

```sh
.venv/bin/python -I -m pytest tests/test_spi_unconnected_chip_select.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_unconnected_chip_select")'

KICAD_RUN_NATIVE_SPI_UNCONNECTED_CHIP_SELECT_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_spi_unconnected_chip_select_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_unconnected_chip_select")'
```

The native fault leaves `NSS` open while `MOSI` is assigned; the control
connects both pins. The
[fixture note](../tests/fixtures/design_lint/spi-unconnected-chip-select-native/README.md)
records source hashes, expectations, and digest-pinned KiCad 10.0.0/10.0.5 images.

## Reconcile findings against a source-bound baseline

Use the [source-bound finding reconciliation guide](DESIGN_LINT_RECONCILIATION.md)
to compare current design-lint findings with a reviewed source baseline,
reconcile dispositions, and refresh evidence. It keeps heuristic candidates,
contract mismatches, coverage gaps, and native diagnostics distinct.

## Compare STM32 CubeMX and KiCad pin assignments

`mcu.stm32_cubemx_pin_map` compares a project-authored pin map with the
source-bound native KiCad netlist and a repository-local CubeMX `.ioc` file.
For every package pin, the project must either map the exact CubeMX port pin to
an exact KiCad symbol pin, net, and accepted CubeMX `Signal`/`GPIO_Label`, or
exclude that package pin with a reason. The `basis` field should identify the
reviewed MCU pinout used to establish the package-to-symbol mapping.

```json
{
  "design_lint": {
    "stm32_pin_maps": [
      {
        "id": "main-mcu",
        "basis": "Reviewed STM32F103 package pin table, revision 1",
        "reference": "U1",
        "expected_symbol": "MCU_ST_STM32F1:STM32F103C8Tx",
        "expected_part": "STM32F103C8T6",
        "ioc_path": "firmware/controller.ioc",
        "package_pins": ["PA0", "PB6", "PB7", "PA13"],
        "pins": [
          {
            "port_pin": "PA0",
            "symbol_pin": "10",
            "expected_net": "USER_BUTTON",
            "accepted_ioc_signals": ["GPIO_Input"],
            "accepted_ioc_gpio_labels": ["BUTTON"]
          },
          {
            "port_pin": "PB6",
            "symbol_pin": "42",
            "expected_net": "I2C_SCL",
            "accepted_ioc_signals": ["I2C1_SCL"],
            "accepted_ioc_gpio_labels": ["SCL"]
          },
          {
            "port_pin": "PB7",
            "symbol_pin": "43",
            "expected_net": "I2C_SDA",
            "accepted_ioc_signals": ["I2C1_SDA"],
            "accepted_ioc_gpio_labels": ["SDA"]
          }
        ],
        "exclusions": [
          {
            "port_pin": "PA13",
            "reason": "Reserved for the reviewed SWD debug interface"
          }
        ]
      }
    ]
  }
}
```

The example values are illustrative; use the selected part's reviewed package
table and the project's actual KiCad symbol. Cross-name aliases are explicit
accepted values. Generic CubeMX GPIO functions require an explicit label
expectation, which can say that the label must be absent. The checker does not
infer pin functions or merge similarly named nets. It hashes the `.ioc` bytes
into the report and ignore fingerprint, so a source change creates fresh
evidence. The bounded parser accepts physical-pin keys with CubeMX
alternate-function suffixes, including hyphenated names and escaped spaces;
duplicate or conflicting keys for one physical pin remain explicit errors. If
two different suffixed keys normalize to the same physical pin, the scan blocks
coverage rather than choosing whichever `Signal` appeared last.

Without a map, a fitted component whose value or symbol contains `STM32`
receives a default `REVIEW` prompt to confirm whether CubeMX applies and whether
the project needs a map. DNP components do not prompt. This name-based discovery
is bounded and can miss other MCU families or nonstandard identities. For a
configured map, a missing file, duplicate assignment, conflicting suffixed keys
for one physical pin, unsupported pin key, or source change during inspection
blocks comparison. An exact mismatch is
`REVIEW` by default and supports the project `block`, `off`, and exact-ignore
decisions.

This comparison checks agreement among the project-authored expectation, the
native schematic netlist, and selected IOC fields. It cannot prove that the
authored pin map matches the actual silicon, inspect compiled firmware, or
establish PCB routing and off-board behavior. Synthetic service and CLI/MCP
parity cases pass, and the valid control plus schematic-net and CubeMX-signal
drift fixtures export repeatably on pinned KiCad 10.0.0 and 10.0.5. These
native regression lanes do not run ERC or DRC. See the
[native fixture record](../tests/fixtures/design_lint/stm32-pin-map-native/README.md).

## Review direct MOSFET gate drive

`component.mosfet_gate_direct_drive` can flag a supported fitted MOSFET whose
gate shares one native net with another fitted output-capable pin. It defaults
to `off`: an external gate resistor is not always needed, and this schematic
pattern cannot show driver impedance, switching performance, or PCB continuity.
Enable `review` in the project's `design_lint.rules` only when the prompt is
useful for that project. The
[native fixture note](../tests/fixtures/design_lint/mosfet-gate-native/README.md)
documents the tooling-owned direct-drive and series-resistor cases.

## Review an LED directly spanning positive rail and return

`component.led_directly_across_supply_and_return` reviews a fitted exact
`Device:LED` whose two native net assignments directly bridge a recognized
positive rail and return. This is a topology prompt to check polarity, the
driver, and any current-limiting or assembly-level protection. It does not
claim that every LED requires a resistor, determine current or resistor
adequacy, or prove PCB copper and physical continuity. It defaults to `review`
and supports project `block`, `off`, and exact-fingerprint ignore decisions.
Custom, addressable, multi-die, incomplete-pin, and unrecognized-rail cases are
outside the predicate. The
[synthetic native record](../tests/fixtures/design_lint/cohort-led-resistor/README.md)
compares the direct-rail fault, a series-resistor control, and a parallel
resistor fault with repeatable ERC reports on pinned KiCad 10.0.0 and 10.0.5.

```sh
.venv/bin/python -I -m pytest tests/test_led_rail_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.led_directly_across_supply_and_return")'
```

## Review a two-pin LED whose terminals share one net

`component.two_pin_led_same_net` reviews an exact fitted `Device:LED`, or a
custom LED matched by the project's exact `component_role_map`, when both native
pins are assigned to the same schematic net. A custom binding must match
PART_ID, symbol, footprint, and the complete native pin number, function, and
electrical-type inventory. That assignment provides no voltage difference
across the LED in the netlist, but the prompt does not establish component
behavior, current, footprint mapping, PCB connectivity, or physical population.
The rule defaults to `review` and supports project `block`, `off`, and
exact-fingerprint ignore decisions. Unmapped or stale custom identities, DNP,
open, ambiguous, incomplete, and multi-pin LEDs remain unclassified. The
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-leds/README.md)
contains stock and exactly mapped custom same-net faults and separate-net
controls, with source hashes and the exact KiCad 10 native lane.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_leds.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_led_same_net")'
```

## Review a two-pin buzzer whose terminals share one net

`component.two_pin_buzzer_same_net` reviews an exact fitted `Device:Buzzer`
whose two native pins resolve to the same schematic net. The assignment
provides no voltage difference across the buzzer in the netlist. The prompt
does not establish buzzer behavior, current, footprint mapping, physical
connectivity, or assembly state. It defaults to `review` and supports project
`block`, `off`, and exact-fingerprint ignore decisions. DNP, open, ambiguous,
incomplete, multi-pin, and other buzzer identities remain unclassified. The
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-buzzers/README.md)
contains a same-net fault and separate-net control, with source hashes and the
exact KiCad 10 native lane.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_buzzers.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_buzzer_same_net")'
```

## Review a two-pin speaker whose terminals share one net

`component.two_pin_speaker_same_net` reviews an exact fitted
`Device:Speaker` when its two native pins are both assigned to the same
schematic net. The netlist shows no voltage difference between those
terminals. The review prompt does not establish speaker behavior, amplifier
compatibility, footprint mapping, PCB connectivity, or physical population.
It defaults to `review` and supports project `block`, `off`, and
exact-fingerprint ignore decisions. Crystal, ultrasonic, custom, open,
ambiguous, incomplete, multi-pin, and DNP identities remain unclassified. The
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-speakers/README.md)
contains the same-net fault and separate-net control, with source hashes and
the exact KiCad 10 native lane.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_speakers.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_speaker_same_net")'
```

## Review a two-pin battery whose terminals share one net

`component.two_pin_battery_same_net` reviews an exact fitted `Device:Battery` or a custom battery
matched by the project's exact `component_role_map` when its two native pins resolve to the same
schematic net. A custom binding must match PART_ID, symbol, footprint, and the complete native pin
number, function, and electrical-type inventory. The netlist shows no voltage difference across the
source. The prompt asks whether the battery is intentionally bypassed or a power connection is
missing; it does not establish source behavior, polarity, footprint mapping, PCB connectivity, or
assembly state. It defaults to `review` and supports project `block`, `off`, and exact-fingerprint
ignore decisions. DNP, open, ambiguous, incomplete, multi-pin, and unmapped or stale custom battery
identities remain unclassified. The
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-batteries/README.md)
contains the same-net fault and separate-net control, with source hashes and
the exact KiCad 10 native lane.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_batteries.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_battery_same_net")'
```

## Review a two-pin DC motor whose terminals share one net

`component.two_pin_motor_same_net` reviews an exact fitted `Motor:Motor_DC`
symbol or a custom motor matched by the project's exact `component_role_map`
when both native pins are assigned to one schematic net. A custom binding must
match PART_ID, symbol, footprint, and complete native pin number, function,
and electrical-type inventory, with two passive pins. The netlist shows no
voltage difference across the motor. The prompt does not establish motor
behavior, driver compatibility, footprint mapping, PCB connectivity, or
assembly state. It defaults to `review` and supports project `block`, `off`,
and exact-fingerprint ignore decisions. Alternate, unmapped or stale custom,
open, ambiguous, incomplete, multi-pin, and DNP identities remain
unclassified. The
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-motors/README.md)
contains the same-net fault and separate-net control, with source hashes and
the exact KiCad 10 native lane.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_motors.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_motor_same_net")'
```

## Review a two-pin solar cell whose terminals share one net

`component.two_pin_solar_cell_same_net` reviews an exact fitted `Device:Solar_Cell` when its two
native pins are assigned to one schematic net. The prompt defaults to `review`, because a test short
or measurement setup may be intentional. It supports project `block`, `off`, and exact-fingerprint
ignore decisions. Alternate, custom, open, ambiguous, incomplete, multi-pin, and DNP symbols remain
unclassified. The schematic does not establish cell output, polarity, illumination, footprint
mapping, PCB connectivity, or assembly state. See the
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-solar-cells/README.md) for source
hashes and exact-version native checks.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_solar_cells.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_solar_cell_same_net")'
```

## Review a two-pin thermocouple whose leads share one net

`component.two_pin_thermocouple_same_net` reviews exact fitted
`Device:Thermocouple`, `Device:Thermocouple_Alt`, and
`Device:Thermocouple_Block` symbols when both native pins are assigned to the
same schematic net. The
[official Device library](https://kicad.github.io/symbols/Device.html) lists
these three identities as thermocouple symbols. This prompt defaults to
`review` and supports project `block`, `off`, and exact-fingerprint ignore
decisions. It does not establish temperature measurement, cold-junction
compensation, sensor suitability, instrumentation grounding, polarity,
footprint mapping, PCB connectivity, or assembly state. See the
[synthetic fixture record](../tests/fixtures/design_lint/two-pin-thermocouples/README.md)
for source hashes and the pinned native fixture boundary.

```sh
.venv/bin/python -I -m pytest tests/test_two_pin_thermocouples.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_thermocouple_same_net")'
```

## Review a transformer winding whose terminals share one net

`component.transformer_winding_same_net` reviews the exact
`Transformer:TRANSF1` symbol when either winding group, pins 1/2 or pins 3/4,
shares one native schematic net. It does not assign functional roles to the
windings.
The pin groups are bounded to the official
[KiCad 10.0.5 symbol definition](https://gitlab.com/kicad/libraries/kicad-symbols/-/blob/10.0.5/Transformer.kicad_symdir/TRANSF1.kicad_sym).
The prompt defaults to `review` and supports project `block`, `off`, and
exact-fingerprint ignore decisions. Other transformer identities, incomplete
or ambiguous pin inventories, open pins, and DNP parts are not classified.
The finding does not establish transformer operation, isolation rating,
winding polarity, physical connectivity, PCB copper continuity, or assembly
state. See the
[synthetic fixture record](../tests/fixtures/design_lint/transformer-windings/README.md)
for source hashes and exact-version native checks.

```sh
.venv/bin/python -I -m pytest tests/test_transformer_winding_same_net.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.transformer_winding_same_net")'
```

## Review a net shared by both supported transformer winding groups

`component.transformer_winding_groups_share_net` emits a REVIEW finding when
the exact `Transformer:TRANSF1` symbol's verified 1/2 and 3/4 winding groups
both touch one native schematic net. The finding shows the shared net and the
specific pins from each winding. It does not infer whether galvanic isolation
is required or approved; an intentional common connection can be handled by
the project's lint policy or a fingerprint-specific ignore.

Only a fitted four-pin `Transformer:TRANSF1` with complete, unambiguous native
net assignments is included. Other transformer symbols, open pins, extra pins,
and DNP parts are outside this check. The schematic result does not establish
physical isolation or PCB continuity. See the
[synthetic transformer fixture record](../tests/fixtures/design_lint/transformer-windings/README.md)
for the fault and valid control.

```sh
.venv/bin/python -I -m pytest tests/test_transformer_winding_same_net.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.transformer_winding_groups_share_net")'
```

## Review exact mapped transformer winding groups

Projects with custom transformer symbols can author an exact winding map for a
specific component reference. `component.transformer_winding_map_mismatch`
reviews a stale map when its `PART_ID`, value, symbol, footprint, complete pin
inventory, pin functions, electrical types, DNP state, or single native net
assignments differ from the source-bound native netlist.
`component.mapped_transformer_winding_groups_share_net` reviews a native net
that touches pins assigned to multiple mapped sides. Both rules default to
`review`; the project can choose `block`, `off`, or a finding-specific ignore.
The map records a project-reviewed interpretation, and does not independently
establish the part manufacturer's pinout or require galvanic isolation.

Place the reviewed map inside the project's `design_lint` policy in
`project.json`. This partial example uses placeholder identities; copy the
exact value, symbol, footprint, PART_ID, pin functions, and electrical types
from that project's approved component records:

```json
{
  "design_lint": {
    "transformer_winding_map": {
      "basis": "Reviewed project pinout record ABC-001 rev A",
      "requirements": [
        {
          "id": "TX1_WINDINGS",
          "reference": "T1",
          "expected_value": "Example transformer",
          "expected_symbol": "ProjectLibrary:ExampleTransformer",
          "expected_footprint": "FootprintLibrary:ExamplePackage",
          "expected_part_id": "approved-part-id",
          "basis": "Reviewed project pinout record ABC-001 rev A",
          "sides": [
            {
              "id": "primary",
              "pins": [
                {"number": "1", "function": "PRI_A", "electrical_type": "passive"},
                {"number": "2", "function": "PRI_B", "electrical_type": "passive"}
              ]
            },
            {
              "id": "secondary",
              "pins": [
                {"number": "3", "function": "SEC_A", "electrical_type": "passive"},
                {"number": "4", "function": "SEC_B", "electrical_type": "passive"}
              ]
            }
          ]
        }
      ]
    }
  }
}
```

Only exact mapped references with a complete, unambiguous native identity and
pin inventory are considered. The map must state every pin's function and
electrical type, and it cannot map the built-in `Transformer:TRANSF1` symbol,
which already has stock pin-group checks. A shared side net may be intentional;
the rule cannot prove transformer operation, PCB continuity, component rating,
physical assembly, or isolation suitability. See the
[synthetic fixture record](../tests/fixtures/design_lint/transformer-winding-map-native/README.md)
for fault/control sources and exact-version native coverage.

```sh
.venv/bin/python -I -m pytest tests/test_transformer_winding_map.py \
  tests/test_design_lint_mcp_parity_transformer.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.mapped_transformer_winding_groups_share_net")'
```

## Review split return pins on one component

`component.repeated_return_pin_function` emits a configurable REVIEW when at
least two recognized ground or return pins on one fitted non-connector
component each have one native net assignment and those nets differ. It can
surface a possible split-return connection that is not apparent from neutral
net names. Separate analog, digital, chassis, or isolated return domains may
be intentional, so the finding never requires them to be joined. Open,
ambiguous, DNP, unknown-function, and connector cases are excluded; connector
return rules handle connectors. Project policy can set `block` or `off`, or
ignore the exact fingerprint. The native schematic evidence does not establish
PCB continuity, external bonding, or physical isolation. See the
[synthetic fixture record](../tests/fixtures/design_lint/component-return-pin-domains/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_component_return_pin_domains.py \
  -m 'design_lint and return_path_lint and design_lint_rule(rule_id="component.repeated_return_pin_function")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest -q \
  tests/test_verify_component_return_pin_domains.py \
  -m 'design_lint and component_lint and return_path_lint and template_checkout and design_lint_rule(rule_id="component.repeated_return_pin_function")'
```

The project-gate slice carries the same default REVIEW through `verify` and
`check_all`, checks the synthetic netlist and project-policy digests, and
covers common-return and DNP controls plus project REVIEW/BLOCK/OFF and an
exact-fingerprint ignore. Its native schematic fault/control pair uses
`KICAD_RUN_NATIVE_COMPONENT_NAMED_RETURN_PIN_FIXTURES=1`; this confirms the
exported pin assignments on the pinned KiCad versions, not PCB continuity.

## Review split IC supply inputs with matching voltage labels

`component.same_voltage_power_inputs_split` is an opt-in REVIEW prompt for a
fitted U/IC component with a complete native pin inventory. It requires at
least two distinct recognized supply functions on `power_in` pins, one net
assignment per pin, different net names, and the same supported explicit
positive-voltage value in those labels. For example, VDD on `+3V3` and VDDIO
on `3.3V` is reviewable when a project enables the rule. Filtering and
intentional separate domains remain valid; the prompt never requires a tie.
Net labels do not establish actual voltage, source validity, current capacity,
or PCB continuity. Project policy may enable review, block, or off. See the
[synthetic fixture record](../tests/fixtures/design_lint/same-voltage-power-input-split/README.md)
for the fault/control source hashes and exact-version native fixture.

```sh
.venv/bin/python -I -m pytest tests/test_component_same_voltage_power_input_domains.py \
  -m 'design_lint and component_lint and power_lint and design_lint_rule(rule_id="component.same_voltage_power_inputs_split")'
```

## Review repeated signal pins on one component

`component.repeated_signal_pin_assignment_divergence` is an opt-in REVIEW
prompt for a fitted non-connector component with complete pin-function
metadata. It groups explicit signal pins by exact normalized native function
and electrical type, then reports groups whose uniquely assigned pins use
different schematic nets. This can expose a split duplicate interface pin
that is not covered by the repeated supply/return checks. Separate channels,
alternate modes, and deliberate isolation can be valid, so the rule is off by
default and never says the pins must be tied. It excludes connectors, DNP
parts, generic or incomplete pin metadata, power/return/shield functions, and
open or ambiguous assignments. The netlist does not establish PCB continuity
or the component's internal behavior. Project policy can enable REVIEW, promote
the finding to `block`, or ignore its exact fingerprint. See the
[synthetic fixture record](../tests/fixtures/design_lint/repeated-signal-pin-functions/README.md)
and the
[exact native fault/control pair](../tests/fixtures/design_lint/repeated-signal-pin-functions-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_component_repeated_signal_pins.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.repeated_signal_pin_assignment_divergence")'
```

The exact native adapter lane runs on KiCad 10.0.0 and 10.0.5 during package
acceptance and the rule-scoped prerelease gate:

```sh
KICAD_RUN_NATIVE_COMPONENT_REPEATED_SIGNAL_PIN_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_component_repeated_signal_pins.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.repeated_signal_pin_assignment_divergence")'
```

## Review unassigned repeated signal pins on one component

`component.repeated_signal_pin_unassigned` is an opt-in REVIEW prompt for a
fitted non-connector component with complete native pin-function metadata. It
groups explicit signal pins by exact normalized function and electrical type,
then reports a group when at least one pin has a unique net assignment and
another has none. A multi-net ambiguous pin suppresses the group. Separate
channels, alternate modes, and intentionally unused pins can be valid, so the
rule is off by default and never requires the pins to be tied. It excludes
connectors, DNP parts, incomplete metadata, and power, return, shield, generic,
or unsupported functions. Native unconnected-pin evidence does not establish
why the pin is open, PCB continuity, or internal component behavior. Project
policy can enable REVIEW, promote the finding to `block`, or ignore its exact
fingerprint. See the
[typed regression fixture](../tests/design_lint_fixtures/repeated_signal_pin_functions.py)
and
[native fault/control pair](../tests/fixtures/design_lint/repeated-signal-pin-unassigned-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_component_repeated_signal_pin_unassigned.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.repeated_signal_pin_unassigned")'
```

The exact native adapter lane runs on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_COMPONENT_REPEATED_SIGNAL_PIN_UNASSIGNED_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_component_repeated_signal_pin_unassigned.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.repeated_signal_pin_unassigned")'
```

## Review project-mapped stateful connector contacts

`connector.stateful_contact_topology_mismatch` checks a mechanical connector
contact only when the project supplies its exact identity and source-backed
contact map. Without the map, the tool does not infer switch contacts from
audio-jack names, symbol text, or pin numbers. For each mapped fitted part, it
checks the native symbol, value, footprint, PART_ID, and complete pin inventory.
Each mapped stateful pair must have two distinct, unambiguous schematic net
assignments; a single net permanently bypasses the physical contact.

Add an entry under `design_lint` in the project's `tests/contract.json` after
reviewing its exact part datasheet and symbol pin mapping:

```json
{
  "design_lint": {
    "connector_stateful_contact_map": {
      "schema_version": "1",
      "basis": "Reviewed synthetic audio-jack contact table, revision 1",
      "requirements": [
        {
          "id": "headphone-jack-contact-state",
          "reference": "J1",
          "expected_symbol": "Synthetic:AudioJack_2Contact",
          "expected_value": "Synthetic Audio Jack",
          "expected_footprint": "Synthetic:AudioJack_2Contact",
          "expected_part_id": "SYNTH-AUDIO-JACK-001",
          "native_pin_numbers": ["1", "2"],
          "contact_pairs": [
            {
              "id": "tip-normal-contact",
              "first_pin": "1",
              "second_pin": "2",
              "closed_when": "plug_removed",
              "source_basis": "Reviewed contact table, row 1"
            }
          ]
        }
      ]
    }
  }
}
```

With this map, tying J1.1 and J1.2 to one native net produces a review finding;
separate assigned nets are the valid control. A missing or ambiguous pin
assignment and a stale identity map are also review findings. The rule defaults
to `review` when mapped and supports project `block`, `off`, and exact-ignore
decisions. `off` findings remain visible with `RULE_OFF` disposition. Omit a
contact pair from the map when the project intentionally leaves it unused.
This schematic check does not prove the contact's mechanical behavior, PCB
copper continuity, or first-article continuity. The
[synthetic fault/control fixtures](../tests/fixtures/design_lint/stateful-connector-contacts/README.md)
show the bounded topology check.

## Review serial TX/RX pins on one net

`bus.serial_tx_rx_same_net` can find a fitted component whose uniquely assigned
native TX and RX pins for one recognized UART/USART channel share one
schematic net. The rule defaults to `off` because single-wire, half-duplex,
loopback, and other project-specific serial topologies can be intentional.
Enable `review` only when the prompt helps your project; an exact finding can
also be ignored with a reason.

The check skips DNP components, open or multiply assigned pins, ambiguous
multiple TX/RX functions, and differently indexed channels. It uses native
exported pin functions and net assignments. It cannot establish the intended
serial topology, physical continuity, external wiring, transceiver behavior,
or firmware configuration. Tooling-owned fault and full-duplex control
schematics are exported repeatedly on digest-pinned KiCad 10.0.0 and 10.0.5
images; see the
[fixture note](../tests/fixtures/design_lint/serial-tx-rx-same-net/README.md).

### Serial TX/RX pin and net-label direction review

`bus.serial_tx_rx_label_mismatch` compares fitted U/IC TX/TXD and RX/RXD
functions with explicit UART/USART labels on matching channel names. An
opposite role produces a configurable `review` finding; projects can promote
it to `block`, turn it `off`, or ignore one exact finding. Generic TX/RX
labels, cross-prefix or different-channel aliases, connectors, DNP parts, and
open, multiply assigned, or inventory-inconsistent pins remain unclassified.
Endpoint labels can use different naming conventions, so this finding asks
for review and does not establish the authoritative pin map or required
topology. The synthetic fault/control exports repeat with clean ERC on
digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture note](../tests/fixtures/design_lint/serial-tx-rx-label-mismatch/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_serial_tx_rx_label_mismatch.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_tx_rx_label_mismatch")'

KICAD_RUN_NATIVE_SERIAL_TX_RX_LABEL_MISMATCH_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_serial_tx_rx_label_mismatch_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.serial_tx_rx_label_mismatch")'
```

### Serial signal pins assigned directly to named rails

`bus.serial_signal_on_named_rail` reviews a fitted U/IC UART/USART TX/TXD or
RX/RXD pin when its single native net assignment has a recognized supply-like
or return-like label. It requires a unique bounded function, complete native
pin inventory, fitted state, and one assignment. The default is `review`;
intentional rail straps can be ignored exactly or configured per project.

Pin function and net label are clues, not an authored connection requirement
or proof of an electrical defect or potential. The check skips connectors,
DNP parts, open and ambiguous assignments, incomplete inventories, indexed or
vendor-specific function names, and does not assess PCB copper or physical
continuity. A synthetic GND fault and matching-label control export twice with
clean ERC on digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture note](../tests/fixtures/design_lint/serial-tx-rx-label-mismatch/README.md).

`bus.serial_tx_outputs_share_net` adds a separate opt-in review when TX/TXD
functions on two fitted ICs share one net but native pin types do not already
show two output drivers for ERC to report. It skips incomplete or ambiguous
assignments and excludes connector pins. A single transmitter feeding several
receivers is a valid control. Shared tri-state, half-duplex, or other
project-specific nets can still be intentional, so this rule defaults to
`off`. It does not infer driver behavior or protocol requirements. Its
synthetic fault and one-to-two receiver control both pass native ERC without
errors on the digest-pinned KiCad 10.0.0 and 10.0.5 lanes; see the
[fixture note](../tests/fixtures/design_lint/serial-tx-output-sharing/README.md).

`bus.spi_chip_select_inputs_share_net` adds an opt-in review when input-typed
SPI chip-select pins on multiple fitted ICs share one assigned schematic net.
It uses bounded native function aliases, fitted state, pin inventory, unique
net assignments, and native pin types; a single controller output driving one
device stays quiet. Broadcast selection can be intentional, so the rule
defaults to `off`. It does not infer device behavior, SPI role, active polarity,
or required topology. Its synthetic shared-select fault and separate-select
control both pass native ERC without errors on the digest-pinned KiCad 10.0.0
and 10.0.5 lanes; see the
[fixture note](../tests/fixtures/design_lint/spi-shared-chip-select/README.md).

`bus.spi_data_outputs_share_net` adds a separate opt-in review when MISO/SDO/CIPO
function pins on multiple fitted ICs share one exact schematic net and native
types do not already show two output drivers for ERC to report. Native input
pins are receivers and do not count; ambiguous assignments and incomplete pin
inventories are skipped. Tri-state shared MISO buses can be intentional, so
the rule defaults to `off`. It does not infer bus membership, device role, or
select coordination. Its synthetic fault and one-device control pass native
ERC without errors on the digest-pinned KiCad 10.0.0 and 10.0.5 lanes; see the
[fixture note](../tests/fixtures/design_lint/spi-shared-data-outputs/README.md).

`bus.spi_clock_control_data_same_net` adds an opt-in review when a fitted
device's bounded SCK/SCLK or chip-select function pin shares one exact native
net with a MOSI/SDI/COPI or MISO/SDO/CIPO data pin on the same indexed SPI
channel. It requires each pin in the native component inventory with one
unambiguous net assignment. The rule skips DNP, connector, duplicate-role,
open, cross-channel, and inventory-inconsistent cases. Two explicit native
output types are left to ERC; missing type evidence stays `unknown`. A device
can intentionally multiplex these signals, so the rule defaults to `off` and
does not infer its configured mode or required topology. It covers clock or
select to data combinations; MOSI/MISO shorts remain with the more specific
`bus.spi_data_input_output_same_net` rule. The synthetic fault and separate-net
control pass native ERC without errors on KiCad 10.0.0 and 10.0.5; see the
[fixture note](../tests/fixtures/design_lint/spi-clock-control-same-net/README.md).

`bus.spi_clock_chip_select_same_net` separately reviews one fitted IC whose
bounded SCK/SCLK and chip-select function pins share one exact native net on
the same optional SPI channel. It requires both pins in the native component
inventory with one unambiguous net assignment. DNP, connector, duplicate-role,
open, cross-channel, and inventory-inconsistent cases are skipped; two
explicit native output types are left to ERC, while missing type evidence
remains `unknown`. The default is `off` because these function names cannot
establish device configuration and the signals may be intentionally
multiplexed. The source-hashed synthetic fault and separate-net control both
pass native ERC on KiCad 10.0.0 and 10.0.5; see the
[fixture note](../tests/fixtures/design_lint/spi-clock-control-same-net/README.md).

Select the SPI clock/chip-select check with:

```sh
.venv/bin/python -I -m pytest tests/test_spi_clock_chip_select_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_clock_chip_select_same_net")'

KICAD_RUN_NATIVE_SPI_CLOCK_CONTROL_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_spi_clock_control_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_clock_chip_select_same_net")'
```

Select this rule's fast and exact-native checks with:

```sh
.venv/bin/python -I -m pytest tests/test_spi_clock_control_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_clock_control_data_same_net")'

KICAD_RUN_NATIVE_SPI_CLOCK_CONTROL_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_spi_clock_control_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_clock_control_data_same_net")'
```

## Explore the rule catalog

List all packaged rules, their implementation theme and source owner, default
mode, predicate, supported evidence, and limitations without selecting a
project or native run:

```sh
kicad-team design-lint --catalog --format text
kicad-team design-lint --catalog --format json
```

The read-only MCP tool `list_design_lint_rules` returns the same typed catalog.
Use this view before adding project overrides; `review`, `block`, and `off`
are explicit project decisions, and the rule metadata states what each check
can and cannot establish.
The catalog currently contains 442 active rules.

### Review separate return domains across different connector interfaces

`connector.return_domains_across_interfaces` is a default-REVIEW cue for fitted
connectors with different nonempty native values and footprints. It reports
when explicit native passive return-function pins on at least two connectors
each have one exact assignment and those assignments use different nets. For
example, it can surface `USB_GND`, `UART_0V`, and `RS485_RETURN` for review
together. Check the approved connector pinouts and grounding requirements; the
finding does not say those domains should be common, bonded, or isolated.

The check skips DNP connectors, missing or ambiguous assignments, incomplete
pin identity evidence, non-passive pin types, and returns already grouped by
`net.numbered_returns`. Exact value/footprint peers remain with
`connector.footprint_named_return_assignment_divergence`. A project can set
this rule to `off` or `block`, or ignore one exact fingerprint. Intentional
galvanic isolation, analog/digital partitioning, shielding, or independent
supplies should be recorded in project-owned policy or explicitly
dispositioned. A schematic net assignment does not establish PCB copper
continuity, off-board wiring, or physical isolation.

Run its focused synthetic and CLI/MCP parity checks, then its exact-version
native export lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_across_interfaces.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.return_domains_across_interfaces")'

.venv/bin/python -I -m pytest -q \
  tests/test_design_lint_mcp_parity_cross_interface_return_domains.py \
  -m 'design_lint and connector_lint and return_path_lint and parity_lint and design_lint_rule(rule_id="connector.return_domains_across_interfaces")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.return_domains_across_interfaces")'
```

The synthetic fault/control sources, exact hashes, and native version boundary
are in the tooling-owned
[fixture record](../tests/fixtures/design_lint/connector-return-domains-native/README.md).

### Review generic power-input pins left open across connector peers

`connector.generic_peer_power_input_all_open` is a default-off review cue for
fitted connector aliases with the exact same reviewed `PART_ID`, value,
footprint, complete pin inventory, and matching native pin function and
electrical-type metadata. It prompts only when a generic native `power_in` pin
is open on every compared peer and a different pin has one exact shared net.
This bounded similarity is a clue to inspect the approved pinout; it cannot
tell which power or return pins must be common, and it does not prove board
copper continuity. A project can explicitly select `review`, `block`, or
`off`, or ignore one exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, and exact-native slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_all_open.py \
  tests/test_design_lint_determinism_connector_generic_power_input_all_open.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_input_all_open.py \
  tests/test_verify_connector_generic_power_input_all_open.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_input_all_open")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_all_open_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_input_all_open")'
```

The native synthetic fault/control schematics are digest-pinned and exported
twice with the exact KiCad 10.0.0 and 10.0.5 Docker images. This validates the
native netlist metadata used by the clue; it does not establish a connector
pinout or PCB continuity. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-input-all-open-native/README.md)
for the source boundary and fault/control construction.

### Review unanchored generic power-input pins left open across connector peers

`connector.generic_peer_power_input_all_open_unanchored` is a separate,
default-off review cue for fitted connector aliases with an exact reviewed
`PART_ID`, matching value and footprint, complete pin inventory, and matching
native pin metadata. It prompts when a generic native `power_in` pin is open
on every compared peer and no other pin supplies an exact common-net anchor.
This is a weaker similarity clue than the anchored rule. It cannot tell which
power pins must connect or share a domain, and it does not prove PCB copper
continuity. Projects can explicitly select `review`, `block`, or `off`, or
ignore one exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, and exact-native slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_all_open_unanchored.py \
  tests/test_design_lint_determinism_connector_generic_power_input_all_open_unanchored.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_input_all_open_unanchored.py \
  tests/test_verify_connector_generic_power_input_all_open_unanchored.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_input_all_open_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_all_open_unanchored_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_input_all_open_unanchored")'
```

The native synthetic fault/control schematics are digest-pinned and exported
twice with the exact KiCad 10.0.0 and 10.0.5 Docker images. This confirms
native metadata and unanchored net assignments only. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-input-all-open-unanchored-native/README.md)
for fixture construction and evidence limits.
The project-gate regression also confirms that `verify` and `check_all` retain
this REVIEW candidate while connector review coverage is still undeclared; it
checks the connected-peer control, the catalog-default OFF mode, project
REVIEW/BLOCK/OFF choices, and exact-fingerprint ignore behavior. The coverage
block remains a separate requirement-coverage result.

### Review all-open generic power-output pins across connector peers

`connector.generic_peer_power_output_all_open` is a default-off review cue for
fitted connector aliases with the same exact `PART_ID`, matching value,
footprint, complete pin inventory, and matching native pin metadata. It prompts
when a generic `power_out` pin is open on every compared peer and a different
pin has one exact shared net. The shared anchor gives comparison context; it
does not establish that the target contact is required or identify its net.
Projects can choose `review`, `block`, or `off`, or ignore an exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, and exact-native
slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_all_open.py \
  tests/test_design_lint_determinism_connector_generic_power_output_all_open.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_output_all_open.py \
  tests/test_verify_connector_generic_power_output_all_open.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_output_all_open")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_all_open_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_output_all_open")'
```

The native synthetic fault/control schematics are digest-pinned and exported
twice with exact KiCad 10.0.0 and 10.0.5 Docker images. This validates native
metadata and schematic assignments only; it does not establish intended
connector wiring or PCB continuity. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-output-all-open-native/README.md).

### Review unanchored generic power-output pins across connector peers

`connector.generic_peer_power_output_all_open_unanchored` is a default-off
review cue for fitted connector aliases with the same exact `PART_ID`, matching
value, footprint, complete pin inventory, and matching native pin metadata. It
prompts when a generic `power_out` pin is open on every compared peer and no
other pin provides an exact common-net anchor. This is a weaker similarity
clue than the anchored rule and adds grouped review context alongside the
per-pin open-power prompt; it does not add independent defect evidence or
identify a required net. Projects can choose `review`, `block`, or `off`, or
ignore an exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, project-gate, and
exact-native slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_all_open_unanchored.py \
  tests/test_design_lint_determinism_connector_generic_power_output_all_open_unanchored.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_output_all_open_unanchored.py \
  tests/test_verify_connector_generic_power_output_all_open_unanchored.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_output_all_open_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_all_open_unanchored_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_output_all_open_unanchored")'
```

The native synthetic fault/control schematics are digest-pinned and exported
twice with the exact KiCad 10.0.0 and 10.0.5 Docker images. This validates
native pin metadata and open target assignments only; it does not establish
connector intent or PCB copper continuity. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-output-all-open-unanchored-native/README.md).

### Review partially open generic power-input pins across connector peers

`connector.generic_peer_power_input_open_outlier` defaults to REVIEW for
fitted connector aliases with the same exact `PART_ID`, matching value,
footprint, complete pin inventory, and matching native pin metadata. It
prompts when a generic `power_in` pin is assigned to one exact net on some
peers and open on others, while a different pin is on one exact common net
across that peer group. The shared anchor and peer assignment are comparison
evidence only; this rule cannot tell whether the open contact is required or
which net it should use. It complements the per-pin unconnected-power prompt
with grouped context and does not add independent evidence that aliases must
match. Projects can select `block` or `off`, or ignore one exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, and exact-native
slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_open_outlier.py \
  tests/test_design_lint_determinism_connector_generic_power_input_open_outlier.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_input_open_outlier.py \
  tests/test_verify_connector_generic_power_input_open_outlier.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_input_open_outlier")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_open_outlier_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_input_open_outlier")'
```

The digest-pinned synthetic fault/control schematics are exported twice with
exact KiCad 10.0.0 and 10.0.5 Docker images. This validates the native
metadata consumed by the heuristic, not the intended pinout or physical
continuity. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-input-open-outlier-native/README.md).

### Review partially open generic power-input pins without a peer anchor

`connector.generic_peer_power_input_open_outlier_unanchored` is a separate,
default-off review cue for fitted connector aliases with the same exact
`PART_ID`, matching value and footprint, complete pin inventory, and matching
native pin metadata. It prompts when a generic `power_in` pin is assigned to
one exact net on some peers and open on another, all assigned peers use that
same net, and no other pin supplies an exact common-net anchor. The per-pin
unconnected-power check already reports the open endpoint; this rule adds peer
assignment context. It does not show that the open pin is required or should
use the assigned net. Projects can choose `review`, `block`, or `off`, or
ignore one exact finding.

Run the focused synthetic and CLI/MCP slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_open_outlier_unanchored.py \
  tests/test_verify_connector_generic_power_input_open_outlier_unanchored.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_input_open_outlier_unanchored.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_input_open_outlier_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_input_open_outlier_unanchored_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_input_open_outlier_unanchored")'
```

The native synthetic fault/control schematics are digest-pinned and exported
twice with the exact KiCad 10.0.0 and 10.0.5 Docker images. This verifies
native metadata and schematic assignments only. Reviewer effort remains
unmeasured. The project-gate regression applies an explicit REVIEW policy and
checks that `verify` and `check_all` preserve the finding, its fully assigned
control, the catalog's default-off behavior, BLOCK/OFF overrides, and exact
fingerprint ignores. See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-input-open-outlier-unanchored-native/README.md).

### Review partially open generic power-output pins across connector peers

`connector.generic_peer_power_output_open_outlier` defaults to REVIEW for
for fitted connector aliases with the same exact `PART_ID`, matching value,
footprint, complete pin inventory, and matching native pin metadata. It
prompts when a generic `power_out` pin is assigned to one exact net on some
peers and open on others, while a different pin is on one exact common net
across that peer group. The peer difference is a review clue only: this rule
cannot tell whether the open contact is required, which net it should use, or
whether connector aliases must match. Projects can select `review`, `block`,
or `off`, or ignore one exact finding.

Run the synthetic, cross-process deterministic, CLI/MCP, and exact-native
slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_open_outlier.py \
  tests/test_verify_connector_generic_power_output_open_outlier.py \
  tests/test_design_lint_determinism_connector_generic_power_output_open_outlier.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_output_open_outlier.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_output_open_outlier")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_open_outlier_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_output_open_outlier")'
```

The digest-pinned synthetic fault/control schematics are exported twice with
exact KiCad 10.0.0 and 10.0.5 Docker images. The exports validate native
metadata consumed by the heuristic, not connector requirements or PCB copper.
See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-output-open-outlier-native/README.md).

### Review partially open generic power-output pins without a peer anchor

`connector.generic_peer_power_output_open_outlier_unanchored` is a separate,
default-off review cue for fitted connector aliases with the same exact
`PART_ID`, matching value and footprint, complete pin inventory, and matching
native pin metadata. It prompts when a generic `power_out` pin is assigned to
one exact net on some peers and open on another, all assigned peers use that
same net, and no other pin supplies an exact common-net anchor. The existing
per-pin unconnected-power check already reports the open endpoint; this rule
adds peer assignment context. It cannot determine whether the open contact is
required or should use the assigned net. Projects can choose `review`,
`block`, or `off`, or ignore one exact finding.

Run the focused synthetic and CLI/MCP slices with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_open_outlier_unanchored.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_output_open_outlier_unanchored.py \
  tests/test_verify_connector_generic_power_output_open_outlier_unanchored.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.generic_peer_power_output_open_outlier_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_generic_power_output_open_outlier_unanchored_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_power_output_open_outlier_unanchored")'
```

The synthetic fault/control schematics are digest-pinned and exported twice
with exact KiCad 10.0.0 and 10.0.5 Docker images. They verify exported pin
metadata and schematic assignments only. Reviewer effort remains unmeasured.
See the
[synthetic fixture notes](../tests/fixtures/design_lint/connector-generic-power-output-open-outlier-unanchored-native/README.md).
The project-gate regression also replays catalog default-off, project review,
block, off, and exact-fingerprint ignore through verify and check_all;
connector coverage remains UNDECLARED until the project authors its pinout
and connectivity requirements.

### Review generic peer contacts left open across connector families

`connector.generic_peer_pin_all_open` is an opt-in review cue for a generic
passive or signal contact that is open across exact-symbol peers, or across
cross-symbol peers with matching native `PART_ID`, value, footprint, complete
pin inventory, and per-pin metadata. It requires another pin that is assigned
to the same exact single net on every compared peer. Source-matched peer
groups partition the comparison when present. The rule remains OFF by
default: repeated symbols and a common anchor do not establish that an open
contact needs a connection or that the connectors share an electrical role.
Project policy can select REVIEW, BLOCK, or OFF and can ignore an exact
source-bound finding. It does not infer a net, ground domain, or PCB continuity.

The project-gate suite exercises opt-in behavior through both `verify` and
`check_all`, plus the default-OFF, connected-control, BLOCK/OFF, and
exact-fingerprint ignore cases:

```sh
.venv/bin/python -I -m pytest tests/test_verify_connector_generic_peer_pin_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.generic_peer_pin_all_open")'
```

The catalogued native connector lane runs repeatable synthetic schematic
exports against the digest-pinned KiCad 10.0.0 and 10.0.5 images:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ci_hosted_connector_returns.py::test_peer_pin_assignments_and_offboard_scope \
  -m 'design_lint and connector_lint and interface_lint and native_kicad'
```

### Review unanchored open contacts across connector aliases

`connector.footprint_peer_pin_unanchored_open_outlier` is an opt-in prompt
for a generic pin that is assigned to one exact net on some fitted,
metadata-matched connector peers and left open on another, when no other pin
has a common assigned net. Similarity is only a clue: it cannot determine
whether ports are equivalent, whether the contact should connect, or which
ground or supply domain it belongs to. The rule defaults to `off`; a project
can select `review` or `block`, keep it off, or ignore an exact finding.

The check skips ambiguous or split assigned nets, all-open pins, meaningful
pin functions, incomplete pin inventories or metadata, DNP parts, and
PART_ID-bearing components. The existing unanchored scope-coverage prompt may
also appear when the project's connector map is incomplete. Keep the two
decisions separate: this is a heuristic review cue, while an approved
connector pinout or grounding contract states the required connectivity.
Native schematic assignments do not establish PCB copper continuity.

`connector.footprint_peer_pin_all_open_unanchored` reviews a generic contact
that is open across at least two metadata-matched connector aliases when no
other pin has one common assigned net. It complements the anchored all-open
rule while keeping the lower-confidence case separate. Equal symbol metadata,
value, footprint, and pin inventory do not establish equal electrical roles,
a required connection, or intentional isolation. The heuristic defaults to
`off` and supports project `review`, `block`, and exact-fingerprint ignores.
An approved pinout or project connectivity contract remains the authority for
known requirements.

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_unanchored_all_open.py \
  tests/test_design_lint_mcp_parity_connector_unanchored_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_all_open_unanchored")'

KICAD_TEMPLATE_ROOT=/path/to/public-template-checkout .venv/bin/python -I -m pytest \
  tests/test_verify_connector_footprint_peer_unanchored_all_open.py \
  -m 'template_checkout and design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_all_open_unanchored")'

KICAD_RUN_NATIVE_FOOTPRINT_UNANCHORED_ALL_OPEN_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_unanchored_all_open_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_all_open_unanchored")'
```

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_unanchored_open.py \
  tests/test_connector_footprint_peer_unanchored_open_parity.py \
  tests/test_verify_connector_footprint_peer_unanchored_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_unanchored_open_outlier")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_peer_unanchored_assignments.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_unanchored_open_outlier")'
```

### Review generic peer contacts open without an anchor

`connector.generic_peer_pin_all_open_unanchored` prompts when at least two
fitted connectors use the exact same native symbol, have complete identical
pin inventories, and expose the same generic pin function and supported
passive or signal electrical type, while that pin is open on every peer and
no other pin is assigned to one exact common net across the comparison group.
Current source-matched peer-assignment groups partition the comparison;
without them, the check compares the fitted exact-symbol peers together.

This low-confidence heuristic defaults to `off`. Similar connector symbols do
not prove that their ports have the same purpose or that an open pin needs a
connection. The finding does not label the pin as power, ground, or signal,
does not require separate assigned signals to be joined, and does not prove
PCB copper continuity. A project can opt into `review`, promote it to `block`
after validating its use, keep it `off`, or ignore an exact source-bound
finding. A reviewed connector pinout or grounding contract remains the source
of required connectivity. The native netlist does not tell this heuristic
whether an open contact has an intentional no-connect marker, so either a
marked or unmarked open can produce a prompt.

Add an explicit project override to `tests/contract.json` (or the project's
equivalent contract):

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "connector.generic_peer_pin_all_open_unanchored",
        "mode": "review",
        "reason": "Review generic contacts across this connector family"
      }
    ]
  }
}
```

The synthetic fault/control schematics and their exact source hashes are
recorded in the
[fixture README](../tests/fixtures/design_lint/generic-peer-pin-all-open-unanchored-native/README.md).
The project-gate regression also proves the explicit opt-in reaches both
`verify` and `check_all`, while the catalog default stays off and a connected
target-pin control stays quiet. Select the fast, project-gate, parity, and
pinned-native checks with:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest \
  tests/test_connector_peer_pin_all_open_unanchored.py \
  tests/test_verify_connector_generic_peer_pin_all_open_unanchored.py \
  tests/test_design_lint_mcp_parity_connector_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.generic_peer_pin_all_open_unanchored")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_UNANCHORED_CONNECTOR_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_connector_peer_pin_all_open_unanchored_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_pin_all_open_unanchored")'
```

### Review named signal contacts open without an anchor

`connector.footprint_named_signal_all_open_unanchored` reviews an explicitly
named native signal pin (`input`, `output`, bidirectional, tri-state, or
open-collector/emitter) that is open on every fitted connector alias when no
other pin provides a common assigned-net anchor. It excludes generic names,
supply/return functions, power pins, DNP parts, PART_ID-bearing parts, and
incomplete or mismatched metadata. Without an anchor there is less evidence
that the peers are comparable, so this separate prompt defaults to `off`;
projects may opt into `review` or `block` and may ignore an exact source-bound
finding. It does not establish a missing connection or infer that the pins
should be tied.

The tooling-owned native fault has different assigned nets on the peers'
other contact and leaves the named signal open. The control assigns that
signal on both peers, also without a common anchor. Both source hashes and
limitations are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-named-signal-unanchored-all-open-native/README.md).
The fast, parity, and exact-version checks are:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_all_open_unanchored.py \
  tests/test_connector_footprint_all_open_candidate_evidence.py \
  tests/test_design_lint_mcp_parity_named_signal_unanchored_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_named_signal_all_open_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_all_open_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_signal_all_open_unanchored")'
```

### Review named passive contact splits without an anchor

`connector.footprint_named_passive_assignment_divergence_unanchored` creates
a default-off review prompt when fitted connectors with matching native value,
footprint, complete pin inventory, and per-pin metadata assign an explicitly
named passive contact to different exact nets, while every assigned pin in
the same peer scope differs. The source-bound scan must show one exact net per
peer, at least two distinct assignments, and no common-net anchor. It excludes
generic, supply, and return names; non-passive electrical types; open or
ambiguous assignments; incomplete or mismatched metadata; DNP parts; and
`PART_ID`-bearing parts.

Connector similarity cannot determine whether the contact roles are the same
or whether the different nets are intentional. Projects may opt into `review`
or `block`, leave the rule `off`, or ignore an exact source-bound finding. The
prompt does not recommend joining nets and does not establish PCB copper
continuity. A reviewed connector pinout or connectivity requirement remains
the source of required connectivity.

The tooling-owned fault and control sources, source digests, and limitations
are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-named-passive-unanchored-divergence-native/README.md).
Select the fast, parity, and exact-version checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_passive_unanchored_divergence.py \
  tests/test_connector_footprint_named_passive_unanchored_divergence_parity.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_named_passive_assignment_divergence_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_passive_unanchored_divergence_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_passive_assignment_divergence_unanchored")'
```

### Review split return pins across similar connector peers

`connector.footprint_named_return_assignment_divergence` prompts when fitted
connector peers with distinct native symbols share the same exact value and
footprint, complete pin inventory, and matching nonempty pin metadata, while an
explicit passive return pin is assigned to different exact nets. A common-net
anchor on another pin does not suppress this clue. The check excludes DNP and
`PART_ID` components and requires one unambiguous net assignment per peer.

This is a default-REVIEW heuristic so a likely split-return regression remains
visible without treating the nets as required to be common. Similar connector
metadata and return names do not establish that the ports share a ground
domain; separate return nets can represent deliberate isolation. Projects can
choose `block` or `off`, or ignore an exact source-bound finding. The rule
never recommends joining nets and does not establish PCB copper continuity.
An approved connector pinout or grounding contract remains the authority for a
required connection.

The same split-return fault and common-return control also run through both
project gates, `verify` and `check_all`. The regression verifies that a
project-selected REVIEW remains visible while connector coverage stays
`UNDECLARED`; a quiet common-return control does not close that coverage gap.
Run that integration slice against a separate public template checkout with:

```sh
KICAD_TEMPLATE_ROOT=/path/to/public-template-checkout .venv/bin/python -I -m pytest \
  tests/test_verify_connector_named_return_divergence.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.footprint_named_return_assignment_divergence")'
```

The two-peer and three-peer native fault/control cases, their source digests,
and limitations are documented in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-named-return-divergence-native/README.md).
The three-peer fault assigns each `GND` pin to a separate net while all three
second pins share a common anchor, so the regression covers a larger peer group
without relying on the absence of other shared connections.

A separate native regression for `connector.repeated_pin_function` covers a
three-peer return group where J1.1 and J2.1 are assigned to `GND` and J3.1 is
open. The grouped REVIEW evidence includes the open pin, and the common-return
control stays quiet. This is evidence that the existing role comparison can
surface a missing peer assignment; it does not establish that all similar
connectors should share a return.
The same rule groups supported supply-function categories across different
connector symbols. A synthetic USB, serial, and RS-485 fault with split
`VBUS` assignments produces a peer review; the common-`VBUS` control clears
that power-input cue. This is why the cross-interface `VBUS` scenario does
not need a duplicate lint rule. The native fixture details and source digests
are in the
[cross-interface connector fixture record](../tests/fixtures/design_lint/connector-return-domains-native/README.md).
The same split/common cases also pass through `verify` and `check_all`: the
fault reaches the project gate as an open REVIEW finding, while the common-net
control clears this peer prompt. Both keep the empty connector-requirement
coverage visible as `UNDECLARED`; the heuristic does not replace an authored
pinout or domain requirement.
The same fault/control netlists also exercise the finding through `verify` and
project CI. Without an authored connector review, both cases remain blocked
for `UNDECLARED` coverage; the control only demonstrates that this rule stays
quiet. Their source digests and integration-test limits are in the
[verify/CI fixture record](../tests/fixtures/design_lint/connector-three-peer-open-return-gate/README.md).
Select the synthetic, CLI/MCP, and Docker checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_return_divergence.py \
  tests/test_connector_footprint_named_return_divergence_parity.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_named_return_assignment_divergence")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_return_divergence_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_return_assignment_divergence")'
```

### Review named signal splits without a common anchor

`connector.footprint_named_signal_assignment_divergence_unanchored` adds an
opt-in review prompt when fitted connector aliases have exact matching value,
footprint, complete pin inventory, and native per-pin metadata, while an
explicitly named signal pin is assigned to different exact nets on the peers
and no assigned pin provides a common-net anchor. Supported native signal
types are input, output, bidirectional, tri-state, open-collector, and
open-emitter. Generic names, supply and return roles, open or ambiguous target
assignments, incomplete metadata, DNP parts, and `PART_ID`-bearing parts are
excluded.

Without an anchor, matching connector identity is weaker evidence that these
contacts serve the same interface. Two USB or serial connectors can be
independent ports with intentionally separate signal nets, so the rule defaults
to `off`. Projects may choose `review`, `block`, or `off`, and may ignore an
exact source-bound candidate. The rule asks for an interface pinout review; it
does not prove the nets should be joined or establish PCB copper continuity.
An approved connector pinout or project connectivity requirement remains the
authority for required connections.

The tooling-owned fault and common-net control, with source digests, are
recorded in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-named-signal-unanchored-divergence-native/README.md).
Select the synthetic, CLI/MCP, and exact-version Docker checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_unanchored_divergence.py \
  tests/test_connector_footprint_named_signal_unanchored_divergence_parity.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_named_signal_assignment_divergence_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_signal_assignment_divergence_unanchored")'
```

### Review unanchored connector power inputs with different voltage labels

`connector.footprint_distinct_voltage_power_input_unanchored` is a default-off
review prompt for matching connector peers whose same explicit `power_in`
contact is assigned to different, supported positive-voltage labels, such as
`+3V3` and `5V`, while no other pin in the peer scope provides a common-net
anchor. It requires fitted symbols with distinct native symbol IDs, exact
value and footprint matches, complete identical pin inventories, matching
nonempty function and electrical-type metadata, one exact assignment per
peer, and a current source-matched peer scope when one applies.

The voltage text is review context, not a measurement or requirement. It does
not prove the actual rail values, source identity, current capacity, or that the
separate inputs are wrong or should be joined. Same-voltage splits remain with
`connector.footprint_same_voltage_power_input_unanchored`; anchored splits
remain with `connector.footprint_named_power_input_assignment_divergence`.
For this synthetic custom-alias case, the broader
`connector.repeated_pin_function` rule stays quiet, so this adds a distinct
voltage-context review cue. That demonstrates complementary heuristic coverage;
it does not confirm an electrical defect or establish production prevalence.
Keep it off until a project wants this review question. Projects may choose
`review`, `block`, or `off`, and may ignore an exact source-bound finding.

The tooling-owned native source pair and hashes are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-distinct-voltage-power-input-native/README.md).
Select its synthetic, CLI/MCP, and exact-version Docker cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_distinct_voltage_power_input.py \
  tests/test_connector_footprint_distinct_voltage_power_input_parity.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_distinct_voltage_power_input_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_distinct_voltage_power_input_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_distinct_voltage_power_input_unanchored")'
```

### Review unanchored named power inputs outside voltage-specific categories

`connector.footprint_named_power_input_assignment_divergence_unanchored` is a
default-off review prompt when matching fitted connector aliases assign the
same explicit native `power_in` pin to different exact nets, while no other
pin in the current peer scope has a common-net assignment. It requires
distinct native symbols, exact value and footprint, complete identical pin
inventories, matching nonempty pin functions and electrical types, and one
unambiguous assignment per peer. A current source-matched peer group is used
when declared.

The rule leaves cases covered by the more specific voltage-label checks with
those checks: fully recognized equal-voltage labels use
`connector.footprint_same_voltage_power_input_unanchored`, and fully recognized
distinct positive-voltage labels use
`connector.footprint_distinct_voltage_power_input_unanchored`. It reviews
other split labels, such as `SOURCE_DOMAIN_ALPHA` and `SOURCE_DOMAIN_BETA`,
whose actual voltages cannot be derived by those bounded checks. Labels do not
prove potential, source identity, or that the inputs should be joined. Separate
sources, switching, filters, and isolation can all be intentional. The rule
does not establish PCB copper continuity or off-board wiring; an approved
pinout or project-authored connectivity requirement remains authoritative.

The tooling-owned synthetic fault/control and their source digests are recorded
in the
[fixture README](../tests/fixtures/design_lint/connector-footprint-named-power-input-unanchored-divergence-native/README.md).
The exact-native lane covers both two-peer and three-peer split faults with
shared-net controls for each peer count.
Select its predicate, CLI/MCP parity, and exact-version Docker cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_input_unanchored_divergence.py \
  tests/test_connector_footprint_named_power_input_unanchored_divergence_parity.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_named_power_input_assignment_divergence_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_input_unanchored_divergence_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_power_input_assignment_divergence_unanchored")'
```

### Review unanchored named power inputs left open across connector peers

`connector.footprint_named_power_input_open_outlier_unanchored` adds a
default-REVIEW prompt when matching fitted connector aliases have complete matching
inventories and native metadata, an explicit non-generic `power_in` contact
assigned to one exact net on at least one peer and left open on another, and
no common exact-net assignment anywhere in the peer scope. It uses the current
source-matched peer group when one is declared. The anchored named power-input
open rule owns cases with a common-net pin.

This is a heuristic review cue, not a connection requirement. Connector
similarity cannot prove that connectors share a power domain or that an open
contact must be connected. Projects may choose `off` or `block`, or ignore an
exact source-bound finding. Generic pins, recognized supply and return names,
all-open groups, ambiguous assignments, split assignments on the partially
open contact, incomplete metadata, DNP parts, and `PART_ID`-bearing parts are
excluded. The diagnostic does not establish PCB copper continuity.

The tooling-owned two-peer and three-peer native fault/control cases and their
source hashes are recorded in the [fixture README][lint-462-fixture]. The
three-peer fault connects two matching inputs to one net and leaves the third
open, while keeping each peer's other pin on a distinct net; its control joins
all three named inputs. This checks peer-group scaling without asserting that
the corresponding real ports should share a supply. Mocked `verify` and
`check_all` regressions confirm that the default finding survives both project
gates and that their common-net control stays quiet.
Select the focused synthetic, parity, project-gate, and exact-version Docker
checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_input_unanchored_open.py \
  tests/test_connector_footprint_named_power_input_unanchored_open_parity.py \
  tests/test_verify_connector_named_power_input_open.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_named_power_input_open_outlier_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_power_input_open_outlier_unanchored")'
```

### Review unanchored named power outputs left open across connector peers

`connector.footprint_named_power_output_open_outlier_unanchored` adds the
parallel REVIEW prompt for an explicit non-generic native `power_out` contact
assigned to one exact net on some matching fitted connector aliases and left
open on another, with no common exact-net anchor in the compared peer scope.
It requires complete identical pin inventories and matching nonempty native
pin metadata. A current source-matched peer group scopes the comparison when
available. The anchored named power-output rule owns opens where another pin
provides a common-net anchor.

This is a heuristic review cue, not a connection requirement. Similarity does
not establish shared power intent, required connections, or PCB copper
continuity. The rule defaults to `review`; projects may select `block` or
`off` and may ignore an exact source-bound finding. Generic functions,
recognized supply and return names, all-open groups, ambiguous or split target
assignments, incomplete evidence, DNP parts, and `PART_ID`-bearing parts are
excluded. See the [synthetic fixture README][lint-463-fixture].

Select the focused synthetic, parity, and exact-version Docker checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_output_unanchored_open.py \
  tests/test_verify_connector_footprint_named_power_output_unanchored_open.py \
  tests/test_connector_footprint_named_power_output_unanchored_open_parity.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_named_power_output_open_outlier_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_output_unanchored_open_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_power_output_open_outlier_unanchored")'
```

### Review unanchored named power-output splits across connector peers

`connector.footprint_named_power_output_assignment_divergence_unanchored` is
a default-off review cue for fitted connector aliases whose same explicit,
non-generic `power_out` pin has different exact net assignments, with no
common-net assigned pin anywhere in the peer scope. The scan requires distinct
native symbols, matching nonempty value and footprint, complete identical pin
inventories, and matching nonempty pin functions and electrical types. It uses
a current source-matched peer scope when one is declared.

The rule detects a review opportunity; it does not assert that the power pins
should be connected. Separate inputs, switched rails, and isolation can be
intentional. Projects can opt into REVIEW, BLOCK, or OFF and can ignore an
exact source-bound finding. Missing or inconsistent metadata, open or
ambiguous assignments, generic or recognized supply/return functions, DNP
components, and `PART_ID`-bearing components are excluded. Schematic net
assignments do not prove PCB copper continuity or off-board wiring.

The synthetic fault/control pair and source digests are in the
[fixture README][lint-466-fixture]. Focus the portable and Docker checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_output_unanchored_divergence.py \
  tests/test_connector_footprint_named_power_output_unanchored_divergence_parity.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_named_power_output_assignment_divergence_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_power_output_unanchored_divergence_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_power_output_assignment_divergence_unanchored")'
```

### Review unanchored named signal opens across connector peers

`connector.footprint_named_signal_open_outlier_unanchored` prompts when an
explicit, non-generic native signal pin is assigned to one exact net on some
matching fitted connector aliases and open on another, with no common exact-net
anchor in the compared peer scope. The eligible native types are input,
output, bidirectional, tri-state, open-collector, and open-emitter. Complete
identical pin inventories and matching nonempty native pin metadata are
required. A current source-matched peer group scopes the comparison when
available.

This is a default-off review clue: connector similarity does not prove that
the interfaces should match or that the open signal must connect. A common-net
anchor leaves the case to the existing anchored named-open rules. Generic,
supply, return, passive, power, all-open, ambiguous, incomplete, DNP, and
`PART_ID`-bearing cases are excluded. The rule does not establish PCB copper
continuity or off-board wiring. See the
[synthetic fault/control README][lint-464-fixture].

Select the focused synthetic, CLI/MCP parity, and exact-version Docker checks:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_unanchored_open.py \
  tests/test_connector_footprint_named_signal_unanchored_open_parity.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_named_signal_open_outlier_unanchored")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_named_signal_open_outlier_unanchored")'
```

### Review generic function metadata across exact-part connector peers

The rule connector.footprint_peer_pin_function_metadata_incomplete emits a
configurable REVIEW when fitted connector symbols have distinct native
identities but the same nonempty PART_ID, value, footprint, and complete pin
inventory, and one pin's function is generic (such as Pin_2) on one peer but
meaningful on another. Function and electrical-type metadata must be complete,
every electrical type must match across peers, exactly one pin function may
differ, the target pin must have one exact common net assignment, and a
separate meaningful-function pin must provide a common-net anchor.

This is a symbol-metadata consistency cue. It does not validate the approved
part pinout, decide which function is correct, require target connectivity, or
prove PCB copper continuity. Missing identity or metadata, DNP peers,
incomplete inventories, identical native symbols, multiple mismatches,
different electrical types, split/open target assignments, and missing anchors
stay quiet. Project policy can promote, disable, or exactly ignore a finding.
The synthetic fault/control sources and exact-version native exports are
recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-function-metadata-native/README.md).

Select the focused synthetic, CLI/MCP parity, and Docker checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_function_metadata.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_function_metadata.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_function_metadata_incomplete")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_function_metadata_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_function_metadata_incomplete")'
```

### Review metadata-divergent open pins across exact-part connector peers

The rule `connector.footprint_peer_pin_metadata_open_part_id` emits a
configurable REVIEW when distinct fitted connector symbols share a nonempty
`PART_ID`, value, footprint, and complete pin inventory, and exactly one pin
differs in native function or electrical type. At least one peer must assign
that pin to the same exact net while another leaves it open. A separate pin
with matching meaningful metadata and a common assignment anchors the review.

This is a heuristic that points out an inconsistency worth checking against the
approved pinout and project connector contract. It does not require the open
pin to connect, choose a net, prove the peers are the same physical part, or
establish PCB copper continuity. Matching metadata, fully open or assigned
targets, split or ambiguous assignments, DNP peers, incomplete evidence, and
missing anchors stay quiet. Project policy supports `block`, `off`, and
exact-fingerprint ignores.

The tooling-owned synthetic sources and their hashes are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-metadata-open-part-id-native/README.md).
They are exported twice using the exact configured KiCad 10.0.0 and 10.0.5
Docker images.

Select the focused behavior, CLI/MCP parity, and native suites:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_metadata_open_part_id.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_metadata_open_part_id.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_metadata_open_part_id")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_metadata_open_part_id_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_metadata_open_part_id")'
```

### Review unanchored metadata-divergent open pins on exact-part connector peers

The rule
`connector.footprint_peer_pin_metadata_open_part_id_without_anchor` covers the
lower-confidence case where the exact-part peer metadata/open mismatch above
has no separate common-net pin anchor. It requires the same nonempty `PART_ID`,
value, footprint, complete identical pin inventory, complete function and
electrical-type metadata, one metadata-mismatched pin, and one unambiguous
assigned/open target with all assigned peers on the same exact net.

This rule defaults to `off`. Projects must enable it as `review` before it
emits an active prompt; policy can also select `block` or an exact-fingerprint
ignore. The missing anchor lowers confidence, so this cue cannot establish the
same-physical-part identity, a required contact, the intended net, or copper
continuity. When a meaningful common-net anchor exists, the existing higher
confidence rule owns the case.

The tooling-owned fault and metadata-matched control are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-metadata-open-without-anchor-native/README.md)
and exported twice with digest-pinned KiCad 10.0.0 and 10.0.5 Docker images.

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_metadata_open_without_anchor.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_metadata_open_without_anchor.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_metadata_open_part_id_without_anchor")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_metadata_open_without_anchor_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_metadata_open_part_id_without_anchor")'
```

### Review exact-part connector peers with different pin inventories

`connector.footprint_peer_pin_inventory_variance_part_id` is a configurable,
default-off prompt for fitted connector peers that share the same nonempty,
trimmed, case-insensitive `PART_ID`, value, and footprint but use distinct
native symbols with different pin-number inventories. The finding lists the
native symbols, each inventory, the differing pin numbers, and each present
pin's exact assignment state.

This can expose inconsistent symbol representations for connectors that claim
the same part identity. It does not establish which symbol is correct, prove
the physical part identity, determine whether a pin should be connected, or
prove PCB copper continuity. DNP peers, missing or mismatched part IDs,
missing/empty/duplicate inventories, inventories that do not cover observed
native assignments or pin metadata, matching inventories, and identical
symbols stay quiet. Project policy may enable REVIEW, select block, leave the
rule off, or ignore an exact finding fingerprint. The fault and matching
inventory control are synthetic and source-hashed in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-inventory-variance-native/README.md).

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_inventory_variance.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_inventory_variance.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_inventory_variance_part_id")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_inventory_variance_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_inventory_variance_part_id")'
```

### Review unassigned component shield pins

`component.unconnected_shield_pin` adds a configurable `REVIEW` when a fitted
non-connector component has a native pin function named `SHIELD`, `CHASSIS`,
`EARTH`, `FRAME`, or `FG` (optionally followed by digits), and the native pin
inventory confirms the pin is present but unassigned. Missing or compound
function labels, incomplete pin metadata, DNP components, and connector pins
are skipped. An active peer power-output finding owns the same open pin to
avoid duplicate prompts.

This is a reminder to review the intended connection or intentional isolation.
The label does not determine whether a bond is required, which ground domain it
should join, or whether a direct connection is appropriate. Netlist evidence
does not prove PCB copper continuity or off-board connections. The rule
defaults to `review` and supports project `block`, `off`, and exact-fingerprint
ignore decisions. Synthetic fault and assigned-control sources are exported
twice with exact KiCad 10.0.0 and 10.0.5 containers.

```sh
.venv/bin/python -I -m pytest tests/test_component_unconnected_shield_pin.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.unconnected_shield_pin")'

KICAD_RUN_NATIVE_COMPONENT_SHIELD_PIN_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_component_unconnected_shield_pin_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.unconnected_shield_pin")'
```

### Review power outputs on return-like labels

`power.return_like_net_has_native_power_output` adds a configurable `REVIEW`
when a fitted component pin with native electrical type `power_out` is assigned
to a net labeled with the bounded return/reference vocabulary, including
`GND` and `VSS`. The evidence retains the exact pins and assigned label. DNP
components, pins missing from the native pin-number inventory, unassigned or
multi-assigned pins, and other native pin types are skipped. Power-symbol
pseudo-components are outside the physical component inventory used by this
rule.

The label may describe either a reference or a generated rail. This check asks
the reviewer to resolve that meaning; it does not infer 0 V, a wiring defect,
or a required connection. Projects can set the rule to `block` or `off`, or
ignore a reviewed finding by its source-bound fingerprint. Its synthetic
fault/control fixtures run through exact KiCad 10.0.0 and 10.0.5 netlist
exports.

Select the fast and exact-native checks with:

```sh
.venv/bin/python -I -m pytest -m 'design_lint and design_lint_rule(rule_id="power.return_like_net_has_native_power_output")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_power_pin_net_role_native_fixture_lane.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.return_like_net_has_native_power_output")'
```

### Review project-authored courtyard-to-edge DRC coverage

`pcb.mechanical_edge_clearance_rule_coverage` audits a project-owned
`pcb_mechanical_edge_clearance_map`. For each requirement, it checks that the
source-bound `.kicad_dru` has the named `physical_clearance` rule for the exact
front or back courtyard layer, the `Edge.Cuts` condition, the exact minimum,
and blocking severity. It also prompts when another native rule declares the
same exact scope, or a later `physical_clearance` rule may apply on that
courtyard layer. KiCad evaluates later rules first; an unknown condition or
unrestricted layer is treated as a possible overlap. A valid rule restricted
to the opposite courtyard is disjoint for rule selection. The lint also checks
the unconditional physical-clearance and physical-hole-clearance search
radius, even for earlier or opposite-side rules: a radius smaller than the
authored minimum can prevent KiCad from finding nearby items. Conditional-only
coverage is accepted for KiCad 10.0.5; synthetic native evidence did not
establish it for 10.0.0, so other versions require a sufficient unconditional
physical-clearance radius. The prompt asks for review and does not prove that a
later rule overrides the authored requirement. The rule is opt-in: projects
that have no reviewed courtyard-to-edge minimum do not receive a prompt.

KiCad 10.0.0 and 10.0.5 clamp native clearance minima above 500 mm to
500 mm. An authored mechanical minimum above that value remains incomplete;
larger minima are also unverified on other versions. The project-owned
requirement is retained for review.

Custom DRC source containing `${` is treated as unsupported by this coverage
audit. KiCad substitutes project text variables before parsing, so unexpanded
substitution can alter rule types, conditions, layers, or complete rules. This
conservative check also includes occurrences in comments.

```json
{
  "design_lint": {
    "pcb_mechanical_edge_clearance_map": {
      "schema_version": "1",
      "basis": "Reviewed enclosure drawing, revision 2",
      "requirements": [
        {
          "id": "front-connector-edge",
          "basis": "Connector body clearance on reviewed enclosure drawing",
          "courtyard_layer": "F.Courtyard",
          "rule_name": "front-connector-board-edge",
          "minimum_clearance_nm": 1500000
        }
      ]
    }
  }
}
```

The `.kicad_dru` rule must compare `B.Layer == 'Edge.Cuts'` with the exact
courtyard layer and minimum. This lint checks authored rule coverage; native
KiCad DRC measures board geometry. Neither check establishes enclosure fit,
manufacturing tolerance, or mechanical approval. For details, see
[LINT-209](DESIGN_LINT_BACKLOG.md#lint-209--courtyard-to-edge-drc-rule-coverage)
and the [fixture note](../tests/fixtures/design_lint/pcb-mechanical-edge-clearance/README.md).

### Distinct mapped connector return domains sharing a net

`connector.mapped_return_domains_share_net` requests review when complete,
source-matched connector maps assign fitted return contacts to distinct
`voltage_domain` groups on one native schematic net. The finding identifies
the contacts, domains, net, and interface catalog digest. Same-domain returns,
separate nets, shield contacts, and incomplete or stale evidence are excluded.

The domain labels express project intent and do not establish required isolation
or copper continuity. Review intentional bonds using the project policy.
The rule defaults to `review` and supports the normal per-project overrides.
Project-gate regressions bind the netlist, catalog and policy digests and
exercise review, block, off and exact-fingerprint ignore in `verify` and
`check_all`.

```sh
.venv/bin/python -I -m pytest tests/test_connector_return_domain_sharing.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.mapped_return_domains_share_net")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest \
  tests/test_verify_connector_mapped_return_domains.py \
  -m 'design_lint and connector_lint and evidence_lint'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ci_hosted_connector_returns.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_return_domains_share_net")'
```

### Distinct mapped connector supply domains sharing a net

`connector.mapped_supply_domains_share_net` prompts when complete,
source-matched project interface entries classify fitted connector contacts as
supplies in distinct `voltage_domain` groups and the native netlist assigns
them to one exact schematic net. It emits one `review` finding per shared net
with the affected pins, map classifications, and interface-catalog digest.

Treat this as a request to check the pinout and map. Distinct domain names do
not prove different voltages or incompatibility, and an intentional common node
is a valid control. Incomplete, stale, open, ambiguous, and DNP pin evidence is
excluded. The rule can be promoted, disabled, or ignored per project using the
normal `design_lint` policy.

The project-gate regression checks current netlist, policy and interface catalog
digests in both `verify` and `check_all`, including common-domain and
separate-net controls and exact-fingerprint policy decisions.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest -q \
  tests/test_verify_connector_mapped_supply_domains.py \
  -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.mapped_supply_domains_share_net")'
```

Select the synthetic regression slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_supply_domain_net_sharing.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.mapped_supply_domains_share_net")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ci_hosted_connector_returns.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_supply_domains_share_net")'
```

The pinned native fault reuses the synthetic USB/serial schematic with one
shared supply net and two deliberately distinct source-matched voltage-domain
labels. Same-domain shared-net and distinct-domain split-net controls stay
quiet. This validates the schematic review prompt, not electrical
incompatibility or a requirement to keep the domains separate.

The same native lane also checks scoped comparisons. Splitting two
same-domain supplies into separate one-reference groups triggers the separate
`connector.return_supply_scope_singleton` review, so a narrower comparison
cannot look silently complete.

### Mapped connector return/supply scopes with isolated peers

`connector.return_supply_scope_singleton` reviews a source-matched generic
return or same-domain generic supply comparison scope when one connector
reference has no peer inside that scope. It reports that the scoped peer checks
cannot compare those contacts with the other mapped connectors. A singleton
scope can be intentional for a separate or isolated interface; the finding does
not require common nets or prove isolation. Stale or incomplete scope evidence
keeps the existing broad comparison and does not create this finding.

Project gates also preserve this review and its policy, catalog and netlist
digests. Select the project-gate slice with:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test python -I -m pytest tests/test_verify_connector_scope_singleton.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.return_supply_scope_singleton")'
```

### USB data pin/name polarity review

`bus.usb_data_polarity_label_mismatch` compares bounded native USB D+/D− pin
functions with an explicitly polarity-named assigned net. A same-port
contradiction produces a configurable `review` finding; projects can promote it
to `block`, turn it `off`, or ignore one exact finding. Neutral net names,
unrecognized aliases, differently indexed ports, DNP pins, and open or
ambiguous assignments remain unclassified. This clue does not prove connector
intent, device pinout, physical polarity, or PCB routing. Its focused checks are
selectable with:

```sh
python -I -m pytest tests/test_usb_data_polarity.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_data_polarity_label_mismatch")'

KICAD_RUN_NATIVE_USB_DATA_POLARITY_FIXTURES=1 python -I -m pytest \
  tests/test_usb_data_polarity_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_data_polarity_label_mismatch")'
```

### USB connector-to-PHY data-pair crossing review

`bus.usb_peer_data_pair_crossed` compares complete native USB 2.0 D+/D−
endpoint assignments between a fitted connector and fitted U/IC PHY. It reports
a configurable `review` finding when neutral-named connector D+ and PHY D−
share one direct net, and connector D− and PHY D+ share the other. It requires
unique role assignments and matching port-group identities, and only permits
bounded D-designated protection branches. Explicit USB-polarity labels remain
with the label-polarity rule; authored endpoint maps remain with the exact USB
path-contract check. This heuristic does not establish authoritative pinout,
physical routing, or device
behavior. Incomplete or ambiguous inventories, mismatched or partly indexed
port groups, DNP endpoints, series resistors, inline parts, and SuperSpeed
pairs remain outside its scope. Its focused checks are selectable with:

```sh
.venv/bin/python -I -m pytest tests/test_usb_peer_data_pair_crossing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_peer_data_pair_crossed")'
```

### USB 2.0 D+/D- same-net review

`bus.usb_dp_dm_same_net` reviews a fitted U/IC with exactly one bounded USB
2.0 D+ and D- function in a matching optional port group when both pins have
one exact native net assignment and share that net. The rule skips open,
ambiguous, duplicate, DNP, mismatched-group, and incomplete-inventory cases;
two output pins remain with ERC. Its synthetic fault uses bidirectional pins,
so ERC reports no conflict while the lint produces a localized review finding.
This provides an independent check for the tied pair while leaving USB use and
intent to the project. The default is `review`, with project overrides and
exact ignores available. Native fault/control exports are source-hashed and
repeat on digest-pinned KiCad 10.0.0 and 10.0.5 images.
The [fixture record](../tests/fixtures/design_lint/usb-dp-dm-same-net/README.md)
lists the native input hashes and the ERC-clean fault/control details.

```sh
.venv/bin/python -I -m pytest tests/test_usb_data_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_dp_dm_same_net")'

KICAD_RUN_NATIVE_USB_DP_DM_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_data_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_dp_dm_same_net")'
```

### CAN line pin/name polarity review

`bus.can_line_polarity_label_mismatch` compares bounded CANH/CANL pin
functions with explicitly CANH/CANL-named assigned nets. A contradiction
produces a configurable `review` finding; projects can promote it to `block`,
turn it `off`, or ignore one exact finding. Neutral, numbered, or unrecognized
names and DNP, open, or ambiguous pin assignments remain unclassified. This
review clue does not establish project pinout intent, bus membership, PCB
routing, or physical connectivity. Its focused checks are selectable with:

```sh
python -I -m pytest tests/test_can_line_polarity.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_line_polarity_label_mismatch")'

KICAD_RUN_NATIVE_CAN_LINE_POLARITY_FIXTURES=1 python -I -m pytest \
  tests/test_can_line_polarity_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_line_polarity_label_mismatch")'
```

### Ethernet data-pair pin/name direction review

`bus.ethernet_data_label_mismatch` compares bounded native TD+/TD−, TDP/TDN, RD+/RD−, and RDP/RDN
pin functions with recognized TX/RX net names, optionally qualified by Ethernet, ETH, or MDI. A
direction or polarity contradiction produces a configurable `review` finding. Neutral, indexed, or
unrecognized net labels and DNP, open, or ambiguous pins remain unclassified. The naming clue
follows public PHY pin conventions such as those documented by
[TI](https://www.ti.com/lit/ds/symlink/dp83826e.pdf) and
[Microchip](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/VMDS-10105.pdf);
it does not establish a project pinout, PHY mode, PCB routing, or physical connectivity. See the
[synthetic fixture record](../tests/fixtures/design_lint/ethernet-data-label-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_data_labels.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_data_label_mismatch")'

KICAD_RUN_NATIVE_ETHERNET_DATA_LABEL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_data_label_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_data_label_mismatch")'
```

### Ethernet management pin/name role review

`bus.ethernet_management_label_mismatch` compares exact native MDC/MDIO pin functions with explicit
MDC/MDIO net labels, optionally prefixed by Ethernet, ETH, or SMI. Crossed names produce a
configurable `review` finding. Neutral, indexed, unknown, open, ambiguous, DNP, and same-net cases
remain unclassified. This asks a reviewer to inspect the management pin map; it does not establish
the intended endpoint mapping, signal integrity, PCB routing, or physical connectivity. The bounded
pin-role vocabulary follows the
[TI DP83826E/DP83826I datasheet](https://www.ti.com/lit/gpn/DP83826I), which identifies MDC as
management clock and MDIO as management input/output data.
The checked-in native inputs are synthetic and their reviewed hashes are recorded in the
[fixture notes](../tests/fixtures/design_lint/ethernet-management-label-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_labels.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_label_mismatch")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_LABEL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_label_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_label_mismatch")'
```

### Ethernet MDC/MDIO assigned to one net

`bus.ethernet_management_same_net` reviews a fitted IC when its exact native MDC and MDIO
functions each have one assignment and both resolve to the same schematic net. It defaults to
`review`; project policy can select `block` or `off`, and an exact reviewed finding can be ignored.
The check skips DNP devices, open or ambiguous assignments, duplicate roles, incomplete native pin
inventories, and output/output pairs. A same-net assignment can be intentional in a test or disabled
interface, so this is a review heuristic rather than a defect verdict. It does not establish the PHY
pinout, intended management topology, routed copper, or external continuity. Tooling-owned
source-hashed native fault/control schematics for KiCad 10.0.0 and 10.0.5 are documented in the
[fixture notes](../tests/fixtures/design_lint/ethernet-management-same-net-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_same_net")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_same_net")'
```

### Ethernet management peers expose split explicit returns

`bus.ethernet_management_peer_reference_review` reviews fitted U/IC endpoints when each has a
complete native pin inventory, one uniquely assigned MDC pin and one uniquely assigned MDIO pin
on distinct nets, and at least two endpoints share that exact exported net pair. It reports one
grouped finding when their supported explicit return-pin assignments span multiple native nets.
An endpoint without supported explicit return metadata remains in the group as unavailable
evidence; the rule does not guess its return net. It defaults to `review`; project policy can
select `block` or `off`, and an exact finding fingerprint can be ignored.

Shared MDC/MDIO nets only suggest that the parts may be peers. The rule does not require common
ground, infer membership through muxes, translators, controllers, or external wiring, or prove
the symbols' pinout, a PCB copper path, or physical return continuity. It skips DNP parts and
incomplete pin inventories. It does not replace a project-authored connector pinout or catch a
missing connector requirement when that requirement was never declared.

Synthetic fault/control schematics are source-hashed and exported twice using digest-pinned
KiCad 10.0.0 and 10.0.5 images. Their identities and hashes are listed in the
[fixture notes](../tests/fixtures/design_lint/ethernet-management-peer-reference-native/README.md).
The CLI and MCP parity case uses the same typed candidate service:

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_peer_reference.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_peer_reference_review")'

.venv/bin/python -I -m pytest tests/test_design_lint_architecture_ethernet.py \
  -m 'architecture and design_lint and interface_lint'

.venv/bin/python -I -m pytest tests/test_design_lint_mcp_parity_ethernet_management_peer_reference.py \
  -m 'design_lint and interface_lint and parity_lint'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_PEER_REFERENCE_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_ethernet_management_peer_reference_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_peer_reference_review")'
```

The check provides adjacent protocol-peer review coverage. It does not address an unrecorded
connector-ground requirement such as the original DB9 concern; use a reviewed connector map and
the connector return contract for that case.

### Ethernet management one-sided open pin review

`bus.ethernet_management_unconnected_pin` identifies a fitted IC with exactly one native MDC
and one MDIO pin when one is open and its unique partner has a single net assignment. The prompt
defaults to `off`: unused management interfaces are valid, so enable `review` or `block` only
after reviewing the project's interface expectations. DNP devices, connectors, duplicate roles,
incomplete pin inventories, and ambiguous assignments are skipped. An explicit no-connect is
still an open pin and may be intentional. The check does not infer that management is required,
prove an endpoint relationship, or verify copper or external continuity. Its synthetic
fault/control schematics are inventoried in the
[fixture notes](../tests/fixtures/design_lint/ethernet-management-unconnected-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_unconnected_pin")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_UNCONNECTED_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_unconnected_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_unconnected_pin")'
```

### Ethernet TX/RX data pair has one open pin

`bus.ethernet_data_unconnected_pin` recognizes one exact supported TX or RX positive/negative pin
pair on a fitted IC with a complete native pin inventory. It requests review when exactly one side
is open and its mate has one assignment. The rule is off by default because an unused lane can be
intentional; projects may enable review or blocking after checking their interface requirements. DNP
devices, duplicate roles, incomplete inventories, and ambiguous assignments are skipped. Native pin
functions do not establish that the lane is required, its endpoint, routed copper, external wiring,
or physical continuity. Tooling-owned native fault/control schematics are listed in the
[fixture notes](../tests/fixtures/design_lint/ethernet-data-unconnected-native/README.md).
The generic `bus.complementary_pair_assignment` rule already reports this incomplete-pair
condition. This rule offers a more direct open-pin and mate description; enabling both can
produce duplicate findings. Keep the generic rule enabled for its other interface coverage. If
the pin-specific wording is preferred, add an exact ignore for the generic finding after review;
this suppresses only that fingerprint rather than disabling the generic rule across the project.

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_data_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_data_unconnected_pin")'

KICAD_RUN_NATIVE_ETHERNET_DATA_UNCONNECTED_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_data_unconnected_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_data_unconnected_pin")'
```

### Ethernet PHY pins assigned directly to named rails

`bus.ethernet_signal_on_named_rail` reviews a fitted PHY IC's bounded Ethernet
TX/RX data-pair functions when a pin has one assignment to a supply-like or
return-like net label. This defaults to `review`: a direct rail connection can
be an intentional strap or mode selection. Pin functions and labels do not
establish electrical potential, signal integrity, endpoint topology, routed
copper, or physical continuity. The digest-pinned fault and control schematics
are Tooling-authored; their source hashes and native-lane limits are in the
[fixture record](../tests/fixtures/design_lint/ethernet-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_signal_on_named_rail")'

KICAD_RUN_NATIVE_ETHERNET_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_signal_on_named_rail")'
```

### Ethernet MDC/MDIO pins assigned directly to named rails

`bus.ethernet_management_signal_on_named_rail` reviews fitted IC pins with
exact MDC or MDIO functions when their sole assigned net has a recognized
supply-like or return-like name. The default is `review`: an unused management
pin or intentional strap may be valid. The heuristic does not establish pinout
intent, electrical potential, routing, or physical continuity. Its synthetic
fault/control schematics are listed in the
[fixture record](../tests/fixtures/design_lint/ethernet-management-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_signal_on_named_rail")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_signal_on_named_rail")'
```

### RS-485 data pins assigned directly to named rails

`bus.rs485_signal_on_named_rail` reviews fitted IC pins with bounded D/DI
driver-input or R/RO receiver-output functions when an explicit RS-485 marker
appears in the native symbol library ID or component value and the pin has one
assignment to a recognized supply-like or return-like net label. Generic D/R
pins and the SN65HVD23x CAN identity do not qualify. This defaults to `review`:
a direct rail assignment can be an intentional transceiver mode choice. The
finding does not prove electrical potential, a defect, routed copper, or
physical continuity. Source hashes and scope are in the
[synthetic fixture record](../tests/fixtures/design_lint/rs485-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_signal_on_named_rail")'

KICAD_RUN_NATIVE_RS485_SIGNAL_NAMED_RAIL_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_rs485_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.rs485_signal_on_named_rail")'
```

### RS-485 A/B bus-line pins assigned directly to named rails

`bus.rs485_line_on_named_rail` reviews a fitted IC only when its native symbol
ID or value identifies RS-485 and its complete native pin inventory contains
one exact A and one exact B function. It prompts when either line pin has one
direct assignment to a supply-like or return-like net label. Generic A/B pins,
ambiguous pairs, CAN identities, DNP parts, and incomplete assignments remain
quiet. This defaults to `review`: label and function names are clues, and the
prompt does not establish electrical potential, intended bus topology, a
defect, routed copper, or physical continuity. The project can set an exact
mode or record a reasoned ignore. Source hashes and scope are in the
[synthetic fixture record](../tests/fixtures/design_lint/rs485-line-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_line_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_line_on_named_rail")'

KICAD_RUN_NATIVE_RS485_LINE_NAMED_RAIL_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_rs485_line_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.rs485_line_on_named_rail")'
```

### RS-485 A and B bus pins assigned to one net

`bus.rs485_ab_same_net` reviews a fitted U/IC only when its native symbol ID
or value explicitly identifies RS-485, its complete native pin inventory
contains one exact A and one exact B function, and each pin has one assignment
to the same exact net. Generic A/B pins, connectors, DNP parts, duplicate
roles, open or ambiguous assignments, and incomplete inventories are skipped;
two output pins remain with ERC. The default is `review`, and project policy
can block, turn off, or exact-ignore the finding. Identity and function names
do not establish the exact part pinout or project intent. The source-bound
schematic check does not establish PCB copper connectivity or physical
continuity. Fault/control schematics and source hashes are recorded in the
[synthetic fixture notes](../tests/fixtures/design_lint/rs485-ab-same-net/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_ab_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_ab_same_net")'

KICAD_RUN_NATIVE_RS485_AB_SAME_NET_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_rs485_ab_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.rs485_ab_same_net")'
```

### RS-485 A/B function and net-label conflicts

`bus.rs485_line_label_mismatch` reviews an explicitly identified, fitted
RS-485 transceiver when its complete pin inventory has one exact A and B
function, each has one distinct net assignment, and exact unindexed
`RS485_A`/`RS485_B` or `RS485_LINE_A`/`RS485_LINE_B` labels name the opposite
role. Generic or numbered labels, connectors, DNP parts, incomplete inventories,
and ambiguous assignments remain quiet. The default is `review`: conventions
vary, so this clue does not establish the authoritative pinout, bus topology,
PCB routing, or physical continuity. A shared A/B net remains handled by
`bus.rs485_ab_same_net`. Source hashes and scope are in the
[synthetic fixture record](../tests/fixtures/design_lint/rs485-line-label-mismatch/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_line_label_mismatch.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_line_label_mismatch")'

KICAD_RUN_NATIVE_RS485_LINE_LABEL_MISMATCH_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_rs485_line_label_mismatch_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.rs485_line_label_mismatch")'
```

### CAN TX/RX pin and net-label direction review

`bus.can_tx_rx_label_mismatch` compares explicit CAN/FDCAN TX/TXD and RX/RXD
pin functions with assigned net labels that name the opposite direction. It
requires a fitted U/IC reference, complete native pin inventory, and exactly
one net assignment for each examined pin. Generic UART names, connectors,
neutral labels, DNP parts, and incomplete assignments remain unclassified.
The finding is a review cue because projects may use different endpoint
naming conventions; the rule defaults off and supports project policy and
exact finding ignores. It does not establish the correct pin map, transceiver
behavior, PCB copper, or off-board wiring. Its focused checks are selectable
with:

```sh
.venv/bin/python -I -m pytest tests/test_can_tx_rx_label_mismatch.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_tx_rx_label_mismatch")'

KICAD_RUN_NATIVE_CAN_TX_RX_LABEL_MISMATCH_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_tx_rx_label_mismatch_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_tx_rx_label_mismatch")'
```

The [synthetic fixture record](../tests/fixtures/design_lint/can-tx-rx-label-mismatch/README.md)
contains the source hashes and native-lane boundaries.

### CAN controller TX/RX same-net review

`bus.can_tx_rx_same_net` reviews one fitted IC when its explicit CAN/FDCAN
transmit and receive function pins share the same exact net on the same
optional channel. It requires both pins in the native inventory with one
unambiguous assignment each. The rule skips generic UART `TXD`/`RXD` names,
connectors, DNP parts, duplicate roles, incomplete inventory, and open or
multiply assigned pins; two explicit native outputs remain with ERC, and
missing type data stays `unknown`. It defaults to `off` because loopback and
project-specific topologies can be intentional. The source-hashed synthetic
fault and separate-net control pass native ERC on KiCad 10.0.0 and 10.0.5.
See the [synthetic fixture record](../tests/fixtures/design_lint/can-tx-rx-same-net/README.md)
for source hashes and the fixture's limits.

Select the CAN TX/RX check with:

```sh
.venv/bin/python -I -m pytest tests/test_can_tx_rx_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_tx_rx_same_net")'

KICAD_RUN_NATIVE_CAN_TX_RX_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_tx_rx_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_tx_rx_same_net")'
```

### Multiple CAN TX outputs sharing one net

`bus.can_tx_outputs_share_net` reviews a fitted group of two or more CAN/FDCAN
transmit-function pins on one exact net. It requires one unambiguous TX pin
per fitted U/IC reference, a complete native pin inventory, one net assignment,
and supported electrical types. Two explicit native outputs are left to ERC;
unknown pin types are skipped. Different channel numbers are grouped when the
net itself is shared. The default is `off` because shared transmit paths can be
intentional; the review does not infer device mode, driver behavior, or required
bus topology. The synthetic fault and one-TX-to-RX control have clean ERC on
KiCad 10.0.0 and 10.0.5. See the
[fixture record](../tests/fixtures/design_lint/can-tx-output-sharing/README.md)
for source hashes and fixture limits.

Select the CAN TX output-sharing check with:

```sh
.venv/bin/python -I -m pytest tests/test_can_tx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_tx_outputs_share_net")'

KICAD_RUN_NATIVE_CAN_TX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_tx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_tx_outputs_share_net")'
```

### CAN controller signal pins assigned directly to named rails

`bus.can_signal_on_named_rail` reviews a fitted U/IC CAN/FDCAN TX or RX pin
when its exact exported function alias has one native assignment to a label
recognized as supply-like or return-like. It requires a complete native pin
inventory and skips connectors, DNP parts, open or ambiguous assignments,
generic TX/RX functions, and unsupported aliases. The default is `review`:
the pin-function and net-label names are clues, and a direct strap can be an
intentional transceiver or operating-mode choice. This check does not establish
CAN participation, transceiver behavior, electrical potential, required
topology, PCB copper, or off-board wiring. Tooling-authored fault/control
exports repeat with clean ERC on digest-pinned KiCad 10.0.0 and 10.0.5; see the
[fixture record](../tests/fixtures/design_lint/can-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'

KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'
```

### CAN transceiver bus-line pins assigned directly to named rails

`bus.can_line_on_named_rail` reviews fitted U/IC pins when the native function
inventory contains exactly one `CANH`/`CAN_HIGH` and one `CANL`/`CAN_LOW` role,
both line pins appear in the component pin inventory, and the examined pin has
one assignment to a supply-like or return-like label. A unique pair helps
separate transceiver bus pins from controller TX/RX signals. The default is
`review`; project policy may promote the clue to `block`, turn it `off`, or
ignore an exact finding. Net labels and pin functions do not prove electrical
potential, required CAN topology, a defect, PCB copper, or off-board
continuity. DNP, connector-only, generic H/L, duplicate line roles, open or
ambiguous examined pins, and incomplete inventory cases are skipped. The
synthetic fault/control exports repeat with clean ERC on digest-pinned KiCad
10.0.0 and 10.0.5; see the
[fixture record](../tests/fixtures/design_lint/can-line-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_line_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_line_on_named_rail")'

KICAD_RUN_NATIVE_CAN_LINE_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_line_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_line_on_named_rail")'
```

### SPI data pin/name role review

`bus.spi_data_polarity_label_mismatch` compares supported MOSI/MISO pin
functions with unindexed `MOSI`, `MISO`, `SPI_MOSI`, and `SPI_MISO` net names.
A contradiction produces a configurable `review` finding; projects can
promote it to `block`, turn it `off`, or ignore one exact finding. Neutral,
indexed, and vendor-specific labels, DNP pins, and open or ambiguous
assignments remain unclassified. Endpoint naming can depend on part
convention, so this clue does not establish bus intent, routing, or physical
continuity. Its focused checks are selectable with:

```sh
python -I -m pytest tests/test_spi_data_label_polarity.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_data_polarity_label_mismatch")'

KICAD_RUN_NATIVE_SPI_DATA_POLARITY_FIXTURES=1 python -I -m pytest \
  tests/test_spi_data_polarity_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_data_polarity_label_mismatch")'
```

### SPI clock/select pin/name role review

`bus.spi_clock_select_label_mismatch` compares fitted SPI clock and chip-select
pin functions with bounded SPI clock/select net names. Opposite roles produce
a configurable `review` finding; projects can promote it to `block`, turn it
`off`, or ignore one exact finding. The rule requires each compared pin to
appear in the component pin inventory and have one native net assignment.
DNP, connector, open, multiply assigned, inventory-inconsistent, generic, and
vendor-specific cases remain unclassified. This naming clue does not establish
the device pin map, required topology, protocol behavior, PCB copper, or
off-board wiring. The synthetic crossed-label fault and matching control pass
native ERC on digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture note](../tests/fixtures/design_lint/spi-clock-select-label-mismatch/README.md).

```sh
python -I -m pytest tests/test_spi_clock_select_label_mismatch.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_clock_select_label_mismatch")'

KICAD_RUN_NATIVE_SPI_CLOCK_SELECT_LABEL_FIXTURES=1 python -I -m pytest \
  tests/test_spi_clock_select_label_mismatch_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_clock_select_label_mismatch")'
```

### SPI signal pins assigned directly to named rails

`bus.spi_signal_on_named_rail` reviews fitted U/IC pins with a bounded SPI
clock, chip-select, or data-role function when the pin has one native assignment
to a net whose label resembles a supply or return. It requires a complete pin
inventory and skips DNP parts, connectors, open or ambiguous assignments, and
unrecognized function aliases. Direct rail straps can be intentional, including
a chip-select held inactive, so the rule defaults to `review` and supports
project `block`, `off`, and exact-fingerprint ignore decisions. Pin functions
and names are clues; this check does not establish required SPI connectivity,
electrical potential, PCB copper, or physical continuity. The tooling-authored
fault and control export twice with clean ERC on digest-pinned KiCad 10.0.0 and
10.0.5 images; see the
[fixture note](../tests/fixtures/design_lint/spi-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_spi_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'

KICAD_RUN_NATIVE_SPI_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_spi_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'
```

### USB data pins assigned directly to named rails

`bus.usb_signal_on_named_rail` reviews a fitted IC pin with a bounded USB 2.0
D+/D- or SuperSpeed TX/RX function when its single assigned net label looks
like a supply or return. Numbered USB 2.0 port aliases retain their channel.
The default is `review`: intentional straps remain possible, and names do not
establish USB topology, electrical potential, signal integrity, PCB copper,
or physical continuity. DNP, connector, open, multiply assigned, duplicate,
and incomplete-inventory pins are skipped. The synthetic suite covers both
USB2 polarities, numbered ports, SuperSpeed directions and sides, policy
overrides, ambiguous evidence, ordering, and repair. Digest-pinned native
KiCad 10.0.0 and 10.0.5 fault/control exports exercise USB2 D+/D-.
The synthetic source hashes and fixture limits are recorded in the
[fixture notes](../tests/fixtures/design_lint/usb-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_signal_on_named_rail")'

KICAD_RUN_NATIVE_USB_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_signal_on_named_rail")'
```

### USB-C CC pins assigned directly to named rails

`bus.usb_c_cc_signal_on_named_rail` reviews a fitted U/IC pin whose exact
function pair is CC1 and CC2 when an assigned pair pin's net label is
supply-like or return-like. It requires both pins in the complete native
inventory and skips generic CC names, connectors, duplicate roles, DNP parts,
open or ambiguous assignments, and incomplete inventories. The default is `review`; source/sink
role, Rp/Rd behavior, and direct straps remain project decisions. The finding
does not trace passive paths or prove electrical potential, PCB copper, or
physical continuity. Synthetic fault/control, alias, policy, boundary,
ordering, repair, and hash-seed cases are paired with digest-pinned KiCad
10.0.0 and 10.0.5 fault/control exports. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-cc-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_cc_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_cc_signal_on_named_rail")'

KICAD_RUN_NATIVE_USB_C_CC_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_cc_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_cc_signal_on_named_rail")'
```

### USB-C connector CC1/CC2 pins assigned to one net

`bus.usb_c_cc_same_net` requests review when a fitted connector candidate has
one recognized CC1 and one CC2 pin in its complete native inventory and both
pins have exactly one assignment to the same exact net. It uses connector
reference/symbol identity, so a USB-C controller with similarly named pins is
not treated as a receptacle. Standard numeric J/P/X/CN references and standard
Connector symbols are recognized automatically; a project-reviewed connector
reference may extend recognition to a custom symbol. DNP parts, duplicate or
incomplete CC pairs, open or ambiguous assignments, and incomplete inventories
are skipped. The default is `review`; a shared CC net may be intentional and
the finding does not establish USB-C compliance, exact connector behavior,
PCB copper, or physical continuity. Synthetic policy, boundary, ordering,
repair, and hash-seed cases accompany digest-pinned KiCad 10.0.0 and 10.0.5
fault/control exports. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-cc-same-net/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_cc_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_cc_same_net")'

KICAD_RUN_NATIVE_USB_C_CC_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_cc_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_cc_same_net")'
```

### USB-C SBU pins assigned directly to named rails

`bus.usb_c_sbu_signal_on_named_rail` reviews a fitted U/IC's unique SBU1/SBU2
function pair when an assigned pair pin's net label is supply-like or
return-like. It requires both pins in the complete native inventory and skips
generic SBU names, connectors, duplicate roles, DNP parts, open or ambiguous
assignments, and incomplete inventories. The default is `review`; direct rail
assignments remain project decisions. A function and label do not establish
controller identity, alternate-mode use, electrical potential, or a defect.
The check does not trace passive paths or establish PCB or physical continuity.
Synthetic fault/control, alias, policy, boundary, ordering, repair, and
hash-seed tests are paired with digest-pinned KiCad 10.0.0 and 10.0.5 native
fault/control exports. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-sbu-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_sbu_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_sbu_signal_on_named_rail")'

KICAD_RUN_NATIVE_USB_C_SBU_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_sbu_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_sbu_signal_on_named_rail")'
```

### USB-C SBU pin open beside an assigned peer

`bus.usb_c_sbu_unconnected_pin` reviews a fitted U/IC when exactly one native
SBU1/SBU2 pin is directly assigned and its paired function pin is open. It
requires both functions in the complete native inventory and skips DNP parts,
connectors, duplicate roles, incomplete inventories, both-open pairs, and
ambiguous assignments. One SBU line may be intentionally unused; function
names do not establish controller identity, alternate-mode use, or a required
connection. The default is `review`, and project policy can set `block` or
`off` or ignore an exact fingerprint. The schematic check does not trace
passive paths or establish PCB copper or physical continuity. Synthetic
fault/control and hash-seed tests accompany digest-pinned KiCad 10.0.0 and
10.0.5 native exports. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-sbu-unconnected-pin/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_sbu_unconnected_pin.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_sbu_unconnected_pin")'

KICAD_RUN_NATIVE_USB_C_SBU_UNCONNECTED_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_sbu_unconnected_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_sbu_unconnected_pin")'
```

### USB-C controller CC1/CC2 pins sharing one net

`bus.usb_c_cc_controller_same_net` reviews a fitted numeric U/IC reference
when its complete native inventory contains exactly one CC1 and one CC2
function and both pins have one direct assignment to the same exact net. It
skips DNP components, duplicate roles, incomplete inventories, open or
ambiguous assignments, and pairs whose native types are both `output` so ERC
can report that conflict. The default is `review`; project policy can promote
the finding to `block`, turn it off, or ignore an exact fingerprint. Shared
assignments may be intentional. Function names do not establish the exact
controller behavior or required separation, and the schematic check does not
trace passive paths or establish PCB copper or continuity. Synthetic fault and
control, XML-normalized CLI/MCP parity, and digest-pinned KiCad 10.0.0 and
10.0.5 native export tests are covered. The native fixtures assert zero ERC
errors and repeatable normalized netlists.

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_cc_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_cc_controller_same_net")'

.venv/bin/python -I -m pytest tests/test_design_lint_mcp_parity_usb_c_sbu_unconnected.py \
  -m 'design_lint and interface_lint and parity_lint and design_lint_rule(rule_id="bus.usb_c_cc_controller_same_net")'

KICAD_RUN_NATIVE_USB_C_CC_CONTROLLER_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_cc_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_cc_controller_same_net")'
```

### USB-C connector/controller CC1/CC2 nets appear crossed

`bus.usb_c_cc_endpoint_crossed` reviews a recognized fitted USB-C connector
and fitted numeric U/IC controller when each has exactly one native CC1 and
CC2 function in a complete pin inventory, each role has one direct net
assignment, and the two distinct nets are exactly inverted between endpoints.
The default is `review`; project policy can promote, disable, or ignore an
exact finding. This is a topology clue only: controller pin labels and port
maps need datasheet review, and the rule does not prove a defect, USB-C
compliance, PCB copper, or continuity. Synthetic direct/crossed controls,
policy checks, determinism, CLI/MCP parity, and digest-pinned KiCad 10.0.0 and
10.0.5 native exports accompany it. The native lane asserts zero ERC errors
and repeatable normalized netlists. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-cc-endpoint-crossed/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_cc_endpoint_pairing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_cc_endpoint_crossed")'

KICAD_RUN_NATIVE_USB_C_CC_ENDPOINT_CROSSED_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_cc_endpoint_crossed_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_cc_endpoint_crossed")'
```

### USB-C controller SBU1/SBU2 pins sharing one net

`bus.usb_c_sbu_same_net` reviews a fitted U/IC with one native SBU1 and one
SBU2 function in its complete pin inventory when both pins have one direct
assignment to the same exact net. It skips connectors, DNP parts, duplicate
roles, incomplete inventories, open pins, and ambiguous assignments. The
default is `review`; a project can change policy or ignore one exact finding.
A pair whose native electrical types are both `output` is left to ERC.
A shared assignment may be intentional. Function names do not establish the
controller pinout, required separation, or USB-C mode, and the schematic check
does not prove PCB copper or physical continuity. Synthetic fault/control,
policy, boundary, ordering, hash-seed, and CLI/MCP parity tests accompany
source-hashed, digest-pinned KiCad 10.0.0 and 10.0.5 native exports. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-sbu-same-net/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_sbu_unconnected_pin.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_sbu_same_net")'

KICAD_RUN_NATIVE_USB_C_SBU_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_sbu_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_sbu_same_net")'
```

### I3C SDA/SCL pins assigned directly to named rails

`bus.i3c_signal_on_named_rail` reviews an assigned pin on a fitted U/IC only
when its complete native inventory contains one explicitly named I3C SDA/SCL
pair with the same optional channel. A supply-like or return-like net label
prompts review of the assignment. Function text and the net name are clues;
they do not prove I3C use, required bus membership, electrical potential, or a
defect. Generic or I2C-only names, mismatched or repeated roles, connectors,
DNP parts, open or ambiguous pins, and incomplete inventories are skipped.
Projects can use the normal `review`, `block`, or `off` policy and exact
fingerprint ignores. The check does not trace passive paths or establish PCB
or physical continuity. Synthetic fault/control, policy, boundary, ordering,
repair, and hash-seed tests accompany digest-pinned KiCad 10.0.0 and 10.0.5
native exports. See the
[fixture notes](../tests/fixtures/design_lint/i3c-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i3c_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_signal_on_named_rail")'

KICAD_RUN_NATIVE_I3C_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i3c_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_signal_on_named_rail")'
```

### I2C signal pin/name role review

`bus.i2c_signal_label_role_mismatch` compares bounded SDA/SCL pin functions
with recognized SDA/SCL net names. Opposite roles produce a configurable
`review` finding; projects can promote it to `block`, turn it `off`, or ignore
one exact finding. Indexed or vendor-specific names, DNP pins, and open or
ambiguous assignments remain unclassified. This is a naming clue, not proof of
bus intent, routing, or physical continuity. Its focused checks are selectable
with:

```sh
python -I -m pytest tests/test_i2c_signal_label_roles.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_signal_label_role_mismatch")'

KICAD_RUN_NATIVE_I2C_SIGNAL_LABEL_FIXTURES=1 python -I -m pytest \
  tests/test_i2c_signal_label_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_signal_label_role_mismatch")'
```

`bus.i2c_signal_on_named_rail` separately reviews a fitted IC's explicit SDA
or SCL pin when its one assigned net has a recognized supply-like or
return-like label. It uses the same bounded native I2C role aliases and
requires the pin number in the component's exported inventory. Intentional
rail straps remain possible, so the rule reports a configurable review clue;
it does not claim a fault or require a connection. Indexed/vendor aliases,
DNP pins, open or multiply assigned pins, connectors, and incomplete pin
inventories remain outside the predicate.

```sh
python -I -m pytest tests/test_i2c_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_signal_on_named_rail")'

KICAD_RUN_NATIVE_I2C_SIGNAL_LABEL_FIXTURES=1 python -I -m pytest \
  tests/test_i2c_signal_label_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_signal_on_named_rail")'
```

### I2C SDA/SCL same-net review

`bus.i2c_sda_scl_same_net` prompts when one fitted U/IC has exactly one
recognized SDA pin and one recognized SCL pin, both present in its native pin
inventory and assigned to the same exact net. The rule defaults off because
pin-function names do not prove that a part implements standard I2C or that
its pins must be separate. If both pins are native `output` types, the rule
leaves the conflict to ERC. DNP, open, multiply assigned, multi-port, indexed,
vendor-specific, and inventory-inconsistent cases remain unclassified. A
project can enable review, promote the finding to `block`, turn it `off`, or
ignore one exact fingerprint. The schematic netlist does not prove PCB
continuity or external wiring.
Source hashes and fixture details are in the
[tooling-owned fixture README](../tests/fixtures/design_lint/i2c-sda-scl-same-net/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i2c_signal_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_sda_scl_same_net")'

KICAD_RUN_NATIVE_I2C_SDA_SCL_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_sda_scl_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_sda_scl_same_net")'
```

### I3C SDA/SCL same-net review

`bus.i3c_sda_scl_same_net` reviews one explicit I3C SDA/SCL pair when its pins
share one exact schematic net. It requires a fitted U/IC, matching optional
channel identity, one pin for each role, a complete native pin inventory, and
one unambiguous assignment per pin. The check defaults off because function
names do not prove that the part implements I3C or establish intended
topology. DNP, open, multiply assigned, duplicate-role, mismatched-channel,
connector-only, and incomplete-inventory cases are skipped. If both pins are
native outputs, the check leaves the conflict to ERC. Project policy can enable
review, promote it to `block`, disable it, or ignore one exact fingerprint.
This schematic check does not establish PCB continuity or external wiring.
Source hashes and fixture details are in the
[tooling-owned fixture README](../tests/fixtures/design_lint/i3c-sda-scl-same-net/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i3c_signal_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_sda_scl_same_net")'

KICAD_RUN_NATIVE_I3C_SDA_SCL_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i3c_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_sda_scl_same_net")'
```

### I3C open SDA/SCL pair review

`bus.i3c_unconnected_pin` prompts when exactly one explicit I3C SDA/SCL
function pin is unassigned while its matching channel peer has one direct net
assignment. It requires a fitted numeric U/IC reference and a complete
component pin-number inventory. All-open pairs, connectors, DNP components,
duplicate or mismatched channel roles, incomplete inventories, and ambiguous
assignments are skipped. The rule defaults off because function labels do not
prove that the interface is used; project policy can enable review, promote it
to `block`, disable it, or ignore one exact finding. It does not trace passive
paths or establish PCB continuity. Synthetic source hashes and exact native
results are documented in the
[tooling-owned fixture record](../tests/fixtures/design_lint/i3c-unconnected-pin-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i3c_unconnected_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_unconnected_pin")'

.venv/bin/python -I -m pytest tests/test_design_lint_mcp_parity_i3c_unconnected.py \
  -m 'design_lint and interface_lint and parity_lint and design_lint_rule(rule_id="bus.i3c_unconnected_pin")'

KICAD_RUN_NATIVE_I3C_UNCONNECTED_PIN_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_i3c_unconnected_pin_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_unconnected_pin")'
```

## Run the lint lane

Run native verification against the intended source, then inspect the retained
project summary:

```sh
kicad-team design-lint --project <board-id> \
  --native-summary build/<run>/native/<board-id>/summary.json --format text
```

`inspect_design_lint` provides the same read-only report through MCP. The
service checks the selected project, exact catalogued KiCad version, source
hashes, netlist hash, and export command evidence. A failed independent
component/net contract does not hide a sound exported netlist. `BLOCKED` means
the evidence or project policy cannot be trusted. `REVIEW` means an open
finding or stale ignore needs attention. `FAIL` means an open finding has been
set to block by project policy. The CLI exits nonzero for all three statuses.
A successful export with no component records is `BLOCKED`; netlist-based
heuristics cannot run on an empty inventory. A nonempty inventory alone does
not establish completeness, which remains the job of the independently authored
component/net contract.

PCB coverage sections in one report must agree with the report's native netlist
SHA-256 when they carry one, and agree with each other on available board
SHA-256, exact KiCad version, and native image. A mismatch means the report
combines evidence from different source revisions or toolchains and is rejected;
an incomplete section may omit values it could not establish. Matching hashes
make the evidence internally consistent, but do not establish board approval
or manufacturing readiness.

The `net.numbered_returns` review groups indexed return labels such as
`GND1`/`GND2`, `0V_PWM_1`/`0V_PWM_2`, and identifier-prefix forms including
`USB1_GND`/`USB2_GND`, `CPU_1_GND`/`CPU_2_GND`, `CAN1_GND`/`CAN2_GND`,
`I2C1_0V`/`I2C2_0V`, and `SPI1_RET`/`SPI2_RET`. A prefix must be an ASCII
letter/digit identifier and cannot itself be a recognized return token. It
asks whether each family’s domains should be common, bonded, or intentionally
isolated; it does not infer that every port or processor domain must share
ground. The recognizer also accepts one letter after `GND` or `VSS` (for
example, `GNDA1`/`GNDA2` or `VSSA1`/`VSSA2`). Longer suffixes such as `VSSIO`
stay outside that pattern. Synthetic tests cover valid compact and delimited
identifiers, malformed-prefix controls, common-net controls, rule policy, and
exact-version native export.

The `net.return_labels_without_pin_roles` rule also recognizes bounded `AVSS`
and `DVSS` labels when at least two distinct populated return-like nets lack
attached native pin functions that name a return role. It emits a configurable
`REVIEW` prompt with the exact net and pin membership. The separate labels do
not establish whether the domains should be connected, bonded, or isolated.
Name-only `VGND` and bare `COM` labels are explicit negative controls; a real
project must use its authored connector and grounding requirements to state
which relationship applies.

The `mapped_check_runs` records distinguish an absent optional map
(`NOT_CONFIGURED`) from a map comparison that ran and found no mismatch
(`EVALUATED`, zero findings). The first slice covers the USB data-path, series
power-path, and power-sequence maps, which previously had no dedicated coverage
field. Each evaluated entry binds the exact map digest and native netlist
digest, reports the authored map-entry count and emitted finding count, and
retains the rule mode. A rule set to `off` is still evaluated so the report can
show its candidate findings with `RULE_OFF` disposition. A configured map with
no native netlist digest is `BLOCKED`. `NOT_CONFIGURED` means that no
project-authored requirement was supplied; it does not claim the topology is
not required. Other project maps keep their existing domain-specific coverage
reports.

## Record a decision in the project

Native `verify` and `ci --kicad` run design lint automatically for PCB and
schematic projects. Add `design_lint` inside the project's `tests/contract.json`
to record rule overrides or exact ignores. The report records the project-owned
contract's path and digest separately from the native schematic source hashes:

```json
{
  "design_lint": {
    "schema_version": "1",
    "rules": [
      {
        "rule_id": "connector.repeated_pin_function",
        "mode": "block",
        "reason": "Connector pin discrepancies require a reviewed decision"
      }
    ],
    "ignores": [
      {
        "rule_id": "net.numbered_returns",
        "fingerprint": "<64-character fingerprint from the report>",
        "reason": "Approved interface pinout keeps these two synthetic returns isolated"
      }
    ]
  }
}
```

The example is a fragment; preserve the existing `schema_version`, `validation`,
and other authored fields. The fingerprint covers the rule, subject, and exact
observed pin/net evidence. A changed connection produces a new fingerprint and
leaves the old ignore stale, so review the change and remove or replace that
decision. Duplicate decisions, unknown rules, and empty reasons fail schema
validation.

Each netlist rule defaults to `review`. Schematic geometry rules default to
`off` and run only when a project explicitly sets their mode to `review` or
`block`. A project can set `block` to make an open finding a policy failure or
`off` to disable a rule across that project; both require a reason, and the
report still shows findings under `RULE_OFF`.
In the shipped catalog, `pcb.required_fitted_reference` is the only rule that
defaults to `block`; it compares a project-authored population requirement
against source-bound native evidence. Heuristic rules default to `review` or
`off`; a project may promote a reviewed heuristic to `block` under its own
policy.
An exact ignore suppresses only one observed finding and remains visible with
its reason. Prefer exact ignores when only one pattern is intentional. A `PASS`
means all current lint findings were reviewed or disabled according to this
project policy; it does not approve the wiring.

## Require PCB return paths and declared isolation

The electrical analysis contract has a separate `pcb_return_paths` section
for the physical PCB stage. It requires the project to name exact pads, their
expected net and footprint, and which pads form one return domain. A direct
domain requires a common net and one native copper-connected pad group:

```json
{
  "pcb_return_paths": {
    "mode": "required",
    "basis": "Reviewed external connector return requirement",
    "domains": [
      {
        "id": "serial-returns",
        "basis": "Approved synthetic DB9 pinout",
        "topology": "direct",
        "endpoints": [
          {
            "pad": "J1.7",
            "net": "0V_SERIAL",
            "footprint": "Synthetic:DB9"
          },
          {
            "pad": "J2.7",
            "net": "0V_SERIAL",
            "footprint": "Synthetic:DB9"
          }
        ],
        "bonds": []
      }
    ]
  }
}
```

For a reviewed bond between differently named nets, use `"topology": "bonded"`
and list each fitted KiCad net-tie reference, exact footprint, and pad group in
`bonds`. Net-tie pad groups are checked against native KiCad data. The report
also compares the separately declared return domains for unintended shared
copper or fitted net ties, so intentional isolation stays explicit.

An endpoint can also declare `schematic_pin` and `schematic_identity`.
The identity names the exact native symbol, `part_id` (the schematic
`PART_ID` field), and its reviewed `basis`. Optional `pin_function` and
`pin_electrical_type` constrain the mapped native pin. For a bond, declare
the complete `schematic_nets` pad map and optionally a `schematic_identity`
with symbol, part ID and basis. Bond identity is component-scoped and does
not accept pin metadata. A mismatched identity prevents the mapped schematic
assignments from passing even when the footprint and nets match.

Set `"require_declared_bonds": true` inside `pcb_return_paths` to also
reject undeclared fitted net ties touching a reviewed domain. The inventory
follows native copper and that domain's verified declared ties. Unrelated
ties and DNP ties are excluded. Every declared bridge group must touch the
reviewed domain. Missing provenance, endpoints or declared bonds leaves the
inventory NOT_RUN. The default is false for existing
contracts. This checks KiCad net-tie declarations, and does not identify
resistors, cables or other components as conductive bonds.

Run the normal electrical analysis command to capture this evidence. The
adapter uses the project's digest-pinned KiCad 10 image, refills zones in
memory, and retains exact board, pad, net, footprint, DNP, copper-group,
connected zone UUID/layer, per-pad filled-island indexes and count, indexes no
observed pad touches, and net-tie evidence. The probe intersects each filled
island polygon with the pad's effective copper shape and retains the matching
zero-based indexes. Zone names are retained for review but are not treated as
stable identities. The
probe also retains via geometry, layer spans, via kind and multiplicity with
stable IDs derived from canonical geometry rather than KiCad's load-specific
object UUIDs. Each pad records the vias in its native copper component. Reports
show their positions and layer transitions; they do not infer an ordered route
through the tracks or calculate capacity. The board source is mounted read-only
and is never saved by the probe. The currently supported native API boundary is
KiCad 10.

The native fixture lane checks direct same-net routes across layers and retains
the transition via's geometry and per-endpoint component membership in both the
connected and open controls. It also checks same-net front/back return planes
with matching pad/net assignments: the unstitched fault has separate copper
groups, and its paired control adds one plated through via. This synthetic
topology is based on the failure class in the public
[cohort copper-LVS issue](https://github.com/rjwalters/kicad-tools/issues/3787);
no source board or candidate code was copied. The lane also checks a connected copper plane and
same-net split planes, including a connected return plane with an additional filled island that has
no pad anchor. That index is review evidence; the tool does not infer that the island is
electrically isolated or defective. The lane checks a fitted net tie between two distinct return
nets and the same bond marked DNP. The net-tie controls retain the exact footprint, pad group,
population state, and the two separate native copper groups at its pads. KiCad reports the zone
identity for each pad, while pad connectivity groups show whether the returns actually share copper.
The synthetic same-net plane fault/control boards and their digests are listed in the
[plane-stitching fixture notes](../tests/fixtures/design_lint/pcb-return-plane-stitching/README.md).
The zone controls include SMD and plated through-hole pads on split planes; the probe preserves
polygon holes and maps each pad to the island indexes its copper shape touches. Two additional
controls declare separate return domains: one keeps both domains disconnected, and one adds a fitted
net tie that must make the isolation check fail. If KiCad says a pad connects to a zone but no
filled island intersects its effective copper shape, evidence capture fails instead of emitting an
incomplete island map. These indexes describe KiCad's current board geometry.

Older electrical contracts remain readable, but `pcb_return_paths` now starts
as `pending` and keeps coverage open until the project declares requirements or
an explicit not-applicable reason. Set it to `not_applicable` for a reviewed
schematic-only project or when no PCB return-path requirement applies. A
missing contract is a coverage gap; this tooling does not infer common grounds
from connector names or similar pin functions.

A logical pad with multiple physical centers can merge disconnected copper
in the native inventory. Legacy evidence can also omit physical centers.
Return connectivity touching either case remains NOT_RUN until individual
physical pad connectivity can be established.
The same limitation applies to isolation and bond inventory. Separate return
domains also receive a logical-isolation check. Sharing a native net fails
that check even when their copper islands are disconnected. Physical
isolation and logical isolation remain separate results.

Each return domain can optionally declare `via_limits` with a reviewed `basis` and one or more
`minimum_count`, `minimum_center_spacing_nm`, `maximum_endpoint_distance_nm`, `minimum_diameter_nm`,
`minimum_drill_nm` or `minimum_annular_width_nm` values. An optional `kind` selects through, blind,
buried or micro vias. An optional `layer_span` names two distinct canonical copper layers and
selects vias with those exact endpoints in either order. The native stack must include both layers.
The screen checks native via membership in the domain's copper component, including declared fitted
ties. Missing matching vias yields NOT_RUN for dimensions, or FAIL for an explicit minimum count.
Spacing compares the closest distinct centers using exact squared distance and needs at least two
centers. Optional endpoint proximity compares each reviewed pad center with its nearest matching via
center. This straight-line measurement does not establish a routed path length.
An optional `net` limits the via screen to one exact native net. This is
useful for bonded return domains spanning multiple nets.
An optional `minimum_endpoint_via_count` requires that many distinct matching
via centers within the configured maximum distance of each reviewed pad.
It does not establish current sharing or routed length.
Use `endpoint_via_count_overrides` to set a different positive count for
particular reviewed pad references. Overrides also apply to distinct allocation.
Use `endpoint_distance_overrides_nm` for pad-specific maximum radii.
Both local proximity and distinct allocation use the corresponding radius.
Set `require_same_net_endpoint_vias` to restrict local counts and allocation
to vias on each endpoint pad’s own native net in a bonded domain.
An optional `bank_current.unavailable_center_count` screens the remaining
aggregate capacity after that many distinct eligible via centers are lost.
The reviewed per-via allowance and allocation basis still apply. The screen
does not establish actual current sharing or the likelihood of a failure.
Set `require_distinct_endpoint_via_allocation` when each endpoint must have
its own distinct via centers. The allocation checks geometric feasibility across
all endpoints. It does not establish actual current sharing.
Set `require_single_loss_endpoint_via_allocation` to repeat the distinct
allocation after removing each physical center in turn. Every removal must
leave a feasible allocation. This can be more expensive on large via banks.
Set `endpoint_via_loss_count` to an integer of at least two to require
feasible distinct allocation after every loss set of that size. It requires
`require_distinct_endpoint_via_allocation`. Coincident vias count as one
physical center. Above 4,096 loss sets, a bounded minimum-cut calculation
checks the spare distinct centers available to every endpoint subset.
Graphs exceeding the calculation budget return NOT_RUN. The screen does not
establish actual current sharing.
Set `require_redundant_stitch_hops` with `maximum_stitch_hop_nm` to require
the geometric center graph to remain connected after removal of any one
center. At least three distinct centers are required. This check does not
establish shared-layer continuity, routed redundancy or current sharing.
When the shared-layer hop option is also enabled, a second redundancy check
requires the surviving graph to use hops between vias sharing a copper layer.
It requires schema 18 layer evidence and leaves ambiguous coincident spans
unverified. Shared layers alone do not establish copper connectivity.
Set `require_endpoint_via_barrel_eligibility` to count only vias passing
the configured barrel screen. This requires both the count and barrel screen. Count uses distinct
physical centers, with no credit for coincident vias. Incomplete source evidence or disconnected
endpoints yields NOT_RUN. Annular width uses the smallest native nominal diameter across the via
span and the drill half-difference. Schema 18 records each layer's nominal diameter. Older snapshots
without layer widths cannot establish diameter or annular limits. An optional
`maximum_annular_radial_loss_nm` subtracts a reviewed per-side loss from nominal annular width
before comparison. It requires `minimum_annular_width_nm`. The project must account for applicable
fabrication tolerances in its stated bound; the tool does not infer them from drill size.
An optional `maximum_drill_nm` screens the native drill against a reviewed upper bound.
An optional `maximum_diameter_nm` checks the widest native copper layer.
An optional `minimum_copper_gap_nm` checks straight-line edge gaps between
matching circular via lands on shared native copper layers. It requires schema
18 layer widths. A single via provides no pair for comparison.
An optional `maximum_nearest_center_spacing_nm` requires every distinct via
center to have another matching center within the reviewed distance. This
screen does not establish a continuous stitching path.
An optional `maximum_stitch_hop_nm` requires all matching distinct via centers
to form one geometric graph with hops within the bound. This does not prove
electrical connectivity between neighboring centers.
Set `require_shared_layer_stitch_hops` to additionally require each graph edge
to share a native copper layer. This requires schema 18 layer widths. Shared
layers and proximity alone do not prove a copper connection between vias.
An optional `barrel_screen` compares a reviewed maximum current per via
with a uniform DC current-density limit. Supply `basis`, `conditions`,
`maximum_current_per_via_a`, `minimum_radial_plating_nm`,
`maximum_bore_reduction_nm`, and `maximum_current_density_a_per_mm2`.
The conservative annular area uses the native drill less the reviewed bore
reduction and the minimum radial plating. A nonpositive finished bore fails.
The screen does not estimate temperature rise, current sharing, or via life.
An optional `dc_loss_limit` within `barrel_screen` accepts a reviewed `basis`,
`maximum_resistivity_nanoohm_m`, `maximum_barrel_length_um`, and at least one
of `maximum_drop_v` or `maximum_loss_w`. It uses the same conservative barrel
area and the authored per-via current to compare uniform DC voltage drop and
Joule dissipation. The resistivity must cover the operating temperature.
For a loss-only screen, omit `maximum_current_density_a_per_mm2` and supply
`dc_loss_limit`. At least one density or loss limit is required.
Contact resistance, spreading resistance and thermal feedback remain outside
this calculation.

An optional `aspect_limit` compares reviewed drill depth in micrometers against
the native drill and a maximum ratio in thousandths. Supply the applicable
depth for the selected via kind and span.
The contract rejects inverted bounds. The screen
does not establish finished plating, current capacity or thermal performance.

This check proves connectivity only in KiCad's current board model. It does
not prove manufactured continuity, electrical capacity, bond impedance,
fabrication readiness, or first-article acceptance. A separate review and
physical continuity test remain necessary for those claims. For a declared net
tie, the check verifies the native pad group, footprint identity, and DNP state;
it does not prove that the footprint contains conductive copper joining those
pads. Review that footprint geometry and verify continuity on a first article.

## Declare I2C responder addresses

Address checks need an explicit project map in `design_lint.i2c_address_map`.
The map declares each responder, exact symbol identity, SDA/SCL pins, and
static-address basis. Strapped addresses also map every checked address bit to
a symbol pin, pin function, and exact nets for logic low and high:

```json
{
  "design_lint": {
    "i2c_address_map": {
      "basis": "Synthetic approved controller and responder pinout",
      "segments": [
        {
          "id": "main",
          "sda_net": "I2C_SDA",
          "scl_net": "I2C_SCL",
          "responders": [
            {
              "reference": "U1",
              "expected_symbol": "Synthetic:EEPROM",
              "sda_pin": "U1.1",
              "scl_pin": "U1.2",
              "mode": "strapped",
              "address": 80,
              "address_bits": [
                {
                  "bit": 0,
                  "pin": "U1.3",
                  "function": "A0",
                  "low_net": "GND",
                  "high_net": "+3V3"
                }
              ],
              "basis": "Synthetic part pinout and reviewed 7-bit address 0x50"
            },
            {
              "reference": "U2",
              "expected_symbol": "Synthetic:EEPROM",
              "sda_pin": "U2.1",
              "scl_pin": "U2.2",
              "mode": "fixed",
              "address": 81,
              "address_bits": [],
              "basis": "Synthetic part has a fixed 7-bit address 0x51"
            }
          ]
        }
      ]
    }
  }
}
```

Addresses are seven-bit values written as decimal JSON integers. `fixed` means
the reviewed map supplies the static address and no address-pin mappings.
`strapped` means each listed bit must resolve to exactly its declared low or
high net; the scanner derives the observed address from those source-bound
assignments. `dynamic` accepts no static value or address pins and remains an
explicit coverage gap. This example uses synthetic identifiers and values.

The mismatch and collision rules default to `review`; project overrides can
set either to `block` or `off` with a reason. A mismatch finding is emitted
only for a complete strapped responder. A collision finding includes complete,
fitted responders whose observed addresses match on the same declared segment.
The native netlist hash, symbol identity, bus-pin nets, address-pin functions,
and resolved strap bits appear in the coverage report. DNP responders are
excluded from collision groups. Unresolved or dynamic entries keep coverage
incomplete, so they cannot be mistaken for proven unique addresses.

The map is a reviewed requirement, not a device database. This check does not
discover unlisted or off-board responders, firmware-selected addresses, reset
state changes, or mux isolation by itself. Each electrically isolated mux
channel must be represented as a separate segment with distinct signal nets;
the model rejects segments that share either signal net. Correctness of the
part pinout, address basis, and segment map remains a project review decision.

The report's `i2c_address_coverage` is `NOT_REQUESTED` when no map exists,
`COMPLETE` when every mapped responder has source-bound static or not-fitted
coverage, `INCOMPLETE` when an entry is unresolved or dynamic, and `BLOCKED`
when trusted native evidence is unavailable. An incomplete map keeps lint at
`REVIEW`; a blocked map keeps it `BLOCKED`.

`bus.i2c_unmapped_address_pin` adds a configurable `REVIEW` when a mapped
responder has current complete bus-pin evidence or an explicit dynamic
disposition and its native symbol exposes
an `A0`/`A1`, `ADDR`, `SA0`, or similar bounded address-like function that is
absent from `address_bits`. It reports the exact native pin function and net.
This can reveal a partial address map that otherwise appears complete. Pin
function text is only a review clue: the rule does not assert that the pin is
an address strap, infer its value, or modify the authored map. Projects can
promote, disable, or ignore a finding after review.
The synthetic native fault/control schematic and its source hash are documented
in [the fixture README](../tests/fixtures/design_lint/i2c-address-pin-coverage-native/README.md).

`bus.i2c_address_mismatch` and `bus.i2c_address_collision` remain configurable
`REVIEW` rules and now also have source-to-netlist fixture coverage. The native
lane checks one duplicate-address fault, one strap-to-map mismatch, and quiet
controls against repeated KiCad exports. The address map is still explicit:
native symbol functions and nets provide evidence for the declared pins, but
they do not prove the commercial part pinout, off-board devices, mux isolation,
or firmware-selected addresses. The [I2C address review fixture README][]
contains the synthetic cases and exact native run.

[I2C address review fixture README]: ../tests/fixtures/design_lint/i2c-address-review-native/README.md

Select the typed I2C address regressions and exact-version native lane with:

```sh
.venv/bin/python -I -m pytest tests/test_i2c_address_straps.py tests/test_i2c_address_collisions.py \
  -m 'design_lint and interface_lint and (design_lint_rule(rule_id="bus.i2c_address_mismatch") or design_lint_rule(rule_id="bus.i2c_address_collision"))'

KICAD_RUN_NATIVE_I2C_ADDRESS_REVIEW_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_address_review_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad'
```

Select its focused regressions and exact-version native lane with:

```sh
.venv/bin/python -I -m pytest tests/test_i2c_unmapped_address_pins.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_unmapped_address_pin")'

KICAD_RUN_NATIVE_I2C_ADDRESS_PIN_COVERAGE_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_unmapped_address_pins_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_unmapped_address_pin")'
```

## Review external-interface protection coverage

Connector pinout coverage and protection applicability are separate project
decisions. When an interface pin is mapped in the project connector catalog,
design lint asks for a protection disposition. Record `required` with an exact
device channel map, or `not_required` with the review basis. This records that
each mapped interface pin was considered; it does not recommend protection
for every pin. USB-C CC, VBUS, and ground pins already covered by the USB-C
electrical contract are reported as handled there. A connector signal whose
observed net matches a pin in that contract's exact protector map is also
handled there, avoiding duplicate prompts.

Add the map to `tests/contract.json` under `design_lint.external_protection_map`:

```json
{
  "design_lint": {
    "external_protection_map": {
      "basis": "Synthetic reviewed connector and protector pinout",
      "interfaces": [
        {
          "connector_reference": "J1",
          "expected_connector_symbol": "Synthetic:UsbPort",
          "expected_connector_footprint": "Synthetic:USB-C",
          "connector_pin": "J1.1",
          "signal_net": "USB_DP",
          "disposition": "required",
          "basis": "Synthetic reviewed direct clamp channel",
          "channels": [
            {
              "device_reference": "D1",
              "signal_pin": "D1.1",
              "reference_pin": "D1.2",
              "reference_net": "GND"
            }
          ]
        },
        {
          "connector_reference": "J1",
          "expected_connector_symbol": "Synthetic:UsbPort",
          "expected_connector_footprint": "Synthetic:USB-C",
          "connector_pin": "J1.2",
          "signal_net": "USB_DM",
          "disposition": "not_required",
          "basis": "Synthetic approved module provides protection"
        }
      ],
      "devices": [
        {
          "reference": "D1",
          "expected_symbol": "Synthetic:TVS",
          "expected_footprint": "Synthetic:SOD323",
          "pin_nets": {
            "D1.1": "USB_DP",
            "D1.2": "GND"
          }
        }
      ]
    }
  }
}
```

The connector symbol and footprint are checked for each declared interface
pin. Required channels name a protector signal pin and reference pin, while the
device map accounts for every native symbol pin with an expected net or an
explicit reason for an unmapped pin. A missing applicability decision is a
review finding. A stale connector or device identity, changed pin inventory,
DNP required device, or changed net assignment makes the mapped coverage
incomplete and emits `protection.mapped_device_mismatch`; a project may set
that rule to `block` after reviewing the requirement. The current topology
models direct shunt channels. It does not model series protection paths.

This contract verifies the authored symbol-level mapping against KiCad's
source-bound native netlist. It does not validate datasheet pinout truth,
clamp voltage, pulse rating, capacitance, package suitability, placement,
return-via geometry, copper continuity, or protection effectiveness. An
intentionally isolated or integrated-protection design needs a clear
`not_required` basis. These checks are synthetic-validated and use no private
board fixtures.

## Review a mapped USB connector-to-PHY data path

`bus.usb_generic_connector_phy_pair_review` provides an additional coverage
prompt when a complete generic connector pin inventory has generic `Pin_N`
contacts on the exact positive and negative nets of one recognized USB 2.0 PHY
port. It asks the reviewer to confirm the connector type and pinout and add an
exact data-path map if the connector is part of that interface. A matching
connector/PHY/port map suppresses the prompt. The rule does not infer USB from
net names, decide that any contacts should be tied together, or prove a path or
PCB copper; project policy can set it to `block` or `off`, and exact reviewed
findings can be ignored.

USB 2.0 data-line series components depend on the selected PHY. Do not treat a
connector name or D+/D− labels as a universal resistor requirement. Add
`design_lint.usb_data_path_map` to `tests/contract.json` only after reviewing
the selected PHY's requirements. Each entry identifies the connector, PHY,
exact D+/D− pins, expected nets, and either a direct path or one fitted series
resistor per line.

```json
{
  "design_lint": {
    "usb_data_path_map": {
      "basis": "Synthetic USB data path contract",
      "interfaces": [
        {
          "id": "external-usb-phy",
          "basis": "Synthetic PHY datasheet review selects 27R series components",
          "connector_reference": "J1",
          "expected_connector_symbol": "Synthetic:UsbA",
          "expected_connector_footprint": "Synthetic:USB-A",
          "phy_reference": "U1",
          "expected_phy_symbol": "Synthetic:TUSB2036",
          "expected_phy_footprint": "Synthetic:QFN",
          "positive": {
            "line": "D+",
            "connector_pin": "J1.1",
            "phy_pin": "U1.1",
            "connector_net": "USB_DP_PORT",
            "phy_net": "USB_DP_PHY",
            "topology": "series_resistor",
            "series_resistor": {
              "reference": "R1",
              "expected_symbol": "Device:R",
              "expected_footprint": "Synthetic:0603",
              "minimum_ohms": 27,
              "maximum_ohms": 27
            }
          },
          "negative": {
            "line": "D-",
            "connector_pin": "J1.2",
            "phy_pin": "U1.2",
            "connector_net": "USB_DM_PORT",
            "phy_net": "USB_DM_PHY",
            "topology": "series_resistor",
            "series_resistor": {
              "reference": "R2",
              "expected_symbol": "Device:R",
              "expected_footprint": "Synthetic:0603",
              "minimum_ohms": 27,
              "maximum_ohms": 27
            }
          }
        }
      ]
    }
  }
}
```

For a documented integrated PHY with no external series parts, declare
`topology: "direct"`, set `connector_net` and `phy_net` to the same net, and
omit `series_resistor`. The project remains responsible for the PHY decision
and its basis. The rule defaults to `review`; a project can set
`bus.usb_data_path_mismatch` to `block` or `off`, or exactly ignore a reviewed
finding. A passing schematic comparison does not prove resistor suitability,
placement, PCB copper continuity, USB-C role behavior, or USB 3.x routing.

For a reviewed direct USB SuperSpeed pair, add a `superspeed_interfaces`
entry to the same map. It names one complementary connector/PHY signal-family
pair, the exact positive and negative endpoint pins and nets, every return pin
on both endpoints, and the project-approved relationship. A full-duplex link
uses one entry for each direction. Example:

```json
{
  "superspeed_interfaces": [
    {
      "id": "usb-ss-tx-to-rx",
      "basis": "Reviewed connector and PHY pin tables, revisions 2 and C",
      "connector_reference": "J1",
      "expected_connector_symbol": "Connector:USB_A",
      "expected_connector_footprint": "Synthetic:USB-A",
      "phy_reference": "U1",
      "expected_phy_symbol": "Vendor:UsbPhy",
      "expected_phy_footprint": "Synthetic:QFN",
      "connector_signal_family": "USB SuperSpeed TX",
      "phy_signal_family": "USB SuperSpeed RX",
      "connector_positive_pin": "J1.1",
      "phy_positive_pin": "U1.1",
      "positive_net": "SS_TX_P",
      "connector_negative_pin": "J1.2",
      "phy_negative_pin": "U1.2",
      "negative_net": "SS_TX_N",
      "connector_reference_pins": [
        {"pin": "J1.3", "net": "USB_GND"}
      ],
      "phy_reference_pins": [
        {"pin": "U1.3", "net": "BOARD_GND"}
      ],
      "reference_policy": "separate_nets"
    }
  ]
}
```

`reference_policy` accepts `common_net`, `separate_nets`, or `bonded`. A
`bonded` entry also includes the exact two-pin component identity and both
side-pin net assignments, using the same `reference_bond` shape documented
below. A matching entry resolves only the named direct pair and reference-pin
decision. Stale identities, data pin/net assignments, reference inventories,
or a required bond produce `bus.usb_data_path_mismatch`; a split-reference
review remains visible when the policy map does not match. This schematic
comparison does not prove bond conduction, PCB copper continuity, external
grounding, lane routing, or signal integrity.

A reviewed path through one multi-pin component can use
`topology: "inline_component"` on both data lines and an `inline_component`
map on the interface. Name the exact component symbol and footprint, the four
component pins that carry connector-side and PHY-side D+/D−, and every native
component pin's expected net or explicit unconnected state. For example:

```json
{
  "inline_component": {
    "reference": "U2",
    "expected_symbol": "Synthetic:UsbProtection",
    "expected_footprint": "Synthetic:QFN",
    "positive_connector_pin": "U2.1",
    "positive_phy_pin": "U2.2",
    "negative_connector_pin": "U2.3",
    "negative_phy_pin": "U2.4",
    "pins": [
      {"pin": "U2.1", "disposition": "net", "net": "USB_DP_PORT"},
      {"pin": "U2.2", "disposition": "net", "net": "USB_DP_PHY"},
      {"pin": "U2.3", "disposition": "net", "net": "USB_DM_PORT"},
      {"pin": "U2.4", "disposition": "net", "net": "USB_DM_PHY"},
      {"pin": "U2.5", "disposition": "net", "net": "BOARD_GND"},
      {"pin": "U2.6", "disposition": "unconnected"}
    ]
  }
}
```

This is a project-authored netlist contract, not automatic recognition of
protection parts. The map must account for the complete symbol pin inventory;
the tooling compares every declared assignment with native netlist evidence.
It cannot establish that the selected symbol pins match the device datasheet,
that the component conducts or protects as intended, or that board copper
completes the route. Multiple inline devices and multi-hop paths remain outside
this contract.

For a multiport hub, add one interface entry for each exact connector, PHY port
group, and inline component. A map for one port does not cover a sibling port;
a stale map reports against its own interface while current sibling maps remain
in force. Each interface still supports only one inline path component.

A multi-pin part that shunts D+/D− can be declared under `protection_shunts`.
For a direct connector-to-PHY path, its data pins use the shared net for each
line. One exact mapped inline-component path can also include a separately
mapped protection shunt on either the connector side or PHY side of each line.
The direct-path map shape is:

```json
{
  "protection_shunts": [
    {
      "reference": "U6",
      "expected_symbol": "Synthetic:UsbProtectionArray",
      "expected_footprint": "Synthetic:DFN-6",
      "data_pins": [
        {"pin": "U6.1", "line": "D+", "net": "USB_DP"},
        {"pin": "U6.3", "line": "D-", "net": "USB_DM"}
      ],
      "pins": [
        {"pin": "U6.1", "disposition": "net", "net": "USB_DP"},
        {"pin": "U6.2", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.3", "disposition": "net", "net": "USB_DM"},
        {"pin": "U6.4", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.5", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.6", "disposition": "unconnected"}
      ]
    }
  ]
}
```

To combine the inline path shown above with a protection array, add a
`protection_shunts` entry to the same interface. Each data pin names the exact
connector-side or PHY-side net from that interface's D+/D− path:

```json
{
  "protection_shunts": [
    {
      "reference": "U6",
      "expected_symbol": "Synthetic:UsbProtectionArray",
      "expected_footprint": "Synthetic:DFN-6",
      "data_pins": [
        {"pin": "U6.1", "line": "D+", "net": "USB_DP_PORT"},
        {"pin": "U6.3", "line": "D-", "net": "USB_DM_PHY"}
      ],
      "pins": [
        {"pin": "U6.1", "disposition": "net", "net": "USB_DP_PORT"},
        {"pin": "U6.2", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.3", "disposition": "net", "net": "USB_DM_PHY"},
        {"pin": "U6.4", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.5", "disposition": "net", "net": "BOARD_GND"},
        {"pin": "U6.6", "disposition": "unconnected"}
      ]
    }
  ]
}
```

This map makes the multi-pin part eligible for the USB peer-reference review
only when its exact identity, full native pin inventory, every assignment, and
data-net membership match. A changed or incomplete map fails closed. It can
make a split-reference data path reviewable when no reference policy is
authored; adding common_net, separate_nets, or bonded requires the separately
reviewed endpoint reference-pin decision above. The lint does not decide that
the protection ground must join either endpoint, and the schematic map does not
prove the device's datasheet pinout, protection performance, or PCB copper
continuity. A combined map supports exactly one inline-component path with a
mapped protection shunt on the direct connector-side or PHY-side nets. Series
resistor paths, multiple inline devices, and other multi-hop paths remain
unsupported.

For a direct D+/D− interface whose reference decision has also been reviewed,
add the endpoint pin and net assignments to the same interface entry. Both
endpoints need at least one explicit reference pin; multiple pins per endpoint
must all use that endpoint's one declared net. `common_net` requires one shared
net name, while `separate_nets` records distinct expected nets. `bonded` records
two distinct endpoint nets and one exact passive two-pin component intended to
connect them:

```json
{
  "connector_reference_pins": [
    {"pin": "J1.4", "net": "BOARD_GND"}
  ],
  "phy_reference_pins": [
    {"pin": "U1.3", "net": "BOARD_GND"}
  ],
  "reference_policy": "common_net"
}
```

For a designed bond, add the exact component identity and pin assignments:

```json
{
  "connector_reference_pins": [
    {"pin": "J1.4", "net": "USB_GND"}
  ],
  "phy_reference_pins": [
    {"pin": "U1.3", "net": "BOARD_GND"}
  ],
  "reference_policy": "bonded",
  "reference_bond": {
    "reference": "R3",
    "expected_symbol": "Device:R",
    "expected_footprint": "Synthetic:0603",
    "expected_value": "0R",
    "side_a_pin": "R3.1",
    "side_b_pin": "R3.2",
    "side_a_net": "USB_GND",
    "side_b_net": "BOARD_GND"
  }
}
```

This records the project's decision and lets lint check the exact native pin
assignments and, for a bond, the exact fitted component identity and its native
pin-to-net assignments. It does not prove that the component conducts, that
separate nets are joined elsewhere, or that a common net has continuous PCB
copper. Without this explicit map, the
USB peer heuristic asks for review when the two endpoints use distinct
reference nets. `bus.usb_data_path_mismatch` reports a stale mapped pin or net.

The source-bound regression exports synthetic integrated-PHY,
external-PHY-series-resistor, resistor-bypass, split-reference, and
common-reference schematics plus USB-C duplicate-contact and two-pin shunt
fault/control cases with digest-pinned KiCad 10.0.0 and 10.0.5. It
checks the mapped topology and peer-reference heuristic against each native
netlist and compares repeated parsed netlists for stable content. Both
reference cases keep the data paths intact; the split-reference fault produces
one reference review and the common-reference control produces none. This
exercises schematic export and typed lint behavior, not native ERC or PCB
copper. See the [data-path fixture README] and the
[peer-reference fixture README] for source hashes and reproduction details.

[data-path fixture README]: ../tests/fixtures/design_lint/usb-data-path-native/README.md
[peer-reference fixture README]: ../tests/fixtures/design_lint/usb-peer-reference-native/README.md

## Review asymmetric USB 2.0 D+/D- series paths

`bus.usb_data_pair_series_path_asymmetry` asks for review when a complete
supported connector-to-PHY data pair has one fitted `Device:R` on only one
line, or when both lines have parseable but unequal nominal resistor values.
Direct/direct paths, equal values, equivalent values such as `27R` and
`0.027k`, and two values the parser cannot compare stay quiet. The finding
shows the exact connector and PHY pins, nets, resistor identity/value, and USB
port group.

This defaults to `review`. It does not establish that a resistor is required,
recommend a value, or prove signal integrity. An authored
`design_lint.usb_data_path_map` for the exact connector, PHY, and port group
owns the topology decision and suppresses this prompt; stale connectivity is
reported by `bus.usb_data_path_mismatch`. Inline or multi-pin devices, muxes,
retimers, multi-hop paths, incomplete inventories, and USB SuperSpeed are
outside the heuristic.

The focused synthetic and CLI/MCP regressions are:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_usb_series_path_balance.py \
  tests/test_design_lint_mcp_parity_usb_series_path_balance.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_data_pair_series_path_asymmetry")'
```

The exact KiCad 10.0.0 and 10.0.5 native fault/control export lane is described in the
[synthetic fixture record](../tests/fixtures/design_lint/usb-series-path-asymmetry-native/README.md).
The synthetic fault is one-sided 27R; the symmetric two-resistor control must stay quiet. Passing
that lane checks normalized schematic exports and source binding only, not ERC, electrical approval,
or PCB copper.

## Review generic connector contacts on a CAN transceiver pair

`bus.can_generic_connector_pair_review` asks for connector pinout review when
generic `Pin_N` contacts on a complete connector inventory appear on both exact
CANH and CANL nets of a fitted, completely inventoried U/IC endpoint. A
source-matched connector map assigning the contacts to CANH and CANL, or an
explicit `NOT_APPLICABLE` connector disposition, suppresses the prompt. Named
connector functions, DNP components, incomplete inventories, and ambiguous or
one-sided assignments stay quiet. The heuristic does not infer connector
identity, require power or return pins to be common, establish termination, or
prove PCB copper or off-board wiring. Project policy can set it to `block` or
`off`, or ignore an exact finding.

Synthetic generic-pin fault, named-role control, source-matched map,
incomplete-evidence, override, ignore, and mapping-order cases are covered.
Tooling-owned KiCad schematics are exported twice using digest-pinned KiCad
10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/can-generic-connector-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_generic_connector_pair_review")'

KICAD_RUN_NATIVE_CAN_GENERIC_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_generic_connector_pair_review")'
```

## Review generic connector contacts on an I2C pair

`bus.i2c_generic_connector_pair_review` asks for pinout review when a complete
connector has generic `Pin_N` contacts on both exact SDA and SCL nets of a
fitted, completely inventoried U/IC endpoint. A source-matched connector map
assigning those contacts to SDA and SCL, or an explicit `NOT_APPLICABLE`
connector disposition, suppresses the prompt. Named connector functions, DNP
components, incomplete inventories, ambiguous assignments, and one-sided
matches stay quiet. The heuristic does not infer connector identity, require
common grounds or power, establish bus topology, or prove copper or off-board
wiring. Project policy can set it to `block` or `off`, or ignore one exact
finding.

Synthetic generic-pin fault, named-role control, source-matched map, incomplete
evidence, override, ignore, and mapping-order cases are covered. Tooling-owned
KiCad schematics are exported twice using the digest-pinned KiCad 10.0.0 and
10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/i2c-generic-connector-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i2c_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_generic_connector_pair_review")'

KICAD_RUN_NATIVE_I2C_GENERIC_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_generic_connector_pair_review")'
```

## Review generic connector contacts on an I3C pair

`bus.i3c_generic_connector_pair_review` asks for pinout review when a complete
connector has generic `Pin_N` contacts on both exact I3C SDA and SCL nets from
one recognized channel of a fitted, completely inventoried U/IC endpoint. A
source-matched connector pin map assigning each generic contact to its observed
I3C role and exact net, or a reviewed `NOT_APPLICABLE` disposition, suppresses
the prompt. Named connector functions, DNP parts, incomplete inventories,
ambiguous assignments, same-net lines, and one-sided matches stay quiet. It
does not infer connector identity, I3C membership, common grounds or power,
off-board wiring, or PCB copper continuity. Project policy can set it to
`block` or `off`, or ignore one exact finding.

Synthetic tests cover fault/control behavior, pin-map and not-applicable
controls, ambiguity and DNP exclusions, policy overrides, stable behavior under
net renaming and input reordering, and multiple endpoint channels. Tooling-owned
schematics are exported repeatedly with digest-pinned KiCad 10.0.0 and 10.0.5;
see the
[fixture record](../tests/fixtures/design_lint/i3c-generic-connector-native/README.md).
CLI and MCP use the same typed evaluator, verified by a parity test.

```sh
.venv/bin/python -I -m pytest tests/test_i3c_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'

KICAD_RUN_NATIVE_I3C_GENERIC_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i3c_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'
```

## Review generic connector contacts on an SPI triad

`bus.spi_generic_connector_triad_review` asks for pinout review when a complete
connector has generic `Pin_N` contacts on the exact clock,
controller-to-peripheral data, and peripheral-to-controller data nets of one
fitted, completely inventoried U/IC endpoint. A source-matched connector map
assigning every generic contact to its observed role and exact net, or an
explicit `NOT_APPLICABLE` connector disposition, suppresses the prompt. Named
connector functions, DNP components, incomplete inventories, ambiguous
assignments, and partial matches stay quiet. The heuristic does not infer
connector identity, SPI participation, chip-select requirements, power/return
requirements, or PCB/off-board continuity. Project policy can set it to `block`
or `off`, or ignore one exact finding.

Synthetic generic-pin fault, named-role control, source-matched map, explicit
not-applicable disposition, incomplete evidence, override, ignore, and
mapping-order cases are covered. Tooling-owned KiCad schematics are exported
twice using digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/spi-generic-connector-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_spi_generic_connector_triad_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_generic_connector_triad_review")'

KICAD_RUN_NATIVE_SPI_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_spi_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_generic_connector_triad_review")'
```

## Review generic connector contacts on a UART pair

`bus.serial_generic_connector_pair_review` asks for pinout review when a
complete connector has generic `Pin_N` contacts on both exact TX/RX nets of a
fitted, completely inventoried U/IC endpoint. Native endpoint pin functions
and supported electrical directions identify the pair, so neutral net labels
still qualify. A source-matched TX/RX pin map or explicit `NOT_APPLICABLE`
connector disposition suppresses the prompt. Named connector functions, DNP
components, incomplete inventories, ambiguous assignments, duplicate roles,
same-net endpoints, and one-sided matches stay quiet. The heuristic does not
infer connector purpose or direction from labels, establish UART membership,
require common grounds or power, or prove copper or off-board wiring. It can
co-report with the separate label-based serial peer review when both patterns
apply. Project policy can set it to `block` or `off`, or ignore one exact
finding.

Synthetic neutral-label fault, named-role control, source-matched map,
not-applicable disposition, incomplete evidence, override, ignore, and
mapping-order cases are covered. Tooling-owned KiCad schematics are exported
twice using digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/serial-generic-connector-native/README.md).
An explicit label-only control confirms that `UART_TX` and `UART_RX` net names
do not replace native endpoint pin functions for this rule.

```sh
.venv/bin/python -I -m pytest tests/test_serial_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_generic_connector_pair_review")'

KICAD_RUN_NATIVE_SERIAL_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_serial_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.serial_generic_connector_pair_review")'
```

## Review a mapped crystal load network

An optional `drive_level` bounds crystal dissipation using maximum motional
RMS current squared times maximum ESR. Supply the reviewed allowance,
utilization fraction, conditions and basis. The calculation does not establish
actual motional current or crystal temperature.

An optional `startup_margin` compares reviewed minimum negative-resistance
magnitude with maximum crystal ESR and an authored minimum ratio. Supply
the operating conditions and basis for the bounds. The reported ratio
is a conservative screen using those inputs. It cannot establish startup,
drive level, or frequency accuracy without device characterization.

For asymmetric loads, optionally set `oscillator_node` on both load capacitors
to `input` and `output` respectively. The check binds each capacitor signal pin
to the corresponding oscillator node. Omit both to allow either assignment.
Optional `expected_oscillator_part_id`, `expected_resonator_part_id` and each
capacitor's `expected_part_id` bind exact native `PART_ID` fields. Missing or
changed IDs make coverage incomplete when configured.
Optional `expected_oscillator_input_function` and
`expected_oscillator_output_function` bind both native pin-function names.
Missing or changed functions reopen coverage for review.
An unlisted populated capacitor connecting the two oscillator nodes, or an
oscillator node and the reference, also reopens coverage. The report identifies
its pins and nets. The check does not infer the effect of arbitrary components.

Crystal checks require an explicit project-owned `design_lint.crystal_network_map`.
The map names each oscillator and resonator value, symbol, footprint, and
exact pins. It also names two load capacitors, their signal and reference pins,
acceptable nominal capacitor values, a target load range, and the assumed
stray-capacitance range. Omitting the map does not make the tool guess from a
`Y` reference, part value, or symbol description.

```json
{
  "design_lint": {
    "crystal_network_map": {
      "basis": "Synthetic reviewed oscillator requirements and pin map",
      "networks": [
        {
          "oscillator_reference": "U1",
          "expected_oscillator_value": "Synthetic MCU",
          "expected_oscillator_symbol": "Synthetic:Oscillator",
          "expected_oscillator_footprint": "Synthetic:SOIC-8",
          "oscillator_input_pin": "U1.1",
          "oscillator_output_pin": "U1.2",
          "resonator_reference": "Y1",
          "expected_resonator_value": "Synthetic 16 MHz crystal",
          "expected_resonator_symbol": "Device:Crystal",
          "expected_resonator_footprint": "Synthetic:Crystal-3225",
          "resonator_input_pin": "Y1.1",
          "resonator_output_pin": "Y1.2",
          "load_capacitors": [
            {
              "reference": "C1",
              "expected_symbol": "Device:C",
              "expected_footprint": "Synthetic:0603",
              "signal_pin": "C1.1",
              "reference_pin": "C1.2",
              "minimum_nominal_capacitance_pf": 15.0,
              "maximum_nominal_capacitance_pf": 47.0
            },
            {
              "reference": "C2",
              "expected_symbol": "Device:C",
              "expected_footprint": "Synthetic:0603",
              "signal_pin": "C2.1",
              "reference_pin": "C2.2",
              "minimum_nominal_capacitance_pf": 15.0,
              "maximum_nominal_capacitance_pf": 47.0
            }
          ],
          "reference_net": "GND",
          "minimum_target_load_pf": 10.0,
          "maximum_target_load_pf": 12.0,
          "minimum_stray_capacitance_pf": 1.0,
          "maximum_stray_capacitance_pf": 3.0,
          "basis": "Synthetic datasheet limits and authored stray-capacitance estimate"
        }
      ]
    }
  }
}
```

For the supported two-capacitor Pierce topology, the nominal estimate is
`C1*C2/(C1+C2) + Cstray`. The observed values must use an explicit `pF`, `nF`,
`uF`, `p`, `n`, or `u` suffix and fall within their authored nominal ranges.
The whole calculated range must fit inside the authored target range. Missing
or mismatched identities, pin inventories, pin assignments, or fitted parts
leave mapped coverage incomplete and create a review finding; an out-of-range
estimate creates the same catalogued review rule. Project policy can set the
rule to `block` or `off` with a reason, and exact finding ignores remain
source-evidence-specific.

The `crystal_network_coverage` report binds the comparison to the native
netlist digest and shows mapped pin nets, observed capacitance values, the
calculated range, target range, stray-capacitance assumption, and authored
basis. A separate two-pin part with an explicit capacitance value on an
oscillator signal and the reference net is flagged as a potential unlisted
load capacitor for review. Optionally set `tolerance_percent` and
`tolerance_basis` on both load capacitors. The calculation then includes
independent capacitor tolerance extremes alongside the stray range. This is
not proof of oscillator startup,
frequency accuracy, drive level, ESR margin, parasitics, layout quality, or environmental
performance. This rule is synthetic-validated only and does not use private
board fixtures.

## Review a mapped oscillator-module output path

`oscillator.output_load_path_mismatch` checks only output paths named in the
project's `design_lint.oscillator_output_path_map`. The project records the
reviewed module identity and output pin, every fitted load pin, and whether the
required topology is direct or uses one series resistor. A series map also
records the exact resistor identity, pin sides, and inclusive nominal
resistance range.
The optional `expected_output_function` binds the native pin-function name
on the module output. A missing or changed name produces a review finding.
Each load may also specify `expected_function` to bind its native pin name.
Set `review_unlisted_net_pins` to review unexpected fitted pins on either
mapped path net. List permitted extra pins in `additional_net_pins`. Each
listed pin must be fitted and connected to one of the path nets. This option
is disabled by default.

```json
{
  "design_lint": {
    "oscillator_output_path_map": {
      "basis": "Reviewed synthetic clock-module output requirements",
      "paths": [
        {
          "id": "clock-to-receivers",
          "basis": "Synthetic module datasheet requirement, revision A",
          "oscillator_reference": "X1",
          "expected_oscillator_value": "Synthetic clock module",
          "expected_oscillator_symbol": "Synthetic:ClockModule",
          "expected_oscillator_footprint": "Synthetic:ClockModule_4",
          "output_pin": "X1.1",
          "topology": "series",
          "load_pins": [
            {
              "reference": "U2",
              "pin": "U2.2",
              "expected_symbol": "Synthetic:Receiver",
              "expected_footprint": "Synthetic:SOIC8"
            }
          ],
          "series_resistor": {
            "reference": "R1",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:R_0603",
            "output_side_pin": "R1.1",
            "load_side_pin": "R1.2",
            "minimum_nominal_resistance_ohms": 22.0,
            "maximum_nominal_resistance_ohms": 47.0
          }
        }
      ]
    }
  }
}
```

Use `topology: "direct"` and omit `series_resistor` when that is the reviewed
requirement. Unmapped outputs are not guessed, and this rule never states that
every clock output needs a resistor. A mismatch creates a default-`REVIEW`
finding that project policy can set to `block`, `off`, or ignore by its exact
fingerprint. The comparison covers schematic netlist membership, fitted state,
mapped identities, and the authored nominal resistor range. For a series path,
it also reviews another recognized fitted two-terminal resistor across the same
output and load nets, including a zero-ohm bridge. It does not enumerate
non-resistor or multi-component parallel branches, resistor arrays, or hidden
electrical paths; nor does it check the PCB route, resistor tolerance, signal
integrity, waveform behavior, or whether the project-authored requirement is
electrically correct. Its test projects are synthetic; no product or
proprietary project is used. A focused, source-hashed native lane
also exports a 47R inclusive-boundary control and a 1 kOhm fault with
digest-pinned KiCad 10.0.0 and 10.0.5 images. It repeats both exports and
evaluates the native XML through the same typed rule service; its hosted result
is attached to the annotated lint tag. See the
[native fixture record](../tests/fixtures/design_lint/oscillator-output-native/README.md).

## Review an adjustable regulator feedback divider

The `power.regulator_feedback_mismatch` rule needs a project-owned
`design_lint.regulator_feedback_map`. The project must map the exact regulator
and resistor symbols, footprints, pins, output/reference nets, the feedback
reference-voltage bounds, the acceptable nominal resistor values, and the
target output range.

```json
{
  "design_lint": {
    "regulator_feedback_map": {
      "basis": "Synthetic reviewed adjustable-regulator requirements",
      "regulators": [
        {
          "id": "main-rail",
          "regulator_reference": "U1",
          "expected_regulator_value": "SYNTH-ADJ",
          "expected_regulator_symbol": "Synthetic:AdjustableRegulator",
          "expected_regulator_footprint": "Synthetic:SOIC-8",
          "output_pin": "U1.1",
          "expected_output_pin_function": "OUT",
          "feedback_pin": "U1.2",
          "expected_feedback_pin_function": "FB",
          "output_net": "REG_OUT",
          "reference_net": "GND",
          "upper_resistor": {
            "reference": "R1",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:0603",
            "feedback_pin": "R1.2",
            "rail_pin": "R1.1",
            "minimum_nominal_resistance_ohms": 178200.0,
            "maximum_nominal_resistance_ohms": 181800.0
          },
          "lower_resistor": {
            "reference": "R2",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:0603",
            "feedback_pin": "R2.1",
            "rail_pin": "R2.2",
            "minimum_nominal_resistance_ohms": 32670.0,
            "maximum_nominal_resistance_ohms": 33330.0
          },
          "minimum_feedback_reference_voltage_v": 0.792,
          "maximum_feedback_reference_voltage_v": 0.808,
          "minimum_target_output_voltage_v": 5.1,
          "maximum_target_output_voltage_v": 5.22,
          "basis": "Synthetic device reference bounds and board output requirement"
        }
      ]
    }
  }
}
```

The mapped output and feedback pin functions must also match the exported
symbol functions. The upper resistor's `rail_pin` must be on `output_net`; its `feedback_pin`
must share one net with the regulator FB pin and the lower resistor's
`feedback_pin`. The lower resistor's `rail_pin` must be on `reference_net`.
Both resistor values must parse as a supported nominal resistance and fall
within their authored ranges. The calculated interval is
`Vref*(1+Rupper/Rlower)`, using the observed nominal resistor values and the
authored minimum/maximum feedback reference voltages. The entire calculated
interval must fit inside the authored output range. A recognized fitted direct
resistor that also touches the feedback node makes the map incomplete because
the two-resistor equation would omit a DC path.

`regulator_feedback_coverage` binds the result to the native netlist digest and
reports each mapped pin's observed net, nominal resistor values, formula,
calculated interval, target interval, and authored basis. A missing pin,
stale identity, DNP part, unsupported value, wrong net, or extra recognized
feedback resistor is incomplete coverage. An out-of-range nominal value or
setpoint emits a finding that project policy can set to `block` or `off`.
Without a map the rule makes no claim about mapped or unmapped regulators;
fixed-output devices and alternate feedback topologies are not inferred.
If the nominal equation exceeds the supported finite numeric range, coverage
is incomplete and the report omits the calculated interval.

For a worst-case resistor interval, set `tolerance_percent` and
`tolerance_basis` on both mapped resistors. The calculation uses independent
upper/lower resistor extremes and reports the authored tolerance bases.
Omitting both retains the nominal calculation. Optionally supply
`feedback_input_current` with `minimum_a`, `maximum_a`, and `basis` to bound
signed current flowing into the FB pin. Positive current increases the required
output. The calculation adds `I_FB*Rupper` and evaluates independent voltage,
resistance and current corners. Without this field the calculation assumes zero
FB input current. Use reviewed limits for the relevant operating conditions.

This static check does not derive resistor tolerance or FB current limits, loop
stability, compensation, startup, load response, device ratings, copper
continuity, or feedback routing. Compensation capacitors do not affect the
nominal DC equation and are not evaluated. Existing power-connectivity checks
only verify authored source/load pin membership, so they remain unchanged when
a divider value changes; the synthetic regression confirms the new rule adds
that setpoint coverage. The exact-version native fixture lane exports a valid
divider, an out-of-range upper-resistor value, and a split feedback node twice
on KiCad 10.0.0 and 10.0.5. It verifies the mapped pin functions and nets,
component identities and values, repeatability, and ERC error absence against
the explicit synthetic map, including the target rule's fault/control finding.
The simplified control schematic may still receive unrelated advisory
findings, so this gate does not require the aggregate design-lint report to be
PASS. The fixtures do not validate an actual regulator, datasheet, or analog
performance. See the native fixture README and its case table:
[README](../tests/fixtures/design_lint/regulator-feedback-native/README.md).

An optional `power_limits` supplies upper and lower derated watt allowances,
a maximum utilization fraction and a reviewed basis. Both resistor tolerance
bounds are required. The DC calculation includes signed feedback current and
bounds upper I²R and lower Vref²/R independently. It excludes thermal rise,
transients and verification of the supplied ratings.

## Signal divider source resistance

An optional `source_resistance` object on a divider supplies
`minimum_ohms`, `maximum_ohms`, and a reviewed `basis`. The loaded DC
calculation treats this as a series Thevenin resistance and includes the
authored receiver current and resistor tolerances when present. Source voltage
is the open circuit voltage. Reactive impedance and transients are outside
this model.

An optional `driving_resistance` object supplies `maximum_ohms` and a
reviewed `basis`. It requires explicit source resistance bounds and both
resistor tolerance bounds. The check
compares the maximum parallel resistance of the lower resistor and the sum
of the source and upper resistor, including authored resistor tolerances.
This is a DC resistance limit, not a sampling or settling simulation.

An optional `acquisition_budget` supplies maximum sampling capacitance in pF,
maximum switch resistance in ohms, required time constants, available time in
ns, and a reviewed basis. It requires source resistance and both resistor
tolerance bounds. The checker
compares `(Rthevenin + Rswitch) * Csample * k` with the available time.
Optionally supply both `maximum_input_step_v` and `maximum_residual_error_v`.
The checker uses the stricter of the authored `k` and `ln(step / residual)`
for a positive residual target. The logarithm is conservatively rounded at
50-digit precision. The values describe a reviewed single-pole step response.
Alternatively, supply `maximum_input_step_v`, `adc_resolution_bits` and
`adc_full_scale_v` to use a half-LSB residual target of full scale divided by
`2 ** (bits + 1)`. Choose one residual target per budget.
A recognized fitted two pin capacitor touching the tap makes the estimate
incomplete. This single pole estimate excludes charge kickback and amplifier
dynamics. See [TI SBAA256B][sar-settling] for an example of the
related settling model; project requirements must supply the actual bounds.

[sar-settling]: https://www.ti.com/lit/an/sbaa256b/sbaa256b.pdf

An optional `upper_clamp` supplies a reviewed minimum positive clamp voltage,
maximum DC injection current in amperes, and basis. It requires source
resistance bounds and both resistor tolerances. The screen bounds positive
injection at the maximum source voltage using independent resistance bounds
and the minimum signed receiver current. With no receiver current specified,
the model assumes zero. An optional `lower_clamp` supplies
`clamp_below_reference_v`, `maximum_injection_a` and a basis. It bounds current
from the negative clamp using minimum source voltage and maximum signed
receiver current, with the same resistance requirements. Both screens exclude
transients, clamp dynamics, and supply-rail absorption. Those require separate review.

An optional `power_limits` object supplies reviewed derated upper and lower
allowances in watts, a maximum utilization fraction, and a basis. It requires
source resistance and both resistor tolerances. The DC calculation checks each
resistor at its maximum dissipation, including possible interior resistance
extrema. When receiver current is supplied, both signed current bounds and
source-voltage bounds are included. Transient dissipation remains outside scope.

An optional `voltage_limits` object supplies upper and lower allowable
absolute working voltages, a utilization fraction, and a basis. It requires
source resistance and both resistor tolerances. The calculation includes
signed receiver current when supplied. Voltage and power limits are evaluated
independently. Transient and pulse ratings remain outside this check.

## Review a mapped signal-input divider

Additional fitted tap peers with active or unknown electrical types leave the
single-receiver loading model incomplete. Unmapped passive peers also require
review because a connector or nonlinear component can load the tap. Recognized
capacitors are handled by the separate acquisition screen when requested.

Mapped divider calculations require unique native pin assignments and inventories.
Repeated occurrences, no-connect pins and contradictory evidence leave the
calculation incomplete.

`interface.signal_divider_input_range_mismatch` evaluates only entries in the
project's `design_lint.signal_divider_map`. Each entry names the receiver and
its native input pin, both resistor identities and terminals, source/tap/
reference nets, source and receiver voltage intervals, acceptable nominal
resistor ranges, and the review basis. Each resistor may also declare a
maximum tolerance percentage and its basis; both resistor bounds must be
present to enable worst-case interval checking. Without this map, the tool does not
infer a divider from two resistors, component references, or net names.

```json
{
  "design_lint": {
    "signal_divider_map": {
      "basis": "Reviewed synthetic sensor and ADC limits",
      "dividers": [
        {
          "id": "battery-monitor",
          "receiver_reference": "U1",
          "expected_receiver_value": "SYNTH-ANALOG",
          "expected_receiver_symbol": "Synthetic:AnalogMonitor",
          "expected_receiver_footprint": "Synthetic:SOIC-8",
          "receiver_pin": "U1.2",
          "expected_receiver_pin_function": "ADC_IN",
          "source_net": "SENSOR_OUT",
          "input_net": "ADC_IN",
          "reference_net": "GND",
          "upper_resistor": {
            "reference": "R1",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:0603",
            "divider_pin": "R1.2",
            "outer_pin": "R1.1",
            "minimum_nominal_resistance_ohms": 210000.0,
            "maximum_nominal_resistance_ohms": 230000.0,
            "maximum_tolerance_percent": 5.0,
            "tolerance_basis": "Reviewed resistor datasheet tolerance"
          },
          "lower_resistor": {
            "reference": "R2",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:0603",
            "divider_pin": "R2.1",
            "outer_pin": "R2.2",
            "minimum_nominal_resistance_ohms": 32000.0,
            "maximum_nominal_resistance_ohms": 34000.0,
            "maximum_tolerance_percent": 5.0,
            "tolerance_basis": "Reviewed resistor datasheet tolerance"
          },
          "minimum_source_voltage_v": 24.0,
          "maximum_source_voltage_v": 24.0,
          "minimum_input_voltage_v": 3.0,
          "maximum_input_voltage_v": 3.3,
          "basis": "Reviewed synthetic sensor maximum and receiver input interval"
        }
      ]
    }
  }
}
```

For each mapped divider, the checker compares exact component identities, fitted
state, native receiver pin function/type, terminal inventory, and net
assignments. It parses the nominal resistor values and calculates
`Vinput = Vsource * Rlower / (Rupper + Rlower)`. A changed or unsupported
topology becomes incomplete coverage; a nominal resistor value or calculated
input interval outside the authored limits produces a review finding. When the
project supplies a maximum tolerance and basis for both resistors, the checker
also calculates the conservative interval using the low/high resistor corners
and the authored source-voltage endpoints. A tolerance-bounded interval outside
the target produces a review finding even when the nominal value passes. The
default mode is `review`; project policy can set the rule to `block`, `off`, or
ignore an exact fingerprint. Rule-off and ignored findings remain visible in
the report.

The nominal calculation assumes a positive source and an unloaded, high-
impedance input. Tolerance bounds and their basis are project-authored inputs;
the checker does not verify those sources. Optionally supply `input_current`
with signed `minimum_a`, `maximum_a`, and `basis` to calculate the loaded
interval. Positive current flows into the receiver; the calculation subtracts
`I * (Rupper || Rlower)` from the unloaded tap voltage. Both resistor tolerance
bounds are included when supplied. Without current bounds the input is assumed
unloaded. When source resistance
is supplied, add it to the upper resistor before calculating the loaded
interval. The check does not model reactive source impedance, separate
protection leakage, transients, analog accuracy, or PCB copper connectivity.
For an optional positive DC clamp screen, supply `upper_clamp` with
`minimum_clamp_v`, `maximum_injection_a`, and a reviewed `basis`.
Source resistance bounds and both resistor tolerance bounds are required.
The calculation evaluates independent resistance corners at maximum source
voltage and minimum receiver current. It subtracts the lower-resistor current
and receiver current from the current delivered through the source and upper
resistor, with a floor of zero. An omitted receiver-current bound is treated
as zero. Retained decimal resistance values and resistor order allow report
validation to replay the calculation and its inclusive limit.
Nominal and tolerance-only input voltage results, loaded DC voltage and maximum driving
resistance results are also replayed
against retained source, receiver-current and resistance bounds. Where resistor
tolerances are omitted for a loaded DC calculation, nominal values are used.

Optional `source_load_limits` declares a signed `minimum_a`, `maximum_a`
and reviewed `basis` for current delivered by the source. Source resistance
and both resistor tolerances are required. The source-current bounds include
signed receiver loading and are replayed with the retained resistance evidence.

Optional `fault_limits` declares `minimum_input_v`, `maximum_input_v` and
a reviewed `basis` for a single ideal resistor open or short. Source
resistance and both resistor tolerances are required. The four scenarios
retain their individual DC bounds and are replayed on report validation.
An open upper resistor leaves the lower resistor and receiver current,
while an open lower resistor leaves the source and upper resistor.
The model excludes clamp conduction, transient behavior and simultaneous faults.
A floating input with no DC return cannot be evaluated by this model.

Optional `power_limits` and `voltage_limits` compare each resistor's worst-case
DC dissipation and absolute working voltage with reviewed allowances and
utilization. Both require source resistance and resistor tolerance bounds.
Report validation replays these calculations from retained decimal resistance,
source and signed receiver-current evidence. Changed results or limits cannot
establish complete coverage.

This screen assumes an ideal clamp at the reviewed voltage. It does not
establish clamp behavior, supply rail absorption, transient energy, negative
injection, or compliance with combined device injection limits. Review those
separately using the applicable device specifications.

An ERC-clean schematic export cannot verify the physical return path.
The tooling-owned synthetic fault/control cases do not represent a
product board. The native fixtures repeat with digest-pinned KiCad 10.0.0 and
10.0.5; the CLI and MCP reports use the same typed service.
The [synthetic native fixture README](../tests/fixtures/design_lint/signal-divider-native/README.md)
records each case and its intended result.

```sh
.venv/bin/python -I -m pytest -q tests/test_signal_divider_contract.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch")'

KICAD_RUN_NATIVE_SIGNAL_DIVIDER_FIXTURES=1 \
  .venv/bin/python -I -m pytest -q tests/test_signal_divider_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch")'
```

## Review a project-mapped LED current window

`component.mapped_led_current_range_mismatch` evaluates only LED paths listed
in `design_lint.led_current_map`. Each entry names one exact two-pin LED, one
series resistor, the exact source, LED-side, and return pins/nets, authored
source and LED forward-voltage bounds, the resistor nominal range and maximum
tolerance, the target current window, and a basis for each requirement. A
configured map produces a source-bound mapped-check run even when the path is
within range. Without a map, the rule is `NOT_CONFIGURED`; it does not infer a
required current or supply voltage from names or observed values.

```json
{
  "design_lint": {
    "led_current_map": {
      "basis": "Synthetic reviewed indicator operating requirement",
      "leds": [
        {
          "id": "status-indicator",
          "led_reference": "D1",
          "expected_led_value": "Synthetic green LED",
          "expected_led_symbol": "Device:LED",
          "expected_led_footprint": "Synthetic:LED_0603",
          "anode_pin": "D1.1",
          "cathode_pin": "D1.2",
          "source_net": "+3V3",
          "return_net": "GND",
          "led_side_net": "LED_A",
          "resistor_leg": "anode",
          "resistor": {
            "reference": "R1",
            "expected_symbol": "Device:R",
            "expected_footprint": "Synthetic:R_0603",
            "outer_pin": "R1.1",
            "led_side_pin": "R1.2",
            "minimum_nominal_resistance_ohms": 450.0,
            "maximum_nominal_resistance_ohms": 500.0,
            "maximum_tolerance_percent": 5.0,
            "tolerance_basis": "Reviewed resistor tolerance source and scope"
          },
          "minimum_source_voltage_v": 3.2,
          "maximum_source_voltage_v": 3.4,
          "minimum_forward_voltage_v": 1.8,
          "maximum_forward_voltage_v": 2.2,
          "minimum_target_current_ma": 2.0,
          "maximum_target_current_ma": 3.5,
          "source_voltage_basis": "Reviewed source operating range",
          "forward_voltage_basis": "Reviewed LED forward-voltage bounds",
          "target_current_basis": "Board-owner selected indicator-current window"
        }
      ]
    }
  }
}
```

The evaluator checks exact component identity, fitted state, native pin
inventory and type, and every mapped net assignment. It uses resistor
tolerance corners to estimate
`max(0, (Vsource_min - Vf_max) / Rmax)` through
`max(0, (Vsource_max - Vf_min) / Rmin)`. Incomplete identity or path evidence
requests review; missing source identity blocks the configured check. A current
interval outside the authored inclusive window uses the rule's normal
`review`, `block`, `off`, and exact-fingerprint ignore policy.

This ideal DC estimate does not model nonlinear LED behavior, source impedance,
resistor power, brightness, transient behavior, active or off-board limiting,
PCB copper, or physical population. The project-authored bounds and their bases
are recorded but not independently verified; the result is not electrical
approval. The native fixtures are synthetic and run on digest-pinned KiCad
10.0.0 and 10.0.5 images. See the
[fixture record](../tests/fixtures/design_lint/led-current-range/README.md)
for source hashes and reproduction details. CLI and MCP call the same typed
service.

```sh
.venv/bin/python -I -m pytest -q tests/test_led_current_range.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.mapped_led_current_range_mismatch")'

KICAD_RUN_NATIVE_LED_CURRENT_RANGE_FIXTURES=1 \
  .venv/bin/python -I -m pytest -q tests/test_led_current_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.mapped_led_current_range_mismatch")'
```

An optional `power_limit` on an LED entry supplies `allowable_w`,
`maximum_utilization_fraction` and a reviewed `basis`. The ideal DC check
compares maximum source-minus-forward voltage squared divided by minimum
resistance against the derated allowance times utilization. The result and
basis are retained in finding evidence. This excludes pulses, temperature
rise and actual component derating verification. An independent
`led_power_limit` uses the same allowance and utilization fields for the LED
device. Its ideal DC maximum considers the forward-voltage interval, including
the interior peak at half the maximum source voltage when applicable.

## Review a mapped first-order RC filter

An optional `fault_limits` specifies input voltage bounds, output voltage
bounds and a reviewed basis for single-component DC faults. It requires
source/load terminations and resistor tolerance. The screen evaluates ideal
resistor open/short and capacitor open/short cases and retains each output
interval for replay. Capacitor behavior is DC idealized, and transient
response, leakage and fault currents require separate review.
Optional `fault_resistor_limits` checks worst-case resistor voltage and
power across those ideal faults using reviewed derated allowances. A
capacitor short can apply the source voltage across the series resistor.
The reported bounds replay from retained resistance and termination evidence.
Optional `fault_source_current_limits` bounds signed current delivered by
the source across the four single faults. It requires `fault_limits` and
uses the same reviewed source/load bounds. Current into the filter is positive.

The `filter.rc_corner_mismatch` rule runs only when the project supplies
`design_lint.rc_filter_map`. The project names each resistor and capacitor,
their symbols, footprints, pins, input, filtered, and reference nets, acceptable
nominal values, target corner range, and review basis. Without the map, the
coverage report is `NOT_REQUESTED` and the linter does not infer a filter from
component references, values, or net names.
Supported resistance values retain decimal precision for bounds and cutoff
decisions. Displayed summary values may be rounded.

```json
{
  "design_lint": {
    "rc_filter_map": {
      "filters": [
        {
          "id": "sensor-input",
          "resistor_reference": "R1",
          "expected_resistor_symbol": "Device:R",
          "expected_resistor_footprint": "Synthetic:0603",
          "resistor_first_pin": "R1.1",
          "resistor_second_pin": "R1.2",
          "capacitor_reference": "C1",
          "expected_capacitor_symbol": "Device:C",
          "expected_capacitor_footprint": "Synthetic:0603",
          "capacitor_signal_pin": "C1.1",
          "capacitor_reference_pin": "C1.2",
          "input_net": "FILTER_IN",
          "filtered_net": "FILTER_OUT",
          "reference_net": "GND",
          "minimum_nominal_resistance_ohms": 900.0,
          "maximum_nominal_resistance_ohms": 1100.0,
          "minimum_nominal_capacitance_pf": 90000.0,
          "maximum_nominal_capacitance_pf": 110000.0,
          "minimum_target_corner_hz": 1500.0,
          "maximum_target_corner_hz": 1700.0,
          "basis": "Synthetic reviewed input-filter requirement"
        }
      ]
    }
  }
}
```

The check verifies exact component identity, footprint, complete two-pin
inventory, fitted state, mapped pin/net membership, supported nominal values,
and recognized extra fitted resistors or capacitors directly across the mapped
nodes. It estimates the nominal corner with `1/(2*pi*R*C)`. The report binds
coverage to the native netlist SHA-256 and shows the observed values, pin nets,
calculated corner, target range, and authored basis. Missing or mismatched
mapping evidence is `INCOMPLETE`; an out-of-range value or corner emits a
finding that project policy can set to `block` or `off`. Exact finding ignores
are tied to the evidence fingerprint.

For a polarized capacitor, supply both `expected_capacitor_signal_function` and
`expected_capacitor_reference_function` using the exact native symbol function
names. The check compares each mapped terminal with its authored function and
requires the signal terminal on the filtered net and the reference terminal on
the reference net. Missing or changed functions and reversed assignments make
coverage incomplete. Omit both for nonpolar parts.
This checks symbol metadata and does not establish physical assembly polarity.

Optional `expected_resistor_part_id` and `expected_capacitor_part_id` bind
the mapped parts to exact native `PART_ID` fields. Missing or changed IDs
make the mapping incomplete. Omit either field when the project permits
substitution for that component.
The [native RC capacitor function fixtures][rc-capacitor-functions-fixture]
exercise these fields against pinned KiCad exports.

Optionally supply `resistor_tolerance_percent`, `capacitor_tolerance_percent`,
and `tolerance_basis` together. The check evaluates the lowest and highest
corner frequency from independent component tolerances against the target.
The project supplies the limits and their operating conditions.
For a loaded corner, supply both component tolerances and their basis with
`terminations` containing `source_minimum_ohms`,
`source_maximum_ohms`, `load_minimum_ohms`, `load_maximum_ohms`, and `basis`.
The loaded pole uses `1/(2*pi*((Rsource+R)||Rload)*C)` and includes any
authored component tolerances. The model assumes resistive terminations and
reports the pole relative to the loaded DC gain.
With terminations and component tolerances configured, optionally supply `minimum_dc_gain`,
`maximum_dc_gain`, and `dc_gain_basis` together to check the DC attenuation
`Rload/(Rsource+R+Rload)` across the same resistance bounds.
The [native RC fixture README](../tests/fixtures/design_lint/rc-filter-native/README.md)
lists the synthetic fault and control cases.

The synthetic value-mutation test changes C from `100nF` to `220nF` while all
pin-to-net assignments remain the same. Connectivity therefore remains
unchanged while this source-bound value comparison reports a nominal corner
outside the target. The comparison is separate from project-authored SPICE
decks; equivalent SPICE detection was not benchmarked. The estimate does not
model source or load impedance, multiple poles, active filters, component
tolerance, transient response, analog safety, or PCB copper. Extra-part
recognition is limited to supported two-pin passive reference patterns. These
synthetic checks use no private board fixtures.

An optional `power_limit` supplies the maximum absolute input voltage,
derated resistor watt allowance, utilization fraction and reviewed basis.
Source/load terminations and component tolerances are required. The ideal DC
screen maximizes resistor dissipation over its tolerance interval, including
an interior maximum when the series resistance matches the other resistance.

An optional `capacitor_voltage_limit` supplies `maximum_input_voltage_v`,
`allowable_v`, `maximum_utilization_fraction`, and `basis`. It requires
terminations and resistor tolerance. The check bounds absolute steady-state
capacitor voltage using the minimum series resistance and maximum load.
It excludes transients, ripple, polarity and frequency-dependent impedance.

An optional `settling_budget` supplies `required_time_constants`,
`maximum_settling_ns`, and `basis`. With terminations and both component
tolerances, it bounds the ideal first-order time to the specified number of
time constants using `((Rsource+R)||Rload)*C`. The project determines the
required time constants and applicable step conditions. Higher-order and
nonideal response are outside scope.

An optional `stopband` supplies `frequency_hz`, `maximum_gain` (absolute
voltage ratio), and `basis`. With terminations and both tolerances, the
check bounds the ideal absolute gain at that frequency. It uses minimum
series resistance and capacitance and maximum load. It does not establish
broadband anti-alias performance or account for parasitics.

An optional `passband` supplies `frequency_hz`, `minimum_gain` (absolute
voltage ratio), and `basis`. It uses maximum series resistance and capacitance
and minimum load to bound the ideal gain from below. Terminations and both
component tolerances are required.

## Review connector return-contact distribution

`connector.return_distribution` runs only for an interface that has an explicit project threshold in
`design_lint.connector_return_distribution_map`. The interface catalog may assign each pin a role:
`signal`, `return`, `supply`, `shield`, or `other`. This is an authored classification; the rule
does not infer roles from pin names, symbol functions, net names, or connector type. When a
threshold is configured, every mapped interface pin needs a role. Supply, shield, and other contacts
are reported but excluded from the ratio. An optional `minimum_connected_return_pins` also requires
that many return contacts have exactly one assigned schematic net. Intentionally open contacts do
not count. Set `allowed_return_nets` alongside a positive minimum to count only contacts on one of
the exact named nets. Set `require_common_return_net` to require the minimum on one single net. Set
`require_shared_return_net` as well to require a qualifying net common to all in-scope connector
instances of that interface. At least two complete in-scope instances are required; a single
instance leaves review incomplete. Set the same `shared_return_group` on requirements for different
interfaces to compare their qualifying return nets together. Set `expected_shared_connectors` to the
required connector references to detect missing members of the group. Set
`include_below_scope_in_shared_return` to include power-only and other below-signal-scope
connectors in the shared-return comparison. This requires `require_shared_return_net`.
Optionally set
`required_return_pin_nets` to a mapping from interface pin numbers to exact required net names. Each
named contact must have the return role and be assigned to that net. Missing or misclassified pins
leave coverage incomplete. Wrong or open assignments produce REVIEW even below the ratio scope. If
`allowed_return_nets` is configured, every required net must be in it. Use this for reviewed
pin-specific bonds, including intentionally separate return domains. `required_supply_pin_nets`
applies the same exact assignment check to supply-role contacts. Supply and return pin requirements
must be disjoint. Optionally set `minimum_connected_supply_pins` to require a count of connected
supply contacts. `allowed_supply_nets` restricts that count to exact named nets and requires a
positive minimum. Open and ambiguous assignments do not count. Supply minimum and pin-specific
checks also run below the signal-count scope. This does not
establish continuity to a board reference. Without a configured threshold, coverage is
`NOT_REQUESTED`.
Set `require_common_supply_net` to count only the largest group on one exact
net. Set `require_shared_supply_net` to compare that eligible rail across at
least two connector instances, including power-only connectors. Use
`shared_supply_group` for different interfaces and `expected_supply_connectors`
to require named members. This requires `require_common_supply_net` and a
positive connected-supply minimum. It compares schematic net names only.
Set `minimum_supply_pins_by_net` to require a positive count for each
named rail on the same interface. These minima also apply below signal scope.
Set `minimum_return_pins_by_net` for independent return-domain contact minima.
Each named return net is counted separately, including below signal scope.
Set `count_connected_returns_for_ratio` to count only contacts with one
unambiguous, non-open schematic net in the ratio denominator. The default
uses the mapped return inventory. A zero connected denominator has no defined
ratio and cannot satisfy a positive signal count. Use a net-specific minimum
when the return must reach a particular domain.
Set `minimum_connected_signal_pins` to require a number of mapped signal
contacts with one unambiguous schematic net. This minimum applies below the
signal-count scope as well. Use exact pin assignments when each specific
signal must reach a particular net.
Set `required_signal_pin_nets` to map exact interface signal pin numbers to
required native nets. Wrong or open assignments are reported even below the
ratio scope. Signal, supply and return pin requirements must be disjoint.
Set `minimum_signal_pins_by_net` to require independent connected-contact
counts on each named signal net, including below ratio scope.
Set `minimum_distinct_signal_nets` to require a minimum number of distinct
assigned signal nets. Multiple contacts on one net count once. The check
also applies below ratio scope and does not identify which nets are required.

For example, the shared interface record can classify its contacts this way:

```json
{
  "id": "service-link",
  "revision": "reviewed-rev-a",
  "pins": [
    {"number": "1", "signal": "TX", "role": "signal", "direction": "output", "voltage_domain": "logic-domain", "mating": "RX", "orientation": "straight", "mechanical_clearance": "reviewed"},
    {"number": "2", "signal": "RX", "role": "signal", "direction": "input", "voltage_domain": "logic-domain", "mating": "TX", "orientation": "straight", "mechanical_clearance": "reviewed"},
    {"number": "3", "signal": "RETURN", "role": "return", "direction": "passive", "voltage_domain": "return-domain", "mating": "RETURN", "orientation": "straight", "mechanical_clearance": "reviewed"},
    {"number": "4", "signal": "SHIELD", "role": "shield", "direction": "passive", "voltage_domain": "chassis-domain", "mating": "SHIELD", "orientation": "straight", "mechanical_clearance": "reviewed"}
  ]
}
```

The project contract supplies both threshold values and the design basis:

```json
{
  "design_lint": {
    "connector_return_distribution_map": {
      "requirements": [
        {
          "id": "service-link-return-allocation",
          "interface_id": "service-link",
          "minimum_signal_pin_count": 2,
          "maximum_signal_to_return_ratio": 2.0,
          "basis": "Reviewed synthetic interface return-contact allocation"
        }
      ]
    }
  }
}
```

The report binds counts to the native netlist and interface-catalog digests. It
lists each mapped pin by role, observed signal and return counts, required
return-contact count at the configured ratio, and exact threshold. A missing
role or incomplete connector mapping leaves coverage `INCOMPLETE` and lint at
`REVIEW`; an out-of-range ratio emits a finding that the project can set to
`block` or `off`, or ignore by exact fingerprint. The default finding mode is
`review`.

The ratio asks whether a reviewed connector allocates enough return contacts
for its signal count under the project's own threshold. It does not declare
that the contacts must be electrically common, prove return-current capacity,
PCB continuity, shield termination, chassis bonding, isolation, or off-board
wiring. Use `pin_connectivity` and `grounding` contracts to specify shared,
bonded, or isolated relationships. Existing repeated-return findings continue
to report suspicious net splits independently. Synthetic controls show that
two returns on one net and two returns on separate nets have the same ratio
result; the latter can still produce that separate repeated-return review.

## Require mapped connector contact assignments

Set `require_connected_mapped_contacts` to require one native net for each
mapped contact. A contact may remain open when its component pin number has
an explicit `unconnected_pin_reasons` entry. This checks schematic assignment
only. A connected net can still lead nowhere useful, so use peer or connectivity
requirements where the project knows the intended endpoint.

When an electrical contract is present, reviewed open contacts must also agree
with its authored pin, ground, and exact-net requirements. Enabling mapped
contact assignment likewise conflicts with an electrical rule that requires
the same contact open. These checks validate the authored requirements before
native source checks run.

## Bind connector reviews to part identity

An interface review may set `expected_symbol`, `expected_footprint`, and
`expected_part_id` to exact native identities. Each supplied field must match
before the mapping is covered or reused as source-matched evidence. Missing
component metadata leaves the requested check incomplete. Review these values
against the actual connector and its pinout before authoring the requirement.

Optional `expected_pin_functions` and `expected_pin_electrical_types` maps
bind selected mapped component pin numbers to native symbol metadata. Function
names match exactly and electrical types match case-insensitively. Missing or
changed metadata makes coverage incomplete and prevents evidence replay. These
maps validate symbol metadata against the reviewed values and do not establish
the physical connector pinout.

## Require mapped connector power contacts

Set `require_connected_power_roles` on an interface review to require exactly
one native net assignment for every mapped supply and return contact.
Unassigned or multiply assigned contacts make coverage incomplete. Separate
nets remain valid until a reviewed comparison group or grounding contract
establishes the intended relationship.

Set `require_external_power_peer` to require a fitted component outside recognized
connectors on each mapped supply or return net. A singleton net, another pin
on the same connector, or a DNP peer cannot satisfy this option. It remains
off by default and does not establish the peer's electrical function or a
common ground requirement.

With that option enabled, `required_power_peer_components` can map a mapped
component pin number to a nonempty list of acceptable board-side references,
for example `{"3": ["U1", "U2"]}`. At least one listed fitted component
must have a native pin on the same net. Recognized connectors, including
project-reviewed custom connectors, cannot
satisfy
the requirement. This checks component membership and connectivity, and the
project must review the component function and actual pin suitability.

Use `required_power_peer_pins` for exact board-side contacts, such as
`{"3": ["U1.8", "U2.4"]}`. One fitted, unambiguous listed pin must share the
native net. Native no-connect pins cannot satisfy a power peer requirement.
Choose component or pin alternatives for each contact.
Set `require_named_power_peer_roles` to require a named component or exact-pin
peer for every mapped supply and return contact. This requires external peer
checking and at least one named requirement. Without it, unnamed contacts
retain the generic fitted-peer check.

Set `require_all_power_peer_pins` to require every listed exact pin instead
of any one alternative. This applies to all exact-pin lists in that review.

Set `require_separate_power_roles` to require mapped supply and return
contacts to have distinct native schematic nets. Both roles must be present
and assigned. This checks schematic net separation within the connector,
without establishing physical isolation or behavior through components.

Set `require_common_supply` or `require_common_return` to require all
mapped contacts of that role on one native net within the connector. Each
requested role must exist and every contact must be assigned.

For multi-rail connectors, `require_common_power_domains` groups mapped
contacts by role and the catalog's exact voltage-domain identifier. Each group
must use one native net. Distinct domains may remain separate. Use explicit
connectivity contracts for reviewed bonds and cross-connector requirements.

Set `require_separate_power_domains` to reject a native net shared by distinct
reviewed domain identifiers within one connector. Contacts need assigned
domains and native nets. This checks schematic membership only. Use
`require_separate_power_roles` separately when supply and return must differ
even if their domain identifiers are the same.

To compare across connectors, set the same `power_domain_comparison_group`
and provide a `power_domain_comparison_basis` on each participating review.
Enable `require_separate_power_domains` to reject shared native nets across
distinct domain identifiers. Enable `require_group_common_power_domains` to
require contacts with the same role and domain to share a native net across
the group. Each participating connector must share at least one role/domain
pair with another connector. Enable `require_group_separate_power_roles` to reject any
native net shared by mapped supply and return contacts across the group,
including contacts with the same domain identifier. Policies may be combined.
All group members must
use the same policies and have mapped power roles. A group needs at least two
distinct connectors. Optionally declare the same
`power_domain_group_members` list on every member to detect removed or
reassigned participants. Each list must include its own reference and at least
two distinct references.
Use separate groups for unrelated interfaces or intentional isolation. These checks
establish schematic net membership only.

## Review an unassigned mapped shield contact

Set `require_mapped_roles` on a connector interface review to require an
explicit role for every mapped catalog pin. Missing roles make coverage
incomplete. Use `other` for reviewed contacts outside the signal, supply,
return and shield categories. The default is false for existing projects.

`connector.mapped_interface_shield_unassigned` uses the `shield` role from a
complete, source-matched connector interface map. If that fitted pin has no
schematic net and no `unconnected_pin_reasons` entry, the default result is a
`REVIEW` finding. It prompts the project reviewer to decide whether to add a
board bond or document that the shield is intentionally isolated.

Record an intentional open on the project-owned connector review:

```json
{
  "reference": "J1",
  "disposition": "interface",
  "basis": "Reviewed connector pinout and chassis strategy",
  "interface_id": "service-link",
  "pin_map": {"4": "4"},
  "unconnected_pin_reasons": {
    "4": "Shield intentionally isolated for this interface revision"
  }
}
```

The shield classification does not determine a bond point, require a common
signal return, prove PCB copper continuity, or establish external or chassis
grounding. Incomplete or stale maps and DNP connectors are excluded. Project
policy can set the rule to `block` or `off`, or ignore a finding by its exact
fingerprint. Synthetic fault/control tests and exact KiCad 10.0.0/10.0.5 native
fixtures verify that an unassigned mapped shield prompts and a connected or
reasoned-open shield stays quiet.

## Review an unassigned mapped supply or return contact

`connector.mapped_interface_power_contact_unassigned` fills the single-
connector gap for generic or unnamed native pins. When a complete, current
connector interface map assigns a fitted contact the role `supply` or `return`
and the native netlist leaves it open without a reasoned disposition, the
default result is a `REVIEW` finding. Named native functions stay with their
specific open-pin checks.

Record an intentional open on the project-owned connector review:

```json
{
  "reference": "J1",
  "disposition": "interface",
  "basis": "Reviewed connector pinout and interface operating modes",
  "interface_id": "serial-port",
  "pin_map": {"7": "7"},
  "unconnected_pin_reasons": {
    "7": "Return contact is intentionally unused in this isolated mode"
  }
}
```

The map tells the lint which contact role to review; it does not require that
the contact be connected, choose a target net, or require returns on similar
connectors to be common. The lint cannot establish PCB copper or off-board
continuity. Incomplete or stale maps and DNP connectors are excluded. Project
policy can set the rule to `block` or `off`, or ignore a finding by its exact
fingerprint. Synthetic supply/return faults and assigned/reasoned-open controls
are paired with exact KiCad 10.0.0/10.0.5 native exports of tooling-owned
connector schematics.

Run its focused slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_power_contact_unassigned.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_power_contact_unassigned")'
```

## Review an open mapped connector contact with role `other`

`connector.mapped_interface_other_unassigned` prompts when a complete,
source-matched interface map classifies a fitted generic or unnamed connector
contact as `other`, but the native netlist leaves it open without an
`unconnected_pin_reasons` entry. This asks the reviewer to confirm the
classification or document an intentional open; `other` does not prove that
the contact is electrical or that it needs a connection. Connected contacts,
DNP connectors, named native functions, stale or incomplete maps, and contacts
with a reasoned-open disposition are controls.

Record an intentional open in the project-owned connector review:

```json
{
  "reference": "J1",
  "disposition": "interface",
  "basis": "Reviewed connector pinout and interface operating modes",
  "interface_id": "service-link",
  "pin_map": {"8": "8"},
  "unconnected_pin_reasons": {
    "8": "Reviewed as intentionally unused in this interface revision"
  }
}
```

The lint does not infer the contact's electrical function, choose a target
net, or establish PCB copper continuity or off-board wiring. Project policy
can set the rule to `block` or `off`, or ignore a finding by its exact
fingerprint. Synthetic fault/control tests are paired with exact KiCad
10.0.0/10.0.5 native exports of tooling-owned connector schematics.

Run its focused slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_other_unassigned.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_other_unassigned")'
```

## Review a mapped `other` contact on a named supply or return net

`connector.mapped_interface_other_named_rail` prompts when a complete,
source-matched interface map assigns a fitted, generic-function contact the
role `other`, while its only native schematic net has a recognized supply or
return-like label such as `+5V`, `VBUS`, `GND`, `0V`, or `RET`. The finding
localizes a map/assignment combination for review; it does not decide that the
contact must be supply or return.

This is a naming heuristic. Net labels do not establish voltage, electrical
function, required connectivity, or whether separate return domains should be
common. Named native functions, multiply assigned pins, DNP connectors, stale
or incomplete maps, and unrelated net names are excluded. The rule does not
prove PCB copper continuity or external wiring. Project policy can leave the
finding at `review`, set it to `block` or `off`, or ignore it by exact
fingerprint.

Synthetic fault/control cases cover supply and return labels, ordinary nets,
explicitly mapped roles, named pin functions, DNP references, stale and
incomplete evidence, policy, exact ignores, and input-order stability. The
native fault/control reuses the source-hashed tooling-owned `ret-control`
schematic: one generic pin is mapped as `other` for the fault and as `return`
for the control. The schematic export is identical in both cases and is
checked with exact KiCad 10.0.0 and 10.0.5 images.

Run its focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_other_named_rail.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_other_named_rail")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_other_named_rail_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_interface_other_named_rail")'
```

## Review a mapped supply contact on a return-labeled net

`connector.mapped_interface_supply_on_return_net` prompts when a complete,
source-matched interface map marks a fitted generic-function contact as
`supply`, while the contact has one native schematic assignment to a
return-labeled net such as `GND`, `0V`, or `RET`. It asks the reviewer to check
the pin map, voltage domain, and assignment. A named return label is evidence
for review; it does not prove that the electrical potential or interface map is
wrong.

The check excludes named native power functions, DNP connectors, multiply
assigned pins, stale or incomplete maps, missing catalog digests, and labels
without a bounded return token. It does not choose a replacement net, set a
voltage requirement, require other contacts to share that net, or prove PCB
copper continuity or external bonding. Project policy can leave the rule at
`review`, set it to `block` or `off`, or ignore a finding by exact fingerprint.

Synthetic fault/control tests cover recognized and unrelated labels, mapped
roles, named native functions, evidence invalidation, DNP, policy, exact
ignores, stable ordering, and a one-pin mutation across four connectors. The
exact-native fault/control reuses the source-hashed tooling-owned `ret-control`
schematic: the same generic J1.7 pin is mapped as `supply` for the fault and
`return` for the control, with exports checked against KiCad 10.0.0 and 10.0.5.

Run the focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_supply_on_return_net.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_supply_on_return_net")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_supply_on_return_net_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_interface_supply_on_return_net")'
```

## Review a mapped signal contact on a named supply or return net

`connector.mapped_interface_signal_on_named_rail` prompts when a complete,
source-matched interface map marks a fitted generic-function contact as
`signal`, while its only native schematic assignment has a recognized
supply-like or return-like label such as `+5V`, `VBUS`, `GND`, `0V`, or `RET`.
It localizes a map/assignment combination for review; it does not decide that
the pin is misclassified. Intentional signal straps can be valid.

The check excludes named native pin functions, DNP connectors, multiply
assigned contacts, stale or incomplete maps, missing catalog digests, and
unrecognized labels. A net label is a review clue and does not prove voltage,
electrical function, or required connectivity. The rule does not prove PCB
copper continuity or external wiring. Project policy can keep it at `review`,
set it to `block` or `off`, or ignore a finding by exact fingerprint.

Synthetic fault/control cases cover both supply and return labels, ordinary
nets, other mapped roles, named native functions, DNP, stale and incomplete
evidence, policy, exact ignores, and input-order stability. The native
fault/control reuses the source-hashed tooling-owned `ret-control` schematic:
the same generic J1.7 pin is mapped as `signal` for the fault and `return` for
the control, with exports checked against KiCad 10.0.0 and 10.0.5.

Run the focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_signal_on_named_rail.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_signal_on_named_rail")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_signal_on_named_rail_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_interface_signal_on_named_rail")'
```

## Review distinct mapped signals sharing one connector net

`connector.mapped_signals_share_net` prompts when a complete, source-matched
connector map names two generic signal contacts differently, but the native
schematic netlist assigns both contacts to the same net. It is a general
connector-level review clue for mapped interfaces beyond the specific bus
topologies covered by protocol rules.

Different map names do not establish that the contacts must stay separate;
intentional aliases and shared signals can be valid. The check excludes named
native pin functions, DNP connectors, reasoned opens, stale or incomplete
maps, digestless coverage, and pins with ambiguous multiple-net assignments.
It does not infer signal direction or voltage and does not prove PCB copper
continuity. Project policy can keep it at `review`, set it to `block` or `off`,
or ignore a finding by exact fingerprint.

The synthetic cases cover distinct names on one net, a same-name alias,
separate nets, non-signal roles, named native functions, DNP, stale,
incomplete, digestless, multiple-net evidence, policy, exact ignores, and input
ordering. The exact KiCad 10.0.0 and 10.0.5 lane exports one tooling-owned
generic two-pin connector whose pins share a net; only the authored map names
change between the review fault and same-signal control.

Run the focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_signals_share_net.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_signals_share_net")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_signals_share_net_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_signals_share_net")'
```

## Review a mapped connector signal sharing a return net

`connector.mapped_signal_return_share_net` prompts when complete, current,
source-matched connector interface maps identify at least one fitted signal
contact and one fitted return contact assigned to the same native net. It uses
contact roles rather than net-name patterns, so neutral net labels still
receive review when the independently authored interface map provides those
roles.

The finding is a configurable review cue; a signal and return may intentionally
share a reference. DNP contacts, reasoned opens, ambiguous assignments, stale
or incomplete maps, and digestless coverage are excluded. This does not decide
the required signal reference or prove an electrical or copper defect.

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_signal_return_sharing.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_signal_return_share_net")'
```

The exact-version native fault/control reuses the tooling-owned two-contact
connector fixture. The same exported net is mapped as return/signal for the
fault and shield/signal for the control in the KiCad 10.0.0 and 10.0.5 lane.

## Review an unmapped connector return sharing a protocol-signal net

`connector.return_pin_shares_protocol_signal_net` prompts when a fitted
connector's native GND/return contact shares one uniquely assigned schematic
net with a contact whose native pin function matches a supported I2C, I3C,
UART/USART, SPI, CAN/FDCAN, USB, Ethernet, or identified RS-485 role. It uses
the existing exact pin-function recognizers and does not guess a signal role
from the net name. A complete, current, source-matched interface map leaves
shared return/signal contacts to `connector.mapped_signal_return_share_net`.

The default is `review`. A shared schematic net may be intentional; compare
the finding with the approved connector pinout and project grounding
requirements. The heuristic does not establish the intended return, external
circuitry, PCB copper continuity, or off-board behavior. Generic/custom signal
functions, DNP connectors, and open or ambiguous net assignments are outside
its scope. Use a project-authored mapped connector or grounding contract when
the pinout requires specific signal, return, bond, or isolation behavior.

Synthetic role-family, valid-control, policy, ordering, and CLI/MCP parity
cases are in the focused suite:

```sh
.venv/bin/python -I -m pytest tests/test_connector_return_signal_net.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.return_pin_shares_protocol_signal_net")'
```

The source-hashed fault/control schematics and exact KiCad 10.0.0/10.0.5
native fixture lane are documented in the
[fixture notes](../tests/fixtures/design_lint/connector-return-signal-net/README.md):

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_return_signal_net_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.return_pin_shares_protocol_signal_net")'
```

## Review a mapped shield contact on a return-labeled net

`connector.mapped_interface_shield_on_return_net` prompts when a complete,
source-matched interface map identifies a fitted contact as `shield`, while
its only native schematic assignment has a bounded return-like label such as
`GND`, `0V`, `DGND`, `SIGNAL_RETURN`, or `RET`. This asks the reviewer whether
connecting the shield to a net with that return-like label is intentional. A
shield connection can be valid, and the map and label do not establish an
electrical fault. The source-matched shield role drives the review; native
pin-function text is recorded as evidence but does not suppress the candidate.

The check excludes DNP connectors, reasoned open contacts, stale or incomplete
maps, missing catalog digests, multiply assigned contacts, and ordinary or
positive-rail labels. It does not infer a required shield bond, common-ground
relationship, PCB copper continuity, external wiring, or chassis bond. Project
policy can keep it at `review`, set it to `block` or `off`, or ignore a finding
by exact fingerprint.

Synthetic fault/control cases cover bounded return labels, ordinary and
positive labels, other mapped roles, DNP, stale and incomplete evidence,
policy, exact ignores, a one-pin mutation across four connectors, and stable
ordering. The exact-native fault/control reuses the source-hashed tooling-owned
`ret-control` schematic: J1.7 is mapped as `shield` for the fault and `return`
for the control, with exports checked against KiCad 10.0.0 and 10.0.5.

Run the focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_shield_on_return_net.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_shield_on_return_net")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_shield_on_return_net_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_interface_shield_on_return_net")'
```

## Review mapped PCB track widths

Add a project-authored minimum for each exact net that needs a width screen, or
use `"*"` for one board-wide minimum applied to every native track item,
including items without an assigned net. The board-wide scope cannot be mixed
with exact-net requirements in one map. The example is synthetic; choose
thresholds from the project's reviewed fabrication and electrical requirements.

```json
{
  "design_lint": {
    "pcb_track_width_map": {
      "schema_version": "1",
      "basis": "Synthetic reviewed copper-width screen",
      "requirements": [
        {
          "id": "synthetic-core-rail",
          "basis": "Synthetic project minimum for this routed net",
          "net": "*",
          "minimum_width_um": 250
        }
      ]
    }
  }
}
```

The check compares native integer-nanometer track widths against the authored
micrometer minimum, including the exact boundary. A finding records each
below-minimum track's native UUID, copper layer, width, and endpoints. Exact-net
requirements include only assigned tracks on that net; a `"*"` requirement
includes assigned and unassigned track items across the board. An exact net
with no track items produces incomplete coverage, since its copper may be
zone-only or unrouted. By default a single minimum applies across all copper
layers for a scope. This screen does not inspect zones or vias, establish track
connectivity, or calculate ampacity, temperature rise, pulse-current limits,
or electrical performance. It is not a replacement for native DRC or a
project-specific copper calculation.

An optional `maximum_width_loss_nm` and `width_loss_basis` pair subtracts
the reviewed total fabrication width loss from each saved track width before
comparison. Supply the total width loss across both edges. The resulting
screen uses the project's bound and does not establish fabrication capability.

For an exact net, an optional `current_screen` selects a width from a
project-reviewed table. For example, the following synthetic screen selects
500 µm for 1.5 A. The effective minimum is the larger of the selected width
and `minimum_width_um`. Each band includes its upper current boundary.

```json
{
  "basis": "Synthetic reviewed current-width table",
  "conditions": "Synthetic external copper, steady state",
  "maximum_expected_current_a": 1.5,
  "bands": [
    {"maximum_current_a": 1.0, "minimum_width_um": 300},
    {"maximum_current_a": 2.0, "minimum_width_um": 500}
  ]
}
```

Place this object under `current_screen` in the net requirement. Current
bounds must increase strictly, widths must not decrease, and the table must
cover the stated maximum. Record the actual stack, copper thickness, thermal
conditions and operating assumptions in the reviewed basis and conditions.
The tool does not derive ampacity or validate the table. It does not account
for parallel paths, vias or planes. Findings retain the table and selected
floor as source evidence.

Alternatively, an exact-net requirement can specify a `cross_section_screen`
instead of `current_screen`. This synthetic example uses a reviewed uniform
DC current-density limit and minimum finished copper thickness.

```json
{
  "basis": "Synthetic reviewed current-density limit",
  "conditions": "Synthetic steady-state outer copper",
  "maximum_expected_current_a": 1.0,
  "minimum_finished_copper_thickness_um": 35,
  "maximum_current_density_a_per_mm2": 100.0
}
```

The required finished width is current divided by density and thickness,
rounded upward to whole micrometers. The fabrication width floor and optional
width loss still apply. This calculation does not predict temperature rise,
current crowding, transient behavior, or via and plane capacity. The project
must establish the density limit and thickness for the stated conditions.
For a loss-only screen, omit `maximum_current_density_a_per_mm2` and supply
`dc_loss`. At least one density or DC loss limit is required.

An optional `copper_layers` list limits the screen to canonical layer names
such as `F.Cu` and `In1.Cu`. Each requested layer must contain a matching
track for coverage to be complete. A missing layer may be intentional or use
zones, so the report retains the coverage gap for review.

An optional `maximum_width_um` adds an inclusive upper bound. Supply
`maximum_width_gain_nm` and `width_gain_basis` together to account for
reviewed fabrication width growth. The upper and lower bounds are evaluated
independently against the finished-width interval.

The optional `geometry_kind` selects `segment` or `arc` tracks. Unknown
native geometry within the selected net and layers leaves coverage incomplete.

The measurement is taken from a native KiCad PCB geometry snapshot bound to
the board hash, project netlist hash, exact KiCad version/image, and probe
digest. Synthetic native fault/boundary controls are exercised on pinned KiCad
10.0.0 and 10.0.5 images. The rule defaults to `review`; project policy can set
`block` or `off`, or retain a reasoned exact fingerprint ignore.

Snapshot schema 8 records whether each observed track is a straight segment
or arc and which native pad/via copper shapes each endpoint touches. Snapshot
schema 9 adds canonical integer-nanometer filled-zone island outlines and hole
rings, bound to the same board, exact KiCad image, and probe digest.
Snapshot schema 10 adds target aperture shape and diameter to native access
probe observations. Schema 11 adds rule-area evidence; schema 12 adds source-
bound footprint identity, fitted state, board origin, canonical orientation,
and board side; schema 13 adds native footprint value fields. Schema 14 adds
exact touch-pad-to-filled-copper clearance observations and the digest of the
explicit requests supplied to the native probe. Schema 15 adds native arc
midpoints and centerline lengths. Schema 16 adds native Fab and courtyard
bounding hulls for referenced footprints. Current source-bound KiCad 10
geometry captures use schema 17. Schema 17 also adds rectangular target
aperture observations, using the smaller mask-layer axis as a conservative
inscribed-circle fit. These additions retain the earlier aperture and
zone-contour evidence.
The probe copies each native filled-zone polygon set and calls KiCad's
`SHAPE_POLY_SET.Unfracture()` before recording its outlines and holes. This
preserves clearances that KiCad's filled result represents as fractured outline
paths, without changing the board or its in-memory zone fill. It uses KiCad's
effective pad/via copper shapes for contact evidence and records other native
tracks connected at each endpoint. This
supports exact endpoint-adjacency evidence on the pinned KiCad versions. It
can resolve an explicitly mapped trace edge to one unique native track chain,
and reports its ordered integer-nanometer centerline and length. Schema 15
also records native arc midpoint and length evidence, so measured arc chains
can be resolved; arcs in older snapshots remain incomplete. Missing, branched,
or ambiguous chains remain incomplete. Candidate
tracks come from KiCad's
[`CONNECTIVITY_DATA.GetConnectedTracks`](https://docs.kicad.org/doxygen-python-10.0/classpcbnew_1_1CONNECTIVITY__DATA.html)
API, then native effective track shapes are checked at the exact endpoint.

## Review mapped capacitive touch-pad clearance

Use `design_lint.pcb_touch_pad_clearance_map` only when an independent
controller or layout requirement identifies the exact touch pad, its expected
schematic net, a reference copper net, the copper layer, and a positive
minimum clearance. The following example is synthetic and its distance is not
a recommended design value:

```json
{
  "design_lint": {
    "pcb_touch_pad_clearance_map": {
      "schema_version": "1",
      "basis": "Synthetic controller layout requirement, revision 1",
      "requirements": [
        {
          "id": "synthetic-touch-pad-gap",
          "pad": "J1.1",
          "expected_pad_net": "TOUCH_A",
          "reference_net": "GND",
          "layer": "F.Cu",
          "minimum_clearance_nm": 1500000
        }
      ]
    }
  }
}
```

The check verifies the schematic and native PCB pad assignments against the
authored net, then measures the exact effective pad shape to matching filled
zones on the authored net and layer. It uses the nearest such zone. A complete
measurement below the authored minimum, or any missing or inconsistent
evidence, produces a review candidate. The default is `review`; project
policy can select `block` or `off`, and exact fingerprint ignores remain
available.

The native measurement is carried by source-bound PCB snapshot schema 14 or
later.
The snapshot records the exact pad, requested nets and layer, matching-zone
count, closest zone UUID, measured integer-nanometer distance, and a digest of
the canonical probe request set. The request set is generated from the
project map, so editing its requirement invalidates prior evidence.

The synthetic round- and oval-pad regression is documented in its
[fixture README](../tests/fixtures/design_lint/pcb-touch-pad-clearance/README.md).

This check does not infer touch-pad identity from reference/value text, decide
that connector grounds or other nets should be joined, or establish a required
ground bond. It checks only the mapped geometric relationship. It does not
validate controller sensitivity, sensing performance, native DRC settings,
fabricated copper, or physical assembly; use the independently reviewed
requirement and native design review for those decisions.

## Review vias that overlap package body outlines

The `pcb.via_under_body` heuristic adapts a cohort's documented review idea
for vias under package bodies. This implementation uses source-bound native
`F.Fab`/`B.Fab` bounding hulls recorded in PCB snapshot schema 17. A project
can opt selected footprint identifiers or references into screening:

```json
{
  "design_lint": {
    "pcb_via_under_body": {
      "schema_version": "1",
      "footprint_patterns": ["*QFN*", "*DFN*", "*SON*", "*LGA*"],
      "include_references": ["U3"],
      "exclude_references": ["U7"],
      "fallback_to_courtyard": true
    },
    "rules": [
      {
        "rule_id": "pcb.via_under_body",
        "mode": "review",
        "reason": "Review vias under the selected package bodies"
      }
    ]
  }
}
```

The rule defaults to `off` because KiCad's native `GetBoundingHull` is a
convex outer hull. It can include concave cutouts and intentional thermal vias,
so projects must choose `review` or `block` after reviewing scope. A project
can narrow patterns or exclude references. An explicit reference is included
even when its footprint identifier does not match a pattern. The optional
courtyard fallback can find vias outside a body outline but inside the
courtyard. When a selected footprint has no usable Fab or enabled courtyard
hull, the rule reports incomplete coverage while enabled.

Each finding retains board, snapshot, native probe, KiCad image, scope
configuration, and outline digests, plus the footprint and via identities,
net, position, diameter, and selected outline source. The result asks for
review of assembly, inspection, and rework implications. It does not prove the
footprint drawing matches the physical package, decide that a via is
electrically wrong, or replace native DRC or a project-authored layout
requirement. The concept is documented in the cohort's
[DRC and validation guide](https://github.com/rjwalters/kicad-tools/blob/main/docs/guides/drc-and-validation.md);
this repository independently implements its predicate and synthetic
fault/control fixtures.

```sh
python -I -m pytest tests/test_pcb_via_under_body.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.via_under_body")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 python -I -m pytest \
  tests/test_pcb_via_under_body_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.via_under_body")'
```

## Review adjacent reference-plane coverage

Use `design_lint.pcb_reference_plane_map` to screen exact signal nets and route
layers against a project-selected reference net. The example thresholds are
synthetic; set them only from a reviewed interface or layout requirement.

```json
{
  "design_lint": {
    "pcb_reference_plane_map": {
      "schema_version": "1",
      "basis": "Synthetic reviewed signal-return layout screen",
      "requirements": [
        {
          "id": "synthetic-data-reference",
          "basis": "Synthetic route layer and reference selection",
          "signal_net": "DATA",
          "signal_layers": ["F.Cu"],
          "reference_net": "GND",
          "minimum_track_length_um": 1000,
          "minimum_referenced_fraction": 0.9,
          "review_excluded_short_tracks": true
        }
      ]
    }
  }
}
```

For each mapped straight track at least the authored minimum length, the check
measures the exact rational share of its centerline inside filled zones on each
immediately adjacent copper layer. Same-net zones on one layer are combined;
each neighboring layer is measured independently. A track only emits a
below-threshold finding when every immediately adjacent layer misses the
authored fraction. Short segments are excluded and always listed with their IDs
in the human-readable and machine-readable reports. By default they are outside
the configured measurement scope; set `review_excluded_short_tracks` to `true`
to mark coverage incomplete and raise a review when any are excluded. Unsupported
arcs, absent mapped layers, missing tracks, or tracks without an adjacent copper
layer also leave coverage incomplete. Copper clearances around pads and vias
count as uncovered centerline length.

This is a review screen for likely reference-plane gaps. It does not infer
design intent or ground domains, measure trace-width overlap or return-current
fields, prove that a zone island connects to endpoint pads, or establish return
path continuity, emissions, or electrical performance. The report identifies
mapped endpoint vias whose centers fall inside a reference-zone hole. That is
clearance context only: the intervals still count as uncovered, and the hole
may include other clearance geometry. A signal via's expected antipad can
therefore prompt review, especially on short segments; inspect the mapped route
and keep this rule in `review` mode. Project policy can set `block` or `off`, or
retain a reasoned exact fingerprint ignore. The report binds the map, board,
KiCad version and image, native snapshot, netlist, and probe digest. Synthetic
geometry and CLI/MCP parity controls are available; the native fixture lane
validates source-bound filled-contour extraction, including a through-via
antipad and its native track-endpoint contact, on pinned KiCad versions. A
second native fault/control pair places a 0.2 mm void between the 2 mm-spaced
samples used by a cohort analyzer; the first-party exact centerline geometry
must review the fault while keeping the intact control quiet. This fixture
tests geometric coverage only and does not imply a universal threshold.

### Review a mapped route with more than one adjacent reference net

Set `transition_minimum_aggregate_coverage_um` on a requirement to enable the
separate `pcb.reference_plane_net_transition` REVIEW prompt. The checker groups
mapped native tracks using KiCad's endpoint-contact evidence and sums each
adjacent zone net's exact centerline coverage over a connected track component.
Endpoint contacts form an undirected relation; a reported peer without mapped
coverage evidence leaves the route incomplete instead of silently disconnecting
the component.
It prompts when the expected reference net and another net each reach the
project-selected aggregate length. This also sees transitions across a route
split into multiple native track items. A branched component can combine
coverage from separate branches, so review the route and planes before deciding
whether the finding matters. It does not require the nets to be joined and does
not establish that their separation is harmful. Unsupported arcs or missing
route evidence produce an incomplete coverage prompt. The separate rule
supports `review`, `block`, `off`, and exact-fingerprint ignores.
The added transition fields advance the enclosing design-lint report to schema
11; schema versions 1 through 10 remain readable, with absent transition fields
defaulting to no opt-in transition review.

```json
{
  "transition_minimum_aggregate_coverage_um": 2500
}
```

The value above is only an example. Choose it from the project's reviewed
interface or layout criteria; it is not a KiCad or industry-wide limit. Select
the regression slice with:

```sh
python -I -m pytest tests/test_pcb_reference_plane_transition_lint.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.reference_plane_net_transition")'
```

## Review switching-current loop geometry

Use `design_lint.pcb_switching_loop_map` only when the project has an
independently reviewed switching topology and exact PCB pad mapping. The
`loop_pads` list is ordered around the intended current path. The analyzer
checks each pad's exact footprint, net, fitted state, and native center, then
calculates the shoelace area through those centers. A project may set an
`maximum_area_um2` review threshold; without one, the measured proxy remains a
review finding.

```json
{
  "design_lint": {
    "pcb_switching_loop_map": {
      "schema_version": "1",
      "basis": "Synthetic reviewed switching topology and stack-up",
      "requirements": [
        {
          "id": "synthetic-buck-input-loop",
          "basis": "Synthetic input capacitor and switching path mapping",
          "loop_pads": [
            {"pad": "Q1.1", "footprint": "Synthetic:QFN", "net": "VIN"},
            {"pad": "C1.1", "footprint": "Synthetic:Cap_0603", "net": "VIN"},
            {"pad": "C1.2", "footprint": "Synthetic:Cap_0603", "net": "GND"},
            {"pad": "Q1.2", "footprint": "Synthetic:QFN", "net": "GND"}
          ],
          "return_net": "GND",
          "return_plane_layer": "In1.Cu",
          "return_plane_pads": [
            {"pad": "C1.2", "footprint": "Synthetic:Cap_0603", "net": "GND"},
            {"pad": "Q1.2", "footprint": "Synthetic:QFN", "net": "GND"}
          ],
          "maximum_area_um2": 5000,
          "route_edges": [
            {"from_pad": "Q1.1", "to_pad": "C1.1", "kind": "trace", "net": "VIN", "layers": ["F.Cu"]},
            {"from_pad": "C1.1", "to_pad": "C1.2", "kind": "component", "component_reference": "C1"},
            {"from_pad": "C1.2", "to_pad": "Q1.2", "kind": "plane", "net": "GND", "plane_layer": "In1.Cu"},
            {"from_pad": "Q1.2", "to_pad": "Q1.1", "kind": "component", "component_reference": "Q1"}
          ]
        }
      ]
    }
  }
}
```

The KiCad 10 native PCB snapshot records the enabled copper stack and each
mapped pad's filled-zone identities and island indexes. Schema 9 also retains
each filled island's exact canonical contour vertices and holes. The native
probe reads each filled outline and hole ring from KiCad's
[`SHAPE_POLY_SET.COutline` and `CHole`](https://docs.kicad.org/doxygen-python-10.0/classpcbnew_1_1SHAPE__POLY__SET.html)
and canonicalizes its integer vertices. The return-plane check
requires all mapped return pads to touch the same filled island of a zone on
the declared layer and net. A split plane, absent layer, missing center, DNP
pad, or unsupported mapping remains visible as incomplete coverage.

The area is a polygon through pad centers, not the routed loop contour. The
check does not follow traces or zone outlines, estimate parasitics or emissions,
or establish switching performance. A shared filled plane island does not
prove that its geometry is adequate. Keep the electrical `pcb_return_paths`
contract for required end-to-end copper connectivity, and record separate
hardware or simulation validation for electrical behavior. The rule defaults
to `review`; project policy may set `block` or `off`, or store an exact
reasoned ignore.

`route_edges` is optional and follows the ordered loop-pad cycle exactly. A
trace edge names its expected net and allowed copper layers; a component edge
names the shared footprint reference; a plane edge names its net and layer.
When a switching-loop map has no `route_edges`,
`pcb.switching_loop_route_map_missing` emits a separate coverage review even
if the pad-center area and return-plane checks pass. It asks whether routed
topology review is in scope; it does not infer converter topology or invent
edge roles. Set this rule to `off`, or use an exact reasoned ignore, when the
reviewed project intentionally accepts the pad-center proxy alone. It can also
be set to `block` in a release profile that requires edge-role coverage.
The analyzer resolves and reports each unique trace chain. Plane edges identify
the unique common native zone island and report its integer-nanometer contour
area from the retained outline and hole rings. The finding reports twice the
shoelace area in integer nm² so the value stays exact. This is only an explicit
filled-copper geometry measurement; it does not estimate current distribution,
loop area, or electrical adequacy. Multiple shared zone identities are marked
ambiguous and do not produce a selected plane. Component internals remain declared with an
explicit evidence limitation, and the route map reports incomplete geometric
coverage. The pad-center polygon remains the only full-loop area metric; the
tool does not calculate a full routed-loop area. Branches, alternate paths,
missing endpoint contacts, out-of-scope vias, and arcs remain incomplete rather
than selecting a convenient route. Trace lengths are geometric evidence, not
a claim about complete current-path adequacy. Synthetic tests verify hole-area
subtraction. The pinned native fixture lane now places an isolated VDD
through-hole pad inside its GND plane and requires a non-empty exported hole
ring with exact bounds around that pad. All four lane cases passed twice on
both digest-pinned KiCad 10.0.0 and 10.0.5 images: the F.Cu trace resolves to
15 mm, an arc remains `UNSUPPORTED_ARC`, the inner plane retains the exact
6 mm square and VDD-pad clearance ring, and the split plane remains
`INCOMPLETE`. The clearance ring bounds are 12.3995–13.6005 mm on both axes
around the synthetic pad at (13, 13) mm. This native evidence tests polygon
capture and route interpretation; it does not establish electrical adequacy.

## Review differential-pair DRC rule coverage

Use this opt-in map when a reviewed interface requirement already defines the
pair identity and its geometric limits. Put it in `design_lint` in the
project's `tests/contract.json`. The example values are synthetic and are not
recommended USB limits.

```json
{
  "design_lint": {
    "pcb_differential_pair_rule_map": {
      "schema_version": "1",
      "basis": "Reviewed interface and stack-up requirement",
      "requirements": [
        {
          "id": "synthetic-usb-data",
          "basis": "Synthetic interface constraint",
          "positive_net": "USB_D_P",
          "negative_net": "USB_D_N",
          "pair_selector": "USB_D_",
          "track_width": {"min_nm": 250000},
          "diff_pair_gap": {"min_nm": 150000, "max_nm": 500000},
          "skew": {"max_nm": 100000},
          "uncoupled_length": {"max_nm": 200000},
          "edge_clearance": {"min_nm": 1000000}
        }
      ]
    },
    "rules": [
      {
        "rule_id": "pcb.differential_pair_rule_coverage",
        "mode": "review",
        "reason": "Review native pair-rule coverage against the approved interface limits"
      }
    ]
  }
}
```

The auditor compares each declared constraint with exactly one rule in the
project's `.kicad_dru` file using the exact
`A.inDiffPair('<pair_selector>')` condition and exact min/max values. It reads
ignored severities from the native DRC report, so a rule configured to Ignore
does not count as active. It also reads each matching rule's optional
`(severity ...)` clause: an explicit `(severity ignore)` does not count as
coverage, while an unrecognized or repeated severity clause remains
unsupported. Supported lengths are `mm` and `mil`; supported net suffixes are
`_P`/`_N` and `+`/`-`. Missing rules, changed limits, duplicate matches,
ignored checks, unsupported syntax or units, and unrecognized pair names
remain incomplete review findings. A missing `.kicad_dru` file is reported as
missing coverage.

Both the differential-pair and signal-path maps support an optional
`require_explicit_error: true` setting. With this enabled, a matching rule must
declare `(severity error)` to count as covered. Warning, exclusion and implicit
severities remain incomplete. The default is false. This setting audits rule
configuration and does not establish that native DRC found no violations.

These maps do not declare a layer scope. A matching native rule with a layer
clause, or an invalid or repeated layer clause, therefore remains unsupported
rather than counting as complete coverage. A later rule with the same
constraint also leaves coverage incomplete when overlap cannot be ruled out,
including an ignored rule or an unrecognized condition. This is a conservative
review prompt; it does not establish that the later rule actually matches.
KiCad's native rule precedence and board DRC remain authoritative.
Custom DRC source containing `${` is unsupported because project text-variable
substitution can change the parsed rules before KiCad evaluates them.

`edge_clearance` is an optional project-authored minimum for the mapped pair.
Requirements above 500 mm remain incomplete: KiCad 10.0.0 and 10.0.5 clamp
the applied minimum to 500 mm, and other versions have not been verified.
It must match one active native `(constraint edge_clearance (min ...))` rule
under the exact `A.inDiffPair(...)` selector. KiCad DRC measures the copper to
board-edge distance; this audit checks the configured bound and never chooses
a universal distance or infers which signals are critical.

The report binds the project settings, board, optional rule file, native DRC
report and command, validation summary, selected KiCad version, project image,
and source inventory hashes. The default is `review`; policy can set `block`,
`off`, or an exact fingerprint ignore. A missing map is `NOT_REQUESTED` and
does not infer pair limits from net names. This check audits rule configuration
only. KiCad native DRC evaluates actual board geometry, while engineers remain
responsible for selecting suitable interface and stack-up limits.

When no pair map is present, `pcb.differential_pair_rule_coverage` remains
`NOT_REQUESTED`. The independent
`signal.named_pair_without_reviewed_requirement` heuristic can still identify
common complementary net-name patterns and ask for review; it does not convert
those names into requirements or geometric limits.

## Verify that custom PCB rules load in native DRC

During exact-version native validation, a PCB project that contains a
`.kicad_dru` file receives an additional `drc_rule_compilation` check. The
tooling copies the rule file and optional `.kicad_pro` settings into a temporary
directory, appends a uniquely named terminal clearance rule that must flag the
synthetic board's track pair, then runs KiCad DRC using the project's pinned
image. The retained receipt records source hashes, the observed KiCad version,
the sentinel violation count, and the native report; the temporary source
copies are removed after the command. This adapts the terminal-rule probe idea
from [kicad-druid](https://github.com/Cimos/kicad-druid) without importing its
implementation or project data.

The check fails if the exact native version cannot be confirmed or the final
sentinel is not reported. This catches malformed custom-rule files that stop
DRC from running. KiCad documents that custom-rule syntax errors prevent DRC
from running and recommends checking rule syntax in the editor; the automated
probe supplies a source-bound native execution check for the same failure
class ([KiCad 10 PCB Editor documentation](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)).

This is a compilation/load check, not a semantic audit of every project rule.
A syntactically valid condition or layer typo can load while failing to match
the intended board objects; the terminal sentinel still passes in that case.
Use the mapped DRC-coverage checks for independently authored limits and the
normal board DRC run for board geometry. Neither result establishes electrical
approval or fabrication readiness. The tooling-owned synthetic control and
fault, plus the exact-version native lane, are documented in
[`tests/fixtures/design_lint/pcb-dru-rule-compilation/`](../tests/fixtures/design_lint/pcb-dru-rule-compilation/README.md).

## Review custom PCB rules with no constraints

`pcb.custom_drc_rule_without_constraint` asks for review when a source-bound
KiCad 10 `.kicad_dru` contains a named top-level rule with no direct
`(constraint ...)` clause. The exact file hash, rule name and ordinal, zero
constraint count, and configured KiCad version appear in the finding. It
defaults to `review`; project policy can select `block`, `off`, or an
exact-fingerprint ignore.

An unconstrained rule may be an intentional placeholder, so this is a
structural prompt rather than an electrical defect claim. The rule does not
infer which constraint the project should add or whether it applies to the
board. If the rule file contains `${...}`, this check stays quiet because a
substitution may supply or alter constraints; the separate text-variable
review covers that file. Native compilation proves the rule file loads, not
that each authored rule has useful effect. Use normal board DRC and reviewed
project requirements for those decisions.

Tooling-owned fault and constrained-control fixtures cover source binding,
policy, fingerprints, CLI/MCP parity, and pinned KiCad 10.0.0/10.0.5
compilation. The native terminal sentinel passes even when the authored rule
has no constraint, showing why compilation proof alone does not enumerate
rule content. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-rule-without-constraint/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_rule_without_constraint.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_rule_without_constraint")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_rule_without_constraint_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_rule_without_constraint")'
```

## Review duplicate custom DRC rule names

`pcb.custom_drc_duplicate_rule_name` asks for review when a source-bound
KiCad 10 `.kicad_dru` repeats the exact same top-level rule name. KiCad uses
rule names as identifiers in DRC reports and documents them as unique. The
finding identifies the name and every source ordinal, plus the rule-file hash
and configured KiCad version. It defaults to `review`; project policy can
select `block`, `off`, or an exact-fingerprint ignore.

Names are compared exactly; case variants are distinct. Comments do not count
as declarations. This prompt does not decide which rule should be renamed or
whether either rule expresses the intended board constraint. Files containing
`${...}` are deferred to the text-variable review because substitution may
change the declaration. The exact-version native sentinel verifies that a
duplicate-name file still reaches a final rule; it does not establish the
behavior of each authored rule.

Synthetic fault/control fixtures cover duplicate names, unique names, case
variants, comments, source binding, policy, fingerprint changes, CLI/MCP
parity, and digest-pinned KiCad 10.0.0/10.0.5 compilation. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-duplicate-rule-name/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_duplicate_rule_names.py \
  tests/test_design_lint_mcp_parity_pcb_dru_duplicate_rule_names.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_duplicate_rule_name")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_duplicate_rule_names_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_duplicate_rule_name")'
```

## Review case-folded custom DRC rule names

`pcb.custom_drc_casefold_rule_name_collision` asks for review when distinct
exact top-level names in a source-bound KiCad 10 version-1 `.kicad_dru` file
share one Unicode case-folded spelling. The finding preserves the exact names,
their source ordinals, the case-folded key, file hash, and configured KiCad
version. It defaults to `review`; project policy can select `block`, `off`, or
an exact-fingerprint ignore.

This is a naming ambiguity prompt only. It does not claim that KiCad treats
case-folded names as duplicate identifiers, merges their behavior, or changes
DRC results. Names are compared without whitespace or compatibility
normalization; empty names are skipped, and comments and nested text are not
declarations. Exact duplicate names remain covered by
`pcb.custom_drc_duplicate_rule_name`. Files containing `${...}` are deferred
because substitution may change declarations. The rule does not inspect
conditions, constraints, severity, or board applicability.

Synthetic fault/control fixtures cover multiple case-fold groups, distinct
names, exact-duplicate-only controls, source identity, policy, fingerprints,
and CLI/MCP parity. No native behavior is claimed or required. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-casefold-name-collision/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_casefold_rule_name_collisions.py \
  tests/test_design_lint_mcp_parity_pcb_dru_casefold_rule_name.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_casefold_rule_name_collision")'
```

## Review conflicting custom DRC severities

`pcb.custom_drc_conflicting_severities` asks for review when one source-bound
KiCad 10 custom rule declares two or more different supported severities. The
finding preserves the exact rule name, ordinal, source hash, configured KiCad
version, and severity order. The default is `review`; project policy can
select `block`, `off`, or an exact-fingerprint ignore.

The check requires every direct severity clause to contain one supported
value. Identical repeated values, malformed clauses, nested text, and files
containing `${...}` are outside the predicate. It does not choose the intended
severity or assume the same precedence in every version. In the tooling-owned
probe, KiCad 10.0.5 reported two `warning` violations for an `error` then
`warning` rule and two `error` violations for a single-`error` control. KiCad
10.0.0 reported no authored track-width violations for either file, although
the appended terminal sentinel fired. The version-specific output is preserved
in the [fixture note](../tests/fixtures/design_lint/pcb-dru-conflicting-severities/README.md).

Synthetic tests cover source binding, identical and conflicting severities,
comments, policy, fingerprint changes, and CLI/MCP parity. The native lane
repeats the fault/control probe twice on digest-pinned KiCad 10.0.0 and 10.0.5.

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_conflicting_severities.py \
  tests/test_design_lint_mcp_parity_pcb_dru_conflicting_severities.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_conflicting_severities")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_conflicting_severities_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_conflicting_severities")'
```

## Review custom PCB rule text-variable substitutions

`pcb.custom_drc_text_variable_review` asks for review when a source-bound
`.kicad_dru` contains `${`, without requiring a project-authored rule map. KiCad
expands text variables before parsing; this tooling does not evaluate that
substitution. Review the resolved rules and their severities, conditions, and
limits against project intent. A token in a comment also prompts review because
the substitution precedes parsing. The finding does not assert that the
variable is invalid or that a rule is ignored. Its default is `review`; the
project may select `block`, `off`, or an exact-fingerprint ignore.
The finding lists the sorted unique names of complete `${NAME}` tokens it sees;
it does not expose their values or resolve their origins. A malformed or
incomplete token still prompts review even when no complete name can be listed.
The finding binds source-verified custom-rule, project, and board file hashes;
changing any of them invalidates an exact ignore. The hashes do not bind
resolved variables or contextual values such as paths or runtime environment.
An ignore must not be treated as proof that those values remain unchanged;
projects needing continued review can select `block` instead.

The literal ignore and exclusion scanners do not expand variables. If raw
source cannot be parsed, inspection remains `BLOCKED`; the review candidate
does not suppress the parsing failure. A separate
[synthetic native experiment](../tests/fixtures/design_lint/drc-severity-text-variable/README.md)
demonstrates KiCad's severity substitution on the pinned 10.0.0 and 10.0.5
images; it does not run the local lint analyzer or establish project intent.

## Review explicitly ignored custom PCB rules

`pcb.custom_drc_rule_ignored` prompts for review when a PCB project's
source-bound `.kicad_dru` contains a named top-level rule with an explicit
`(severity ignore)` clause. The finding identifies the rule file, SHA-256,
declaration ordinal and name, and the project's exact configured KiCad version.
Its default mode is `review`; a project may use the usual `block`, `off`, or
exact-fingerprint ignore policy.

This is an intent check. Some rules are intentionally ignored, so the finding
does not claim the board is defective or that the rule should be enabled. It
does not inspect global `.kicad_pro` ignored checks, evaluate custom-rule
conditions or limits, or create requirements for other rules. Mapped DRC rule
coverage and the native compilation probe remain separate checks. The
tooling-owned parser inputs are documented in
[`tests/fixtures/design_lint/pcb-dru-ignored-rules/`](../tests/fixtures/design_lint/pcb-dru-ignored-rules/README.md).

## Review custom PCB rules that assign exclusion severity

`pcb.custom_drc_rule_excluded` prompts when a PCB project's source-bound
`.kicad_dru` contains a named top-level rule with an explicit
`(severity exclusion)` clause. The finding identifies the rule file, SHA-256,
declaration ordinal and name, the exclusion severity, and the project's exact
configured KiCad version. Its default mode is `review`; projects may choose
`block`, `off`, or an exact-fingerprint ignore.

The pinned native fixture distinguishes `exclusion` from `ignore`.
KiCad 10.0.5 marks the reported violation `excluded: true`, while 10.0.0
omits that marker. Both report error severity in this fixture. Check the
source rule when interpreting the older result. The finding asks whether
excluding violations matching that rule is intentional. It does not claim a
matching violation exists, that
the rule is too broad, or that it should use another severity. The check does
not evaluate conditions, limits, board geometry, or DRC output. See the
[KiCad 10 PCB Editor DRC documentation](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
and the tooling-owned synthetic fixtures in
[`tests/fixtures/design_lint/pcb-dru-severity-exclusions/`](../tests/fixtures/design_lint/pcb-dru-severity-exclusions/README.md).

## Review suppressed core native PCB DRC checks

`pcb.core_drc_check_ignored` prompts when a KiCad 10.x PCB project's
source-hashed `.kicad_pro` sets one of five core checks to `ignore`:
`unconnected_items`, `shorting_items`, `tracks_crossing`, `clearance`, or
`copper_edge_clearance`. KiCad stores these settings under
`board.design_settings.rule_severities`; the exact project-configured patch
version is recorded in the finding. The supported checks have Error defaults
in the [KiCad 10 DRC reference][kicad-10-drc].

The finding asks an engineer to confirm the suppression. It does not claim the
board is defective or that every project must enable every check. The rule
leaves KiCad's documented default-ignore footprint and presentation checks
quiet, and it does not inspect per-violation exclusions, Warning settings,
custom rules, or PCB geometry. The separate `pcb.drc_exclusion_present` rule
reviews saved per-violation exclusions. Projects can use the usual `review`, `block`,
`off`, or exact-fingerprint ignore policy. Tooling-owned fault and control
settings are in
[`tests/fixtures/design_lint/pcb-core-drc-disabled/`](../tests/fixtures/design_lint/pcb-core-drc-disabled/README.md).

[kicad-10-drc]: https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#drc-configuration
[kicad-10-custom-drc-rules]: https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#custom-design-rules

## Review Error-default core DRC checks downgraded to Warning

`pcb.core_drc_check_warning` prompts when a KiCad 10.x PCB project's
source-hashed `.kicad_pro` sets one of five Error-default core DRC checks to
`warning`: `unconnected_items`, `shorting_items`, `tracks_crossing`,
`clearance`, or `copper_edge_clearance`. The finding records the exact settings
file hash, check ID, configured severity, and project KiCad version. Its
default mode is `review`; projects may use `block`, `off`, or exact-fingerprint
ignore.

Warning findings remain visible in DRC. The prompt asks whether lowering the
severity of an Error-default check was intentional; it does not claim the
board is defective or that Warning is unacceptable for every project. Other
core DRC checks and custom-rule severities remain outside this bounded rule.
KiCad's [DRC reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
lists the covered checks and their Error defaults. The source-bound synthetic
fixtures are documented in
[`tests/fixtures/design_lint/pcb-core-drc-warning/`](../tests/fixtures/design_lint/pcb-core-drc-warning/README.md).

## Review documented DFM Error-default DRC checks downgraded to Warning

`pcb.dfm_drc_check_warning` prompts when a KiCad 10.0.x PCB project's
source-hashed `.kicad_pro` sets one of fourteen documented Error-default DFM
checks to `warning`: `hole_clearance`, `hole_to_hole`, `track_width`,
`track_angle`, `track_segment_length`, `annular_width`, `drill_out_of_range`,
`microvia_drill_out_of_range`, `courtyards_overlap`, `malformed_courtyard`,
`invalid_outline`, `solder_mask_bridge`, `track_on_post_machined_layer`, or
`via_diameter`.
The finding records the settings hash, check ID, configured severity, and exact
project KiCad version. Its default mode is `review`; projects may use `block`,
`off`, or exact-fingerprint ignore.

The warning remains visible in DRC. This prompt asks whether lowering the
documented default severity was intentional; it does not claim a violation
exists or that a project must retain KiCad's default. The core copper-edge
check is covered separately by `pcb.core_drc_check_warning`. KiCad's
[DRC reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html) lists the
DFM defaults; tooling-owned synthetic settings are in
[`tests/fixtures/design_lint/pcb-dfm-drc-warning/`](../tests/fixtures/design_lint/pcb-dfm-drc-warning/README.md).

## Review documented DFM Error-default DRC checks set to Ignore

`pcb.dfm_drc_check_ignored` prompts when a KiCad 10.0.x PCB project's
source-hashed `.kicad_pro` sets one of the same fourteen documented
Error-default DFM checks to `ignore`. KiCad disables the selected check at this
severity. The finding records the settings hash, check ID, configured
severity, and exact project KiCad version. Its default mode is `review`; a
project can choose `block`, `off`, or exact-fingerprint ignore.

The prompt asks whether suppressing the check was intentional; it does not
claim a violation exists or require every check to remain enabled. It reads
project settings and does not run DRC or determine whether a check applies to a
particular board. KiCad's [DRC reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
describes Ignore behavior. Tooling-owned synthetic settings are in
[`tests/fixtures/design_lint/pcb-dfm-drc-ignored/`](../tests/fixtures/design_lint/pcb-dfm-drc-ignored/README.md).

## Review an underconfigured project-authored plated-hole minimum

`pcb.plated_hole_drill_minimum_underconfigured` applies only when a PCB
project declares `design_lint.pcb_drill_minimum_map`. The map names a reviewed
minimum plated-hole drill in integer nanometers and its source basis. The lint
compares that requirement with the exact source-hashed
`.kicad_pro` value at
`board.design_settings.rules.min_through_hole_diameter`. A missing explicit
value or a value below the project minimum produces one `REVIEW`; an equal or
stricter native minimum is quiet. Projects can set `block`, `off`, or an exact
fingerprint ignore.

For example, the project manifest may carry:

```json
{
  "design_lint": {
    "pcb_drill_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_plated_hole_drill_nm": 250000
    }
  }
}
```

The rule supports exact KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native
fixtures verify that KiCad DRC reports a 0.2 mm plated-hole pad when its
configured minimum is 0.3 mm, accepts the exact 0.3 mm boundary, and misses the
0.2 mm hole when configured at 0.1 mm. This adds a project-authored capability
comparison around KiCad's native `drill_out_of_range` behavior, which covers
mechanically drilled through, blind, and buried vias as well as holes in pads.
It does not inspect individual board holes, validate the chosen capability
record for the actual fabricator, check the separate microvia laser-drill
minimum, or establish manufacturing readiness.
The tooling-owned synthetic fault/control inputs are documented in
[`tests/fixtures/design_lint/pcb-drill-minimum/`](../tests/fixtures/design_lint/pcb-drill-minimum/README.md).

## Review an underconfigured project-authored microvia drill minimum

`pcb.microvia_drill_minimum_underconfigured` applies only when a PCB project
declares `design_lint.pcb_microvia_drill_minimum_map`. The map names a reviewed
minimum microvia drill in integer nanometers and its source basis. The lint
compares that requirement with the exact source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_microvia_drill`. A missing explicit value or
a value below the project minimum produces one `REVIEW`; an equal or stricter
native minimum is quiet. Projects can set `block`, `off`, or an exact
fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_microvia_drill_minimum_map": {
      "schema_version": "1",
      "basis": "Approved laser-drill capability record",
      "minimum_microvia_drill_nm": 150000
    }
  }
}
```

The rule supports exact KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native
fixtures verify that KiCad DRC reports a 0.1 mm microvia when its configured
minimum is 0.2 mm, accepts the exact 0.2 mm boundary, and misses the 0.1 mm
hole when configured at 0.1 mm. KiCad's
[PCB Editor DRC reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
documents a separate microvia hole-size check and board-level minimum setting.
This rule compares authored configuration; it does not inspect board geometry,
validate the capability record, or verify that `microvia_drill_out_of_range`
remains enabled. Native DRC and the separate DFM severity review remain
necessary. Tooling-owned synthetic fault/control inputs are documented in
[`tests/fixtures/design_lint/pcb-microvia-drill-minimum/`](../tests/fixtures/design_lint/pcb-microvia-drill-minimum/README.md).

## Review an underconfigured project-authored via annular-width minimum

`pcb.via_annular_width_minimum_underconfigured` applies only when an
authoritative PCB project declares `design_lint.pcb_via_annular_width_map`.
The map records a reviewed minimum via annular width in integer nanometers and
its source basis. The lint compares that requirement with the exact
source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_via_annular_width`. A missing explicit value
or a value below the project minimum produces one `REVIEW`; an equal or stricter
native minimum is quiet. Projects can set `block`, `off`, or an exact
fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_via_annular_width_map": {
      "schema_version": "1",
      "basis": "Approved via-plating capability record",
      "minimum_via_annular_width_nm": 200000
    }
  }
}
```

The rule supports exact KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native fixtures verify that
`annular_width` reports the 0.05 mm fault with a configured 0.2 mm minimum, accepts the exact 0.2 mm
control, and misses the fault when configured at 0.05 mm. KiCad's
[Board Setup constraints](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html) include a minimum
annular-width setting, and the DRC reference defines the `annular_width` check for annular rings.
This lint compares project-authored configuration; it does not inspect actual board geometry,
validate the capability record, or verify that the DRC severity remains Error. Native DRC and the
separate DFM severity review remain necessary. Synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-via-annular-width-minimum/`](../tests/fixtures/design_lint/pcb-via-annular-width-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_via_annular_width_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_via_annular_width_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.via_annular_width_minimum_underconfigured")'
```

The exact-native lane adds `tests/test_pcb_via_annular_width_minimum_native.py`,
the `native_kicad` and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_VIA_ANNULAR_WIDTH_FIXTURES=1`.

## Review an underconfigured project-authored via-diameter minimum

`pcb.via_diameter_minimum_underconfigured` applies when an authoritative PCB
project declares `design_lint.pcb_via_diameter_minimum_map`. The map records a
reviewed minimum via diameter in integer nanometers and its source basis. The
lint compares it with the exact source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_via_diameter`. A missing explicit value or a
value below the project minimum produces one `REVIEW`; an equal or stricter
native minimum is quiet. Projects can choose `block`, `off`, or an exact
fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_via_diameter_minimum_map": {
      "schema_version": "1",
      "basis": "Approved via capability record",
      "minimum_via_diameter_nm": 500000
    }
  }
}
```

The rule supports KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native DRC
fixtures report `via_diameter` for the 0.4 mm via with a 0.5 mm floor, accept
the exact 0.5 mm boundary control, and miss the fault when the floor is 0.3 mm.
Both versions report `via_diameter` as Error when no severity override is
present. This comparison does not inspect every via's geometry, validate the
capability record, or run DRC; the separate DFM severity review and native DRC
remain necessary. Synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-via-diameter-minimum/`](../tests/fixtures/design_lint/pcb-via-diameter-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_via_diameter_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_via_diameter_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.via_diameter_minimum_underconfigured")'
```

The exact-native lane adds `tests/test_pcb_via_diameter_minimum_native.py`,
the `native_kicad` and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_VIA_DIAMETER_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored board-wide track-width minimum

`pcb.track_width_minimum_underconfigured` applies when a PCB project declares
`design_lint.pcb_track_width_minimum_map`. The map records an independently
reviewed board-wide minimum track width in integer nanometers and its source
basis. The lint compares it with the exact source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_track_width`. A missing explicit value or a
value below the project minimum produces one `REVIEW`; an equal or stricter
native minimum is quiet. Project policy can set `block`, `off`, or an exact
fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_track_width_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_track_width_nm": 300000
    }
  }
}
```

Exact-version native fixtures on KiCad 10.0.0 and 10.0.5 verify that
`track_width` reports four synthetic 0.3 mm tracks with a 0.4 mm floor, accepts
the exact 0.3 mm boundary, and misses the tracks with a 0.2 mm floor or no
explicit minimum. The board-wide setting does not replace project-authored
per-net width screens, calculate ampacity, inspect copper continuity, or verify
that `track_width` remains at Error. Native DRC and the separate DFM severity
review remain necessary. Tooling-owned synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-track-width-minimum/`](../tests/fixtures/design_lint/pcb-track-width-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_track_width_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_track_width_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_width_minimum_underconfigured")'
```

The exact-native lane adds `tests/test_pcb_track_width_minimum_native.py`,
the `native_kicad` and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_TRACK_WIDTH_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored board-wide copper-clearance minimum

`pcb.clearance_minimum_underconfigured` applies when an authoritative PCB
project declares `design_lint.pcb_clearance_minimum_map`. The map records an
independently reviewed board-wide copper-clearance minimum in integer
nanometers and its source basis. The lint compares it with the exact
source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_clearance`. A missing explicit value or a
value below the project requirement produces one `REVIEW`; an equal or
stricter native minimum is quiet. Projects can set `block`, `off`, or an exact
fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_clearance_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_clearance_nm": 300000
    }
  }
}
```

The rule supports exact KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native
fixtures use two separate-net copper pads with a 0.3 mm gap: DRC reports
`clearance` at a 0.4 mm floor, accepts the exact 0.3 mm boundary, and misses
the same gap with a 0.2 mm or absent explicit floor. This check compares only
the project setting; it does not inspect every copper pair, choose a universal
fabrication limit, or verify that the `clearance` check remains at Error.
Native DRC and the separate core DRC severity review remain necessary.
Tooling-owned synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-clearance-minimum/`](../tests/fixtures/design_lint/pcb-clearance-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_clearance_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_clearance_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.clearance_minimum_underconfigured")'
```

The exact-native lane adds `tests/test_pcb_clearance_minimum_native.py`, the
`native_kicad` and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_CLEARANCE_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored board-wide copper-to-edge minimum

`pcb.copper_edge_clearance_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_copper_edge_clearance_minimum_map`. The map records a reviewed
board-wide copper-to-edge minimum in integer nanometers and its source basis.
The lint compares it with the exact source-hashed `.kicad_pro` value at
`board.design_settings.rules.min_copper_edge_clearance`. A missing explicit
value uses the version-audited KiCad 10.0.0/10.0.5 default of 500000 nm. One
`REVIEW` is produced only when the effective native minimum is below the
project requirement; an equal or stricter value is quiet. Projects can set
`block`, `off`, or an exact fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_copper_edge_clearance_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_copper_edge_clearance_nm": 300000
    }
  }
}
```

The rule supports exact KiCad 10.0.0 and 10.0.5 settings. Digest-pinned native
fixtures place a synthetic SMD pad 0.3 mm from a rectangular board edge: DRC
reports `copper_edge_clearance` at a 0.4 mm floor and with the absent-setting
0.5 mm default, accepts the exact 0.3 mm boundary, and misses it with a 0.2 mm
floor. This check compares only the board-wide project setting; it does not inspect every edge,
routed hole, custom-rule exception, copper geometry, or fabricated clearance.
It also does not verify that the native `copper_edge_clearance` severity
remains Error. Native DRC and the separate core severity review remain
necessary. Tooling-owned synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-copper-edge-clearance-minimum/`](../tests/fixtures/design_lint/pcb-copper-edge-clearance-minimum/README.md).

KiCad 10 documents the board-level copper-to-edge constraint and the
`copper_edge_clearance` DRC check in its
[PCB Editor reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_copper_edge_clearance_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_copper_edge_clearance_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.copper_edge_clearance_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_copper_edge_clearance_minimum_native.py`, the `native_kicad`
and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_COPPER_EDGE_CLEARANCE_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored copper-to-hole minimum

`pcb.copper_hole_clearance_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_copper_hole_clearance_minimum_map`. The map records the
independently reviewed board-wide copper-to-hole minimum in integer nanometers
and its source basis. The lint compares it with the exact source-hashed
`.kicad_pro` setting at
`board.design_settings.rules.min_hole_clearance`. A missing explicit setting
uses the version-audited 250000 nm default for KiCad 10.0.5. One
`REVIEW` is produced only when the effective native value is below the project
requirement; an equal or stricter value is quiet. Projects can set `block`,
`off`, or an exact fingerprint ignore.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_copper_hole_clearance_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_copper_hole_clearance_nm": 300000
    }
  }
}
```

Digest-pinned native fixtures place a synthetic mounting hole 0.2 mm from a
separate-net copper pad. KiCad reports `hole_clearance` at a 0.4 mm minimum,
accepts the exact 0.2 mm boundary, and accepts the gap at 0.1 mm. With the
setting absent, KiCad 10.0.5 reports the audited 0.25 mm default. KiCad 10.0.0
did not report the synthetic `hole_clearance` case, so that version is outside
this rule's support boundary.
The rule does not choose a universal clearance, inspect every hole/copper
pair, account for custom-rule exceptions, or run DRC. It does not verify that
the native `hole_clearance` severity remains Error; native DRC and the separate
DFM severity review remain necessary. The `hole_clearance` constraint and
setting are documented in the
[KiCad 10 PCB Editor reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html).
Tooling-owned synthetic inputs are documented in
[`tests/fixtures/design_lint/pcb-copper-hole-clearance-minimum/`](../tests/fixtures/design_lint/pcb-copper-hole-clearance-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_copper_hole_clearance_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_copper_hole_clearance_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.copper_hole_clearance_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_copper_hole_clearance_minimum_native.py`, the `native_kicad`
and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_COPPER_HOLE_CLEARANCE_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored hole-to-hole minimum

`pcb.hole_to_hole_clearance_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_hole_to_hole_clearance_minimum_map`. The map records an
independently reviewed minimum spacing between mechanically drilled holes in
integer nanometers and its source basis. The lint compares it with the exact
source-hashed `.kicad_pro` setting at
`board.design_settings.rules.min_hole_to_hole`. An absent setting produces a
`REVIEW`; tooling does not infer a KiCad default. A lower configured value also
produces one `REVIEW`, while an equal or stricter value is quiet. Projects can
use the existing `block`, `off`, or exact-fingerprint ignore policy.
The full design-lint scan currently requires the shared DRC-exclusion reader's
supported `design_settings.meta.version` 2; unsupported metadata versions stop
inspection before this rule runs, even when the exclusions list is empty.

For example, a project manifest may carry:

```json
{
  "design_lint": {
    "pcb_hole_to_hole_clearance_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabrication capability record",
      "minimum_hole_to_hole_clearance_nm": 400000
    }
  }
}
```

The native regression uses two tooling-owned non-plated round holes with
0.8 mm drills and 1.1 mm center spacing. KiCad 10.0.0 and 10.0.5 report
`hole_to_hole` with a 0.4 mm floor and accept the exact 0.3 mm boundary and a
weaker 0.2 mm setting. The rule compares the project-wide minimum only. It
does not inspect every hole pair, infer a fabrication capability, resolve
custom-rule exceptions, run DRC, verify DRC severity, or establish fabricated
spacing. KiCad's mechanical hole check scope is described in the
[KiCad 10 PCB Editor reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#drc-configuration).
The test inputs are documented in
[`tests/fixtures/design_lint/pcb-hole-to-hole-clearance-minimum/`](../tests/fixtures/design_lint/pcb-hole-to-hole-clearance-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_hole_to_hole_clearance_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_hole_to_hole_clearance_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.hole_to_hole_clearance_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_hole_to_hole_clearance_minimum_native.py`, the `native_kicad`
and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_HOLE_TO_HOLE_CLEARANCE_MINIMUM_FIXTURES=1`.

## Review incomplete project-authored silkscreen clearance coverage

`pcb.silkscreen_clearance_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_silkscreen_clearance_minimum_map`. The map records an
independently reviewed, board-wide silkscreen-to-other-object minimum in
integer nanometers, its basis, and the exact name of the intended custom DRC
rule:

```json
{
  "design_lint": {
    "pcb_silkscreen_clearance_minimum_map": {
      "schema_version": "1",
      "basis": "Approved manufacturer silkscreen clearance capability",
      "rule_name": "SILK_TO_MASK_CLEARANCE",
      "minimum_silkscreen_clearance_nm": 300000
    }
  }
}
```

The matching `.kicad_dru` rule must be named exactly as declared, have no
condition or layer restriction, contain exactly one `silk_clearance` minimum
at least as strict as the authored value, and use `error` severity. For
example:

```lisp
(version 1)
(rule "SILK_TO_MASK_CLEARANCE"
  (severity error)
  (constraint silk_clearance (min 0.3mm)))
```

The source-bound REVIEW finding identifies missing, weak, warning-level,
conditional, layer-restricted, ambiguous, or unresolved coverage. KiCad
evaluates custom rules in reverse file order and stops at the first matching
rule, so a later `silk_clearance` rule leaves this broad requirement
unconfirmed. The checker does not evaluate custom-rule conditions or prove
that every observed placement is covered. The native DRC run remains the
geometry check.

KiCad documents its board-level silkscreen minimum item clearance for spacing
between silkscreen objects; custom `silk_clearance` rules can specify clearance
between silkscreen and objects on other layers. In the tooling-owned test
board, the `.kicad_pro` `board.design_settings.rules.min_silk_clearance` value
alone, even set to 2.0 mm, did not report the synthetic 0.075 mm line-to-pad
mask gap in either tested version. The digest-pinned native fixtures confirm
that the custom rule does report it at 0.2 mm, while 0.075 mm and 0.05 mm
minimums accept the measured gap. The rule does not choose a manufacturer
minimum, establish mask expansion, or prove fabricated spacing. It is limited
to KiCad 10.0.0 and 10.0.5; no other version is enabled without exact native
evidence. See the [KiCad 10 DRC configuration][kicad-10-drc] and
[custom design rules][kicad-10-custom-drc-rules].

Tooling-owned synthetic inputs and hashes are documented in
[`tests/fixtures/design_lint/pcb-silkscreen-clearance-minimum/`](../tests/fixtures/design_lint/pcb-silkscreen-clearance-minimum/README.md).
Select the focused gate with:

```sh
python -I -m pytest -q \
  tests/test_pcb_silkscreen_clearance_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_silkscreen_clearance_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.silkscreen_clearance_minimum_underconfigured")'
```

The native lane adds
`tests/test_pcb_silkscreen_clearance_minimum_native.py`, the `native_kicad`
and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_SILKSCREEN_CLEARANCE_MINIMUM_FIXTURES=1`. The existing
project rule override, `off`, and exact-fingerprint ignore controls apply.

## Review an underconfigured project-authored solder-mask web minimum

`pcb.solder_mask_web_minimum_underconfigured` applies when an authoritative
PCB project declares `design_lint.pcb_solder_mask_web_minimum_map`. The map
records an independently reviewed minimum solder-mask web width in integer
nanometers and its evidence basis. The lint compares it with the exact
source-hashed `.kicad_pcb` setting at `setup/solder_mask_min_width`. For KiCad
10.0.0 and 10.0.5, an absent setting means a 0 nm floor. A missing explicit
setting or a value below the project minimum produces one `REVIEW`; equal or
stricter settings are quiet. Projects can use the existing `block`, `off`, or
exact-fingerprint ignore policy.

For example, the project manifest may carry:

```json
{
  "design_lint": {
    "pcb_solder_mask_web_minimum_map": {
      "schema_version": "1",
      "basis": "Approved fabricator solder-mask capability record",
      "minimum_solder_mask_web_width_nm": 400000
    }
  }
}
```

KiCad's Board Setup describes this as the minimum distance between solder-mask openings; apertures
below the setting may merge. The setting is stored in the board file in KiCad 10, so the rule does
not use a legacy project JSON value. Digest-pinned native fixtures use two separate-net pads with a
0.3 mm mask web. KiCad 10.0.0 and 10.0.5 report `solder_mask_bridge` at a 0.4 mm setting, accept the
exact 0.3 mm boundary, and stay quiet at 0.2 mm or with the setting absent. See the
[KiCad 10 solder-mask settings reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html) and
[PCB file-format reference](https://dev-docs.kicad.org/en/file-formats/sexpr-pcb/).

The rule checks the board-wide setting only. It does not select a fabrication
limit, evaluate every pad's mask expansion, resolve custom bridge exceptions,
run DRC, or verify the `solder_mask_bridge` severity. Native DRC and the
separate DFM severity review remain necessary. Tooling-owned fixture hashes and
scope are documented in
[`tests/fixtures/design_lint/pcb-solder-mask-web-minimum/`](../tests/fixtures/design_lint/pcb-solder-mask-web-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_solder_mask_web_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_solder_mask_web_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.solder_mask_web_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_solder_mask_web_minimum_native.py`, the `native_kicad` and
`slow` markers, and
`KICAD_RUN_NATIVE_PCB_SOLDER_MASK_WEB_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored silkscreen text-height minimum

`pcb.silkscreen_text_height_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_silkscreen_text_height_minimum_map`. The map records an
independently reviewed minimum text height in integer nanometers and its basis.
The lint compares it with the exact source-hashed `.kicad_pro` setting at
`board.design_settings.rules.min_text_height`. For KiCad 10.0.0 and 10.0.5, an
absent setting is reported as not explicit; the rule does not guess an
effective default. A missing or lower setting produces one `REVIEW`; equal or
stricter settings are quiet. Project policy can set `block`, `off`, or an
exact-fingerprint ignore.

For example, the project manifest may carry:

```json
{
  "design_lint": {
    "pcb_silkscreen_text_height_minimum_map": {
      "schema_version": "1",
      "basis": "Approved manufacturer minimum label-height requirement",
      "minimum_silkscreen_text_height_nm": 300000
    }
  }
}
```

Digest-pinned native fixtures use a single 0.3 mm silkscreen text object.
KiCad 10.0.0 and 10.0.5 report `text_height` at a 0.4 mm floor and when the
setting is absent. They accept the exact 0.3 mm boundary and a lower 0.2 mm
floor. The absent-setting observation does not establish a numeric default,
so the lint still reports it as not explicit. The fixture also reports an
independent `text_thickness` warning; the native regression asserts only the
`text_height` result. The lint does not inspect
individual text objects, glyph geometry, overrides, or perceived legibility;
it does not choose a manufacturer limit or verify DRC severity. Tooling-owned
fixture hashes and scope are documented in
[`tests/fixtures/design_lint/pcb-silkscreen-text-height-minimum/`](../tests/fixtures/design_lint/pcb-silkscreen-text-height-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_silkscreen_text_height_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_silkscreen_text_height_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.silkscreen_text_height_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_silkscreen_text_height_minimum_native.py`, the `native_kicad`
and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_SILKSCREEN_TEXT_HEIGHT_MINIMUM_FIXTURES=1`.

## Review an underconfigured project-authored silkscreen text-thickness minimum

`pcb.silkscreen_text_thickness_minimum_underconfigured` applies when an
authoritative PCB project declares
`design_lint.pcb_silkscreen_text_thickness_minimum_map`. The map records an
independently reviewed text-thickness minimum in integer nanometers and its
basis. The lint compares it with the exact source-hashed `.kicad_pro` setting
at `board.design_settings.rules.min_text_thickness`. For KiCad 10.0.0 and
10.0.5, an absent setting is reported as not explicit; the rule does not guess
an effective default. A missing or lower setting produces one `REVIEW`; equal
or stricter settings are quiet. Project policy can set `block`, `off`, or an
exact-fingerprint ignore.

For example, the project manifest may carry:

```json
{
  "design_lint": {
    "pcb_silkscreen_text_thickness_minimum_map": {
      "schema_version": "1",
      "basis": "Approved manufacturer minimum silkscreen stroke-width requirement",
      "minimum_silkscreen_text_thickness_nm": 100000
    }
  }
}
```

KiCad documents `text_thickness` as a warning for text outside the configured
range; the board-wide minimum text thickness lives in Board Setup constraints
and also applies to text on any layer. Digest-pinned native fixtures use a
tooling-owned 0.3 mm front-silkscreen text. KiCad 10.0.0 and 10.0.5 report
`text_thickness` at a 0.1 mm floor and with the setting absent. They accept the
exact 0.075 mm effective stroke boundary and a lower 0.05 mm floor. The
absent-setting observation does not establish a numeric default, so the lint
still reports it as not explicit. An independent `text_height` warning is
excluded from the native assertion. The lint does not inspect individual text
objects, external font glyphs, layer-specific requirements, visibility, or
perceived legibility; it does not choose a manufacturer limit or verify DRC
severity. Tooling-owned setting hashes and the shared synthetic board are
documented in
[`tests/fixtures/design_lint/pcb-silkscreen-text-thickness-minimum/`](../tests/fixtures/design_lint/pcb-silkscreen-text-thickness-minimum/README.md).

Select the focused rule and CLI/MCP parity tests with:

```sh
python -I -m pytest -q \
  tests/test_pcb_silkscreen_text_thickness_minimum.py \
  tests/test_design_lint_mcp_parity_pcb_silkscreen_text_thickness_minimum.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.silkscreen_text_thickness_minimum_underconfigured")'
```

The exact-native lane adds
`tests/test_pcb_silkscreen_text_thickness_minimum_native.py`, the
`native_kicad` and `slow` markers, and
`KICAD_RUN_NATIVE_PCB_SILKSCREEN_TEXT_THICKNESS_MINIMUM_FIXTURES=1`.

## Review downgraded signal-integrity DRC checks

`pcb.signal_integrity_drc_check_downgraded` prompts when a KiCad 10.0.x PCB
project's source-hashed `.kicad_pro` sets one of five Error-default
signal-integrity checks to `warning` or `ignore`: `length_out_of_range`,
`skew_out_of_range`, `too_many_vias`, `diff_pair_gap_out_of_range`, or
`diff_pair_uncoupled_length_too_long`. The finding records the exact project
version, settings hash, check ID, and configured severity. The rule defaults
to `review`; project policy may set `block`, `off`, or an exact-fingerprint
ignore.

KiCad documents these checks and their Error defaults in the
[KiCad 10 DRC reference][kicad-10-drc]. Ignore disables the selected check.
The exact settings keys are confirmed against the versioned
[KiCad 10.0.0](https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/drc/drc_item.cpp)
and [10.0.5](https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/drc/drc_item.cpp)
sources. In particular, KiCad 10 uses the key `too_many_vias` for its via-count
check. The prompt does not determine whether matching custom constraints are
present or applicable, measure a route, or qualify signal integrity. Existing
project-authored differential-pair and signal-path coverage checks remain
separate. Synthetic settings are in
[`tests/fixtures/design_lint/pcb-signal-integrity-drc-severity/`](../tests/fixtures/design_lint/pcb-signal-integrity-drc-severity/README.md).

## Review downgraded electrical DRC checks

`pcb.electrical_drc_check_downgraded` prompts when a KiCad 10.0.x PCB
project's source-hashed `.kicad_pro` sets `creepage` or `starved_thermal` to
`warning` or `ignore`, despite their documented Error defaults. The finding
records the exact project version, settings hash, check ID, and configured
severity. The rule defaults to `review`; project policy may set `block`, `off`,
or an exact-fingerprint ignore.

The prompt asks whether the explicit severity change was intentional. It does
not prove that a creepage constraint applies, that a pad uses thermal relief,
or that a violation exists. It does not run DRC, inspect board copper, or
establish electrical or manufacturing approval. Tooling-owned synthetic
settings are in
[`tests/fixtures/design_lint/pcb-electrical-drc-severity/`](../tests/fixtures/design_lint/pcb-electrical-drc-severity/README.md).

The [KiCad 10 DRC reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#drc-configuration)
documents both checks with Error defaults. The
versioned [10.0.0 DRC item source][electrical-drc-items-100] and
[10.0.5 DRC item source][electrical-drc-items-105] confirm the serialized
keys. Their corresponding [10.0.0 settings source][electrical-drc-settings-100]
and [10.0.5 settings source][electrical-drc-settings-105] initialize all DRC
severities to Error before applying explicit default exceptions.

## Review lowered miscellaneous DRC checks

`pcb.miscellaneous_drc_check_downgraded` prompts when a KiCad 10.0.x PCB
project's source-hashed `.kicad_pro` sets one of nine Error-default
miscellaneous checks to `warning` or `ignore`: `footprint`,
`item_on_disabled_layer`, `items_not_allowed`, `npth_inside_courtyard`,
`pth_inside_courtyard`, `text_on_edge_cuts`, `through_hole_pad_without_hole`,
`unresolved_variable`, or `zones_intersect`. It records the exact project
version, settings hash, check ID, and severity, and defaults to `review`.

The KiCad 10 [DRC reference][kicad-10-drc] documents eight of these checks and
their Error defaults. Versioned [10.0.0][misc-drc-items-100] and
[10.0.5][misc-drc-items-105] DRC item sources list all nine editable keys,
including `text_on_edge_cuts`, which the manual omits from its table. Their
[10.0.0][misc-drc-settings-100] and [10.0.5][misc-drc-settings-105] settings
sources initialize DRC severities to Error before applying explicit
exceptions. The prompt asks whether lowering the severity was intentional. It
does not claim a violation exists, determine whether the check applies, run
DRC, inspect board geometry, or establish electrical or manufacturing
approval. Tooling-owned settings fixtures are in
[`tests/fixtures/design_lint/pcb-miscellaneous-drc-severity/`](../tests/fixtures/design_lint/pcb-miscellaneous-drc-severity/README.md).

## Review persisted per-violation PCB DRC exclusions

`pcb.drc_exclusion_present` prompts when a KiCad 10.0.x PCB project's
source-hashed `.kicad_pro` contains an individual saved DRC exclusion. The
finding includes the serialized marker, a stable marker hash, any saved comment,
and the exact project-configured KiCad patch version. The check reads the
`board.design_settings.drc_exclusions` list and accepts the KiCad 10.0 schema 2
string or marker/comment-pair forms.

The prompt asks an engineer to confirm that the exception is still intentional.
It does not assert that the excluded violation still exists or that the
exception is wrong. KiCad hides excluded violations unless the Exclusions view
is enabled; an absent comment is identified in the prompt. This check does not
run DRC, resolve the marker against current board objects, or inspect copper
geometry. Project policy can select `review`, `block`, `off`, or an
exact-fingerprint ignore. Tooling-owned synthetic settings are in
[`tests/fixtures/design_lint/pcb-drc-exclusions/`](../tests/fixtures/design_lint/pcb-drc-exclusions/README.md).

KiCad documents individual exclusions and their optional comments in the
[PCB Editor DRC reference][kicad-10-drc-exclusions]. Its tagged 10.0.7 source
stores marker/comment records under the project settings path
[`board.design_settings.drc_exclusions`][kicad-10-project-drc-exclusions].

[kicad-10-drc-exclusions]: https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#design-rule-checking
[kicad-10-project-drc-exclusions]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.7/pcbnew/board_design_settings.cpp

## Review mapped PCB signal-path DRC coverage

Use `design_lint.pcb_signal_path_rule_map` when a reviewed interface or timing
requirement defines exact PCB endpoint pads and route-length, bundle-skew, or
minimum board-edge clearance limits. The values below are synthetic examples
only:

```json
{
  "design_lint": {
    "pcb_signal_path_rule_map": {
      "schema_version": "1",
      "basis": "Reviewed synthetic serial-interface timing requirement",
      "paths": [
        {
          "id": "clock",
          "basis": "Synthetic clock path",
          "net": "SYNTH_CLK",
          "from_pad": "J1.1",
          "to_pad": "U1.1",
          "length": {"max_nm": 20000000},
          "edge_clearance": {"min_nm": 2000000}
        },
        {
          "id": "data",
          "basis": "Synthetic data path",
          "net": "SYNTH_DATA",
          "from_pad": "J1.2",
          "to_pad": "U1.2",
          "length": {"max_nm": 20000000}
        }
      ],
      "bundles": [
        {
          "id": "serial-bundle",
          "basis": "Synthetic inter-signal skew requirement",
          "path_ids": ["clock", "data"],
          "from_pad_pattern": "J1-*",
          "to_pad_pattern": "U1-*",
          "max_skew": {"max_nm": 100000}
        }
      ]
    },
    "rules": [
      {
        "rule_id": "pcb.signal_path_rule_coverage",
        "mode": "review",
        "reason": "Review native route rules against approved interface limits"
      }
    ]
  }
}
```

The audit requires every exact endpoint to appear on the mapped net in both the
source-bound schematic netlist and native PCB inventory. Endpoint pads must be
fitted, assigned to that net, and present in the same native copper component.
For a bundle, each KiCad `fromTo()` wildcard must resolve to exactly the mapped
endpoint set; an additional matching board pad makes coverage incomplete. The
project's `.kicad_dru` must contain exactly one matching `A.fromTo()` rule
with each authored length or skew bound. An edge-clearance minimum requires
one rule with the exact `A.NetName` selector for the mapped net; that native
rule applies to all copper on the net, including branches. KiCad DRC measures
the route geometry; the tooling only checks the authored minimum and exact
rule coverage. It does not infer signal criticality or select a universal
board-edge margin. Ignored native DRC
severities and a matching custom rule with `(severity ignore)` do not count as
coverage. Absent or duplicate rules, changed bounds, unsupported syntax, stale
endpoints, and disconnected pads remain review findings.

The map has no layer scope, so a matching rule with a layer clause is
unsupported even if its selector and bound match. Invalid or repeated layer
clauses are also unsupported. A later rule with the same constraint leaves
coverage incomplete unless the auditor can prove the conditions disjoint. It
currently proves this only for distinct literal `A.NetName` edge-clearance
selectors; it does not infer disjointness from different `fromTo` selectors.
This conservative review prompt does not establish an actual override. Inspect
native rule precedence and DRC results for the actual board.
Custom DRC source containing `${` is unsupported because project text-variable
substitution can change the parsed rules before KiCad evaluates them.

For an authored edge-clearance rule, net names containing quotes or control
characters are rejected because the exact supported `A.NetName` condition
cannot represent them safely.
An authored edge-clearance minimum above 500 mm remains incomplete. KiCad
10.0.0 and 10.0.5 clamp the native minimum to 500 mm; coverage above that
limit is unverified on other versions.

The report binds the project and board, optional rule file, native DRC receipt,
native PCB snapshot and command, KiCad version, and source inventory. Projects
can select `review`, `block`, `off`, or an exact fingerprint ignore. Missing
maps stay `NOT_REQUESTED`; net-name patterns do not create endpoint or timing
requirements. KiCad native DRC measures actual route length and skew. This
audit checks that the reviewed requirements are represented by active native
rules and that mapped endpoints agree with source and copper evidence; it does
not establish that a chosen limit is electrically appropriate, nor prove
off-board wiring or physical continuity.

## Review schematic and PCB component-inventory differences

`pcb.schematic_component_inventory` compares fitted, footprint-assigned
schematic components with the source-bound native PCB footprint inventory. It
prompts when a reference has no board placement, or when the exact assigned
footprint identity differs from the placed footprint identity. Component
references are compared case-insensitively; footprint identities are compared
exactly. DNP and empty-footprint schematic components are controls, and
board-only mechanical footprints are outside this check.

The rule defaults to `review`. A project can select `block`, `off`, or suppress
an exact finding through the existing fingerprint-ignore lifecycle. An
assigned footprint does not prove the part belongs on the board, and different
footprint IDs do not prove that the land patterns differ. Prompts ask the
reviewer to confirm whether a component is intentionally off-board or whether
the placed footprint is an approved alternate. Each finding binds the native
netlist digest, board digest, native footprint snapshot digest and schema,
KiCad version, image, and probe. Missing, stale, or unsupported evidence is
reported as a coverage gap, not as a clean comparison.

This is a placement and exact-name consistency screen. It does not compare
CAD values, DNP agreement, board-only parts, pad geometry, assembly state, or
electrical connectivity. Schematic/PCB value text has a separate review rule
described below. A matching footprint ID does not prove the fabricated board
matches the source.

## Review PCB footprints with no schematic reference

`pcb.board_only_footprint` compares every nonempty native PCB footprint
reference with references in the source-bound schematic netlist, ignoring case.
It prompts when a PCB reference has no schematic counterpart. This can surface
an accidental extra connector or component, while also prompting on intentional
mechanical, fiducial, fabrication, logo, or other board-only footprints.

The rule defaults to `off` because boards commonly contain intentional extras.
Projects can opt in with `review` or `block`, then suppress a reviewed exact
reference through the fingerprint-ignore lifecycle. The comparison uses the
native footprint inventory snapshot schema 12, 13, or 14 and binds each finding to
the netlist, board, snapshot, KiCad version, image, and probe digests. Missing,
stale, or unsupported evidence blocks coverage when the rule is enabled.

This is a reference-identity heuristic. It cannot determine the item's
electrical role, assembly state, or manufacturing intent. A project may decide
that one unmatched reference is an error and another is intentional; the
checker only supplies the review prompt.

## Require selected references to be fitted in the base assembly or a variant

`pcb.required_fitted_reference` checks a project-authored list of exact
references that must be fitted in the base assembly and any explicitly named
assembly variants. The map is a requirement; component similarity, a repeated
design pattern, or a matching DNP state does not create one. Variant names must
match project-declared KiCad variant names (case-insensitive).

```json
{
  "design_lint": {
    "pcb_required_fitted_reference_map": {
      "schema_version": "1",
      "basis": "Reviewed base-assembly requirements",
      "requirements": [
        {
          "reference": "U1",
          "footprint": "Package_QFP:TQFP-48",
          "basis": "Required interface controller",
          "expected_side": "F.Cu"
        }
      ],
      "variants": [
        {
          "variant": "Assembly A",
          "requirements": [
            {
              "reference": "U1",
              "footprint": "Package_QFP:TQFP-48",
              "basis": "Required in this assembly"
            }
          ]
        }
      ]
    }
  }
}
```

For every listed reference, the checker requires a non-DNP source schematic
component and a non-DNP native PCB footprint with the exact footprint ID. A
map entry may also require exact symbol and PART_ID identity. This catches a
required part omitted from both sources or marked DNP in both, while the
schematic-to-PCB DNP consistency check correctly sees no disagreement. Variant
entries use the same-name source-bound schematic netlist and native all/fitted
board exports; the source-bound PCB snapshot supplies footprint identity.
Missing or incomplete exports for a required variant block coverage.

An entry may include a `placement_anchor` with a named footprint reference
and inclusive `minimum_distance_um` and `maximum_distance_um` bounds.
Distances use native footprint centers on the same physical board. The anchor
must exist in the board snapshot. Optional `expected_footprint` and
`expected_side` require the anchor's native identity and copper side to match.
Set `require_fitted` to reject a board anchor marked DNP. It defaults to
false for board-only features. The map rejects disjoint distance ranges for
the same physical pair across assemblies, including reversed pairs.
An optional `placement_triangle` names two additional physical footprint
references and a positive `minimum_twice_area_um2`. Together with the entry's
reference, their native centers must form a triangle with at least that doubled
area on the same copper side. Missing anchors, mixed sides, and insufficient
area are reported separately. The integer cross product makes the boundary
inclusive. Anchor population and identity can be required through separate
fitted-reference entries. This does not establish fiducial suitability.
An entry may include `expected_position_nm` as a board-frame X/Y center.
An optional `position_tolerance_um` allows an inclusive Euclidean distance
from that center. Without a tolerance the center must match exactly.
Named variants use the same physical board placement. The map rejects
disjoint position or orientation tolerances and conflicting side or footprint
requirements for the same reference across assemblies. Angle and position
ranges are checked jointly. Position feasibility is continuous and does not
prove that an integer-nanometer placement exists.
An entry may include `expected_orientation_microdegrees` in the native KiCad
placement frame from 0 through less than 360 million. An optional
`orientation_tolerance_microdegrees` permits an inclusive shortest angular
distance up to 180 million. Without a tolerance the angle must match exactly.
The same base placement is used for named variants. These angles follow
KiCad's native footprint orientation convention, including for back-side parts.
An entry may include `expected_side` as exactly `F.Cu` or `B.Cu`. The check
compares it with the native footprint placement side and reports a mismatch
alongside the other exact identity differences. This can preserve a project's
reviewed placement for fiducials or other fitted parts. It does not infer how
many fiducials a board needs: projects author the references and sides they
require. Named-variant side checks use the captured base-board placement because
these assembly variants describe population on the same physical board.

A configured map activates the rule in `block` mode by default. A project can
select `review` or `off` with the normal rule override; an explicitly enabled
rule without a map blocks coverage. Findings bind the canonical requirement
map, netlist, board, native snapshot, KiCad version, image, and probe. Variant
findings also include the exact variant project, schematic, board, probe, and
all/fitted export digests. The rule does not validate requirements against an
external BOM or approval record, infer variants omitted from the map, or
establish physical population. Exact ignores follow the standard fingerprint
lifecycle.

## Review schematic and PCB component-value differences

`pcb.schematic_pcb_value_mismatch` compares the schematic netlist value with
the native PCB footprint value for each case-insensitive reference that has a
schematic footprint assignment and is fitted in both sources. It also compares
each named variant's schematic netlist with the PCB position export for the
same exact variant name. Each comparison trims surrounding whitespace and then
compares case-sensitive text exactly. A difference is a review prompt, since a
board may intentionally show a shorter label or another approved value string.

This check defaults to `review`; project policy can select `block`, `off`, or
an exact fingerprint ignore. It requires source-bound footprint value fields
from PCB snapshot schema 13 or later. Schema 12 remains usable for footprint
placement, identity, and population checks, while value coverage stays blocked
until a schema 13-or-later capture is available. Findings bind the netlist,
board, snapshot,
KiCad version, image, and probe digests.

The comparison excludes DNP components, references missing from either paired
export, components without a schematic footprint assignment, population
mismatches, and board-only footprints. Variant comparisons require complete,
source-bound same-name schematic netlist and PCB position exports; an absent or
incomplete variant export blocks value coverage. Findings bind the variant
project, schematic, board, probe, command, and export digests. No default
variant is substituted for a named variant. This compares CAD text only; it
does not identify a part, establish electrical equivalence, or determine
assembly intent. Synthetic regressions cover a variant mismatch, matching
control, DNP control, incomplete export, and source evidence localization. Base
value comparisons are supported by the exact-version native lanes on KiCad
10.0.0 and 10.0.5. Named-variant value comparison is supported on KiCad
10.0.5, with a fixed, digest-pinned synthetic value fault and matching control.
KiCad 10.0.0 does not preserve the variant value in its PCB position export,
so named-variant value coverage blocks there instead of treating the base value
as a match.

## Review mapped PCB keepout intent

Use `design_lint.pcb_keepout_map` when an independently reviewed requirement
identifies a named copper keepout whose exact shape, copper layers, and
restrictions must remain stable. The signature is SHA-256 over the canonical
native polygon outlines and holes in nanometers. The example is synthetic and
its digest is only a valid-format placeholder; do not copy it as a design
requirement.

```json
{
  "design_lint": {
    "pcb_keepout_map": {
      "schema_version": "1",
      "basis": "Synthetic approved module keepout drawing, revision 1",
      "requirements": [
        {
          "id": "synthetic-module-keepout",
          "basis": "Synthetic keepout drawing and layer note",
          "name": "ANTENNA_NO_COPPER",
          "geometry_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
          "layers": ["F.Cu", "B.Cu"],
          "forbids_tracks": true,
          "forbids_vias": true,
          "forbids_pads": true,
          "forbids_zone_fills": true,
          "forbids_footprints": false
        }
      ]
    },
    "rules": [
      {
        "rule_id": "pcb.keepout_intent_coverage",
        "mode": "review",
        "reason": "Review the native keepout against the approved source geometry"
      }
    ]
  }
}
```

The checker requires exactly one native rule area with the mapped name, exact
geometry digest, exact copper-layer set, and exact track, via, pad, zone-fill,
and footprint restrictions. A missing or duplicate name, changed geometry,
changed layer, changed restriction, or native snapshot older than schema 11 is
incomplete. Snapshot schema 12 and later retain that keepout evidence and add
source-bound footprint placement identity, origin, orientation, and board side.
Snapshot schema 13 adds the native footprint value; schemas 14 and 15 retain
that evidence. The project
owner must author the digest, layers, flags, and basis
from an independent approved source; do not generate the requirement by
accepting whatever shape happens to be on the board.

The default is `review`; project policy can choose `block`, `off`, or an exact
fingerprint ignore. With no map, coverage is `NOT_REQUESTED`. This is a
regression check for the authored KiCad rule area only. It does not establish
that the chosen region is large enough or in the correct location for an
antenna, RF module, connector, or other engineering requirement, and it does
not prove fabricated copper or physical assembly matches the board source.

## Review mapped RF module antenna coverage

Use design_lint.pcb_rf_module_antenna_map when an independently reviewed
requirement identifies an RF module, its fitted disposition, feed pin/net, and
an onboard antenna keepout drawn in footprint-local coordinates. This check
binds the map to the exact schematic symbol, footprint, optional PART_ID,
native schematic net assignment, fitted/DNP state, and native PCB footprint
placement. For an onboard antenna it transforms each local outline and hole
through the observed placement position, orientation, and front/back side, then
compares the result with exactly one named native rule area. The synthetic
example below is not a design requirement.

```json
{
      "design_lint": {
        "pcb_rf_module_antenna_map": {
          "schema_version": "1",
          "basis": "Synthetic approved module drawing, revision 1",
          "requirements": [
            {
              "id": "radio-module",
              "basis": "Synthetic module pinout and antenna drawing",
              "reference": "U1",
              "expected_symbol": "RF_Module:Radio",
              "expected_footprint": "RF_Module:Radio_Module",
              "expected_part_id": "RADIO-1",
              "disposition": "onboard_antenna",
              "rf_feed_pad": "U1.1",
              "rf_feed_net": "RF_IN",
              "keepout": {
                "name": "radio-antenna-clearance",
                "local_polygons": [
                  {
                    "outline_nm": [
                      [0, 0],
                      [1000000, 0],
                      [1000000, 500000],
                      [0, 500000]
                    ],
                    "holes_nm": []
                  }
                ],
                "layers": ["F.Cu", "B.Cu"],
                "forbids_tracks": true,
                "forbids_vias": true,
                "forbids_pads": true,
                "forbids_zone_fills": true,
                "forbids_footprints": false
              }
            }
          ]
        },
        "rules": [
          {
            "rule_id": "pcb.rf_module_antenna_keepout_coverage",
            "mode": "review",
            "reason": "Review the mapped module and transformed antenna keepout"
          }
        ]
      }
}
```

Use the external_antenna disposition when the reviewed module uses an external
antenna: the feed pin/net remain required, and the onboard keepout is omitted.
Use dnp only when both schematic and PCB evidence identify the mapped module
as unpopulated; a DNP requirement cannot name a fitted feed or keepout. These
dispositions are explicit project decisions, not name-based guesses.

The map is opt-in and defaults to review; project policy can select block, off,
or an exact fingerprint ignore. An absent map is NOT_REQUESTED.
Placement-relative coverage requires source-bound native PCB snapshot schema
12, including explicit footprint identity, fitted state, origin, orientation,
and board side. Missing, duplicate, mismatched, or unsupported evidence remains
incomplete. The check verifies agreement with the authored requirement; it
cannot validate the vendor drawing interpretation, antenna performance,
fabricated copper, or physical assembly. Keep vendor documents and project
expectations in the project repository; the shared tooling retains only
synthetic fixtures.

## Review mapped PCB decoupling placement

An optional `max_return_pad_distance_um` limits the Euclidean distance between
the mapped IC and capacitor return-pad centers. The same selected capacitor
must satisfy the supply, return-pad and configured return-via limits. This
screen does not measure routed loop length or inductance.
An optional `max_combined_pad_distance_um` limits the sum of the supply and
return center distances for the same candidate. The inclusive comparison uses
integer squared distances. It remains a placement screen.
Set `pad_distance_mode` to `farthest` to screen the maximum distance across
physical centers sharing each mapped pin number. The default `nearest` uses
the closest pair. The combined screen sums the selected supply and return
measurements for each capacitor.
Set `pad_distance_mode` to `single` to require exactly one distinct native
center for each mapped pad number. Missing or ambiguous centers leave the
candidate incomplete. Coincident physical pads share one recorded center.
The native snapshot groups physical pads by reference and number. Its copper
membership is the union for that number, so `nearest` and `farthest` cannot
prove that every physical pad is connected. Even `single` cannot distinguish
coincident pads. Review individual pad copper and native DRC where that matters.
Return-via distance requires one physical return pad, because grouped native
via membership cannot identify which stacked pad connects to the via.

Add exact component pad numbers, footprints, nets, and any reviewed distance
limits to the project's `design_lint` policy. This example uses synthetic
identities and test-only limits; choose project values from an independently
reviewed design requirement.
Shared capacitors may serve multiple mapped IC pins when their footprint and
pad-net assignments agree. Conflicting assignments and using a mapped IC as a
capacitor are rejected during policy validation.

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "pcb.decoupling_proximity",
        "mode": "review",
        "reason": "Review the mapped bypass network against the device layout guidance"
      }
    ],
    "pcb_decoupling_map": {
      "schema_version": "1",
      "basis": "Synthetic reviewed IC pin map and local bypass requirement",
      "requirements": [
        {
          "id": "synthetic-core-rail",
          "basis": "Synthetic datasheet and placement requirement",
          "ic_reference": "U1",
          "ic_footprint": "Synthetic:IC_QFN",
          "supply_pad": "U1.1",
          "return_pad": "U1.2",
          "supply_net": "VDD",
          "return_net": "GND",
          "selection": "any",
          "max_distance_um": 1000,
          "max_return_via_distance_um": 1000,
          "capacitors": [
            {
              "reference": "C1",
              "footprint": "Synthetic:Cap_0603",
              "supply_pad": "C1.1",
              "return_pad": "C1.2"
            },
            {
              "reference": "C2",
              "footprint": "Synthetic:Cap_0603",
              "supply_pad": "C2.1",
              "return_pad": "C2.2"
            }
          ]
        }
      ]
    }
  }
}
```

The distance is Euclidean center-to-center from the IC supply pad to each
capacitor supply pad, using native KiCad board coordinates transformed through
the placed footprint rotation. The exact comparison uses integer squared
nanometers and includes the configured boundary. `selection: any` accepts one
eligible mapped capacitor within the limit; `selection: all` requires every
mapped candidate to meet it. An eligible candidate must match both expected
nets and footprints, be fitted, and share the native copper connectivity of
the mapped IC supply and return pins. If no distance limit is authored, the
report keeps measured distances and emits a `REVIEW` finding.
Set `require_same_side` on a PCB decoupling requirement to require the
capacitor and IC on the same native copper side. Matching fitted footprint
placements are required. Missing placement evidence or opposite sides leave
the candidate ineligible. This option defaults to false and does not establish
loop inductance or electrical performance. The retained candidate records the
observed IC and capacitor sides for this comparison.
Set `require_return_via_mounting_side` with `max_return_via_distance_um` to
restrict the measured return vias to native-connected vias whose endpoint layers
include the capacitor's mounting side. Kind and span filters still apply.
Missing matching footprint placement or a via that only spans internal layers
cannot satisfy this requirement. The default is false. This checks layer access
and center distance, and leaves routed loop quality for review.
Set `require_direct_return_via_track` with a maximum via distance to require
one native track with the capacitor return pad and eligible via at opposite
endpoints. The retained track UUID identifies the contact. Interior contacts,
zone-only paths and multi-track paths do not satisfy this screen. It defaults
to false and does not measure routed inductance.
Set `max_direct_return_via_track_length_um` to bound the native track length
when direct-track screening is enabled. Segment length uses an exact squared
comparison and arcs use the native reported length. The bound is inclusive.
When mounting-side screening is also enabled, the direct track must lie on
the capacitor's mounting copper layer. Its layer is retained in the report.
Set `min_direct_return_via_track_width_um` to require a minimum native track
width. The report retains the width and validates the inclusive bound.

Native snapshots with unrefilled zones cannot establish decoupling connectivity.
Use `selection: minimum` with `minimum_capacitors` to require a specified number
of acceptable alternatives. Selection is ordered by supply distance, then
reference. Each selected capacitor must satisfy every configured limit.
For `selection: all`, `min_distinct_bank_return_vias` can require a minimum
number of distinct connected via centers across the whole bank. It requires
`max_return_via_distance_um`; a via shared by multiple capacitors or multiple
via records at the same center count once.
An optional `min_bank_return_via_spacing_um` screens the distance between
every pair of distinct selected bank via centers. It requires the distinct
bank minimum and does not assess manufacturing clearances.

When `max_return_via_distance_um` is configured, the same capacitor must also
have a via in its native-connected return-pad component within that limit. The
measurement uses the return pad center and the nearest connected via center;
a physically close via on another net or outside that copper component does
not count. Omitting the field does not require a via. A board that connects a
return pad directly to a plane may be valid without one.
Optionally set `min_return_vias_within_distance` to require that many distinct
native-connected vias within the same distance limit. This counts via identities
in the grouped pad copper component and does not establish via current capacity.
Set `return_via_kinds` to a nonempty list of `through`, `blind`, `buried`, or
`micro` to restrict the nearest-via and nearby-count checks to those kinds.
The total connected-via count remains unfiltered.
Set `return_via_spans` to distinct layer pairs such as `[["F.Cu", "In1.Cu"]]`
to restrict the same checks by native via endpoints. Layer order is ignored.
This compares endpoints and does not establish that an intermediate plane is connected.

The report names the board and native snapshot hashes, probe hash, exact KiCad
version and image, the connected via identity/count, and both measured
candidate distances. The snapshot is
retained under ignored `build/design-lint/pcb-decoupling-*`. The probe requires
KiCad 10 native `pcbnew` evidence; the synthetic native regression has passed
against the pinned KiCad 10.0.0 and 10.0.5 images. A project can set the rule to
`block` or `off`, or record an exact fingerprint ignore.

This check does not infer decoupling roles. Distance alone does not model the
supply/return loop, plane reference, trace inductance, capacitor value or bias
derating, resonance, transient response, or manufacturing quality. A passing
project threshold is a placement screen, not electrical approval.

## Review a mapped PCB protection-entry path

Use `pcb.protection_entry_path` only after the project has reviewed the
connector pinout and the protection-device pin map. Name the exact board pads,
their expected nets and footprints, and the limits justified by the design.
This rule does not guess that a `GND`-looking net is the intended reference.

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "pcb.protection_entry_path",
        "mode": "review",
        "reason": "Review the authored connector-entry and TVS-reference layout screen"
      }
    ],
    "pcb_protection_path_map": {
      "schema_version": "1",
      "basis": "Synthetic reviewed external-interface pad map",
      "requirements": [
        {
          "id": "synthetic-usb-d-plus-protection",
          "connector_reference": "J1",
          "connector_footprint": "Synthetic:Conn2",
          "connector_signal_pad": "J1.1",
          "protection_reference": "D1",
          "protection_footprint": "Synthetic:TVS",
          "protection_signal_pad": "D1.1",
          "protection_reference_pad": "D1.2",
          "signal_net": "USB_D_P",
          "reference_net": "ESD_RETURN",
          "max_entry_distance_um": 500,
          "minimum_reference_vias": 2,
          "reference_via_radius_um": 3000
        }
      ]
    }
  }
}
```

`max_entry_distance_um` measures Euclidean distance between the connector
signal-pad center and the protector signal-pad center. The optional via fields
count only vias in the mapped reference pad's native copper component and
within its authored radius; configure both fields together. At least one
distance or via-count limit is required. Thresholds are project choices, not
tool defaults.
Optionally set `reference_via_layer` to a canonical copper layer such as
`B.Cu`. Only connected vias spanning that layer count. This requires schema 18
layer-width evidence and the layer in the native board stack. A via spanning
the layer does not prove connection to a particular reference plane.
Set `require_distinct_via_centers` to count coincident via records once.
Distinct centers do not establish independent current paths.

The report binds the board, native PCB snapshot, probe, exact KiCad version and
image, and netlist digest. Missing or mismatched pads, footprints, nets,
population, native connectivity, geometry, or configured via evidence leave
coverage incomplete. Findings default to `review`; projects may set `block` or
`off`, or record a reasoned exact ignore.

This is a geometric and connectivity screen. Straight-line distance does not
measure routed trace length, current direction, entry order, parasitic
inductance, or transient response. A nearby disconnected via does not count,
but a passing count does not prove a low-inductance path. The check does not
assess clamp suitability, pulse ratings, protection effectiveness, electrical
approval, or manufacturing readiness.

## Opt in to schematic geometry localization

Add any geometry rule entries to the project's `design_lint.rules` list.
Each heuristic has independent project policy and fingerprinted ignores:

```json
{
  "rule_id": "schematic.wire_end_on_pin_line",
  "mode": "review",
  "reason": "Review native-unconnected pins with a wire endpoint along the pin segment"
}
```

```json
{
  "rule_id": "schematic.pin_tip_on_wire_interior",
  "mode": "review",
  "reason": "Review native-unconnected pin tips crossed by a wire segment"
}
```

```json
{
  "rule_id": "schematic.wire_endpoint_near_pin_tip",
  "mode": "review",
  "reason": "Review wire endpoints narrowly missing native-unconnected pin tips"
}
```

```json
{
  "rule_id": "schematic.label_near_wire_endpoint",
  "mode": "review",
  "reason": "Review label anchors placed close to wire endpoints"
}
```

```json
{
  "rule_id": "schematic.unmarked_wire_crossing",
  "mode": "review",
  "reason": "Review orthogonal wire crossings for intended connectivity"
}
```

```json
{
  "rule_id": "schematic.unmarked_t_junction",
  "mode": "review",
  "reason": "Review endpoint-to-interior contacts for missing junction markers"
}
```

```json
{
  "rule_id": "schematic.coincident_text_anchors",
  "mode": "review",
  "reason": "Review free-text objects that share an insertion anchor"
}
```

```json
{
  "rule_id": "schematic.free_text_overlap",
  "mode": "review",
  "reason": "Review distinct free-text objects with overlapping glyph envelopes"
}
```

```json
{
  "rule_id": "schematic.free_text_over_wire",
  "mode": "review",
  "reason": "Review wire centerlines crossing free-text envelopes"
}
```

```json
{
  "rule_id": "schematic.free_text_over_symbol_body",
  "mode": "review",
  "reason": "Review free-text annotations overlapping symbol-body graphics"
}
```

```json
{
  "rule_id": "schematic.wire_through_symbol_body",
  "mode": "review",
  "reason": "Review wire centerlines that overlap symbol-body graphics"
}
```

These rules currently support project-local KiCad `10.0.5` and `10.0.6`
schematic trees in file format `20231120`, embedded single-unit and
single-conversion symbols,
orthogonal rotations, and x/y mirrors. Every reachable child schematic must
remain inside the project source directory and match the native snapshot's
source hashes. Reused child files are scanned once per sheet instance using
the exact KiCad project and hierarchy path to resolve component references.
Symbol-body geometry supports rectangles, polylines, Bezier curves, circles,
and non-degenerate three-point arcs. The arc bounds derive from its start,
midpoint, and endpoint; only cardinal extrema on the selected sweep enter the
envelope. Collinear or degenerate point triples leave body-dependent rules
partial.
The native acceptance lane runs the full geometry suite on both exact,
digest-pinned versions. The text-metric resource records its KiCad 10.0.6
calibration source; its SVG comparisons also pass on 10.0.5. Other KiCad
versions remain unsupported until they are added to this version matrix.
The pin geometry rules examine only pins marked unconnected by the matching
source-bound native netlist. Label
localization also uses supported parsed pin tips to exclude labels attached at
pin anchors; unsupported symbol geometry makes dependent pin-localization
rules partial. A
wire_end_on_pin_line candidate
means a wire endpoint lies along the transformed pin segment but away from its
tip. A pin_tip_on_wire_interior candidate means the native netlist marks a pin
unconnected while its transformed tip lies in the strict interior of a wire
segment. A label-near-endpoint candidate means a local, global, or hierarchical
label anchor misses all wire segments and pin tips but lies within the fixed
1.27 mm search radius of one or more wire endpoints. The radius may include an
unrelated nearby endpoint, so inspect the native source and ERC result. Native
ERC already reports a dangling label in the validated fault; this rule improves
localization and is not an additional electrical oracle. A synthetic native
control shows KiCad connects the pin-interior case when a junction marker is
present. The analyzer does not add one automatically.
A wire_endpoint_near_pin_tip candidate means a wire endpoint is more than
0.001 mm and no more than 0.5 mm from a native-unconnected pin tip, excluding
explicit no-connect markers and endpoints already on the pin segment. Its
synthetic fault, threshold boundary, exclusions, project policy, and CLI/MCP
parity are covered. Exact-version native KiCad 10.0.6 netlist/ERC tests cover
this shape and its controls across all 12 supported rotation/mirror
combinations. ERC reports the open pin and dangling wire in the fault; the
geometry finding localizes the likely connection near miss. This is review
evidence, not a separate electrical oracle.

An `unmarked_wire_crossing` candidate records two or more wire UUIDs whose
orthogonal segment interiors meet without a junction marker. Explicit junctions
and endpoint/T contacts are excluded. An intentional unconnected crossing is
valid and produces the same candidate, so the rule stays off by default and
must be reviewed or exactly ignored according to project policy. It does not
infer connectivity from names or override the native netlist.
Graphical-only polylines, rectangles, and circles that cross a native wire are
not treated as wires or junctions. An exact KiCad 10.0.6 synthetic control
confirms these primitives render in SVG while the geometry findings, native
pin/net assignments, and ERC signatures match the schematic without them.

An `unmarked_t_junction` candidate records a wire endpoint that lies within
0.001 mm of another wire segment's strict interior without a junction marker.
The synthetic KiCad 10.0.6 fault leaves two resistor pins on separate nets and
reports an unconnected wire endpoint; adding the marker in the paired control
joins the pins on `/CONTROL_NET` and removes those ERC findings. This is a
useful source-localized review hint, but a T-shaped contact may be intentionally
separate. The rule is off by default, does not infer required connectivity, and
never inserts a junction.

A `coincident_text_anchors` candidate records two top-level free-text objects
whose source insertion anchors are within 0.001 mm. This is a graphical review
prompt only: it does not calculate rendered glyph bounds or prove visible text
overlap, and it treats different text alignments as the same anchor position.
The synthetic pair has identical KiCad ERC findings in the coincident and
separated controls. The rule is off by default and never moves or edits text.

A `free_text_overlap` candidate records two distinct top-level free-text objects
whose conservative glyph envelopes intersect by at least 0.05 mm² after a
0.08 mm per-edge guard. It uses 95 printable ASCII glyph advances plus U+00B0
degree, U+00B1 plus/minus, U+00B5 micro sign, U+00D7 multiplication sign,
U+03A9 ohm sign, and U+2014 em dash advances measured from the exact KiCad
10.0.6 SVG exporter. It supports standard-stroke horizontal text with explicit
positive font sizes. Other Unicode glyphs remain unsupported. Horizontal
placement may be centered by default, represented by an empty `(justify)`
field, or explicitly aligned left or right. Coincident anchors remain the
separate `coincident_text_anchors` rule. Native synthetic renders show the
tested fault's stroke paths intersect and the separated control's paths remain
at least 8.2247 mm apart; native ERC and netlist results are identical between
them. A left/right alignment fault and clear control confirm that the reported
envelope follows the insertion anchor and contains the native SVG strokes; they
also preserve native ERC and netlist results. The axis-aligned envelope can
still flag pairs whose individual strokes do not collide. Plain escaped
multiline text is supported. Its line
spacing is measured as 2.0446 mm at the 1.27 mm reference size from the exact
KiCad 10.0.6 SVG exporter, then scaled with font height; each line uses the
same bounded glyph metrics and the widest line sets the horizontal extent.
Native SVG controls verify the spacing and confirm the reported box contains
all rendered strokes. Vertical or mirrored justification, Unicode glyphs other
than the calibrated set, formatted text, custom faces, bold/italic/thick text,
and rotated text leave enabled text
rules that consume those bounds partial. A doubled backslash followed by
`n` remains literal text; a single KiCad `\\n` escape represents a line break.
Literal source newlines inside quoted S-expressions remain unsupported. The
eight unsupported typography variants have exact KiCad 10.0.6 controls with
unchanged native component identities, pin/net assignments, and ERC signatures.
The rule is off by default, supports project overrides and exact ignores, and
never edits the schematic.

A `free_text_over_wire` candidate records a top-level free-text object and a
native wire segment whose centerline clips the text envelope by at least
0.2 mm after a 0.12 mm edge guard. It shares the `free_text_overlap` font
metrics and therefore supports only standard-stroke horizontal text with the
calibrated glyph set (printable ASCII plus U+00B0, U+00B1, U+00B5, U+00D7,
U+03A9, and U+2014), centered/left/right alignment, and an explicit positive
font size. Other Unicode glyphs leave enabled geometry coverage partial.
Exact KiCad 10.0.6 SVG fault/control evidence confirms the tested wire crosses
the text stroke paths in the fault and remains clear in the control; native
ERC and netlist assignments do not change. Because the check intersects an
axis-aligned glyph envelope, it can still flag intentional note placement or
a gap between glyph strokes. It checks wire objects only, not buses, labels,
symbol fields, pin names or numbers, or symbol graphics. Unsupported text
forms make this rule's coverage partial when enabled. The rule is off by default, supports
project overrides and exact ignores, and never edits the schematic.

A `wire_through_symbol_body` candidate records an electrical wire centerline
inside a supported embedded symbol's axis-aligned body envelope. It supports
single-unit, single-conversion symbols with rectangle, polyline, Bezier,
circle, or non-degenerate three-point arc graphics, plus orthogonal rotations
and x/y mirrors. It reports only after the centerline stays 0.2 mm inside the
envelope and overlaps it for at least 0.3 mm. Envelopes around disjoint,
curved, or non-rectangular graphics can include empty space, so intentional
crossings can be candidates. Text graphics, collinear or degenerate arcs,
multi-unit symbols, and other unsupported primitives leave this rule's
coverage partial when enabled. The finding identifies the symbol, wire,
source hash, sheet instance, body box, and clipped segment; it does not
establish pin connectivity or intent. The synthetic KiCad 10.0.6 fault and
clear control retain identical net assignments and ERC signatures, so this
rule adds a localized drawing review prompt rather than electrical detection.
The arc fault/control pair is also registered in the exact-version native
suite, which checks native SVG rendering and unchanged netlist/ERC evidence.
It is off by default, supports project review, block, off, and exact ignores,
and never changes the schematic.

A `free_text_over_symbol_body` candidate records a top-level, supported
free-text glyph envelope overlapping a supported symbol-body envelope. It
uses the standard-stroke font metrics described above, a 0.1 mm text-edge
guard, a 0.15 mm symbol-body guard, and a 0.1 mm² minimum overlap. Both bounds
are axis-aligned, so spaces between glyph strokes or disjoint symbol graphics
can still produce a candidate. The synthetic KiCad 10.0.6 fault places a note
over a resistor body; the control moves the same note clear. Native SVG shows
the fault's text strokes inside the body region and the control's outside it;
native net assignments and ERC signatures are unchanged. This is drawing
review evidence only. Labels, symbol fields, pin names, and unsupported text
styles are outside this rule or leave its coverage partial when enabled. It is off by
default, supports project review, block, off, and exact ignores, and never
changes schematic geometry.

The report's `schematic_geometry` section binds coverage to the root schematic
path and SHA-256, a canonical source-tree SHA-256 over unique repository-relative
source paths and their hashes, each sheet-instance path and source hash, the
native netlist SHA-256, and the selected KiCad version.
`rule_modes` records each geometry rule's project disposition; `mode`
summarizes the strictest enabled mode. `rule_coverage` reports each rule as
`DISABLED`, `COMPLETE`, `PARTIAL`, or `UNSUPPORTED`, and `unsupported_by_rule`
lists the limitations attached to affected rules. Overall geometry status
aggregates only enabled rules, so an unsupported text shape does not reduce the
coverage of an unrelated enabled wire check.
`NOT_REQUESTED` means the project has no geometry-rule entries; `DISABLED`
means it configured geometry rules but none are enabled. `COMPLETE`,
`PARTIAL`, and `UNSUPPORTED` describe bounded parser coverage, while
`BLOCKED` means source-bound evidence could not be trusted. Partial or
unsupported coverage for an enabled rule leaves the lint report in `REVIEW`,
with limitations listed under the affected rule. Missing child sources or
invalid path mappings block the scan; missing or ambiguous project-instance
reference mappings make dependent rules partial.
The rules never change schematic connectivity or replace ERC.

An exact KiCad 10.0.6 synthetic fault/control pair exercises repeated-sheet
coverage. The native netlist expands a shared child sheet into separate
instance references and open-pin nets in the fault, then assigns each instance
its own hierarchical net in the junction-marked control. Fault ERC reports
one `pin_not_connected` violation against the shared source pin. The recursive
scanner maps that source geometry to both instance references and emits two
separate findings. CLI and MCP parity tests check the tree hash, all three
source bindings, per-instance evidence, and distinct finding fingerprints. A
synthetic source-bound netlist parity case also checks that shared child pin
geometry produces separate `R1.2` and `R2.2` near-miss findings. The native
fault/control regression separately validates repeated-sheet netlist and ERC
behavior. The scan remains review-only; repeated drawings do not establish
whether the connections were intended.

Package acceptance runs the synthetic geometry suite against the digest-pinned
KiCad 10.0.6 image. The container has networking disabled and writes only to
an ignored temporary fixture directory. These eleven rules remain off by
default; native regressions guard their supported behavior without enabling
them for project reports.

## Require an I2C pull-up range

When a reviewed design requirement calls for board-local discrete pull-ups,
record the expected signal nets, rail, and nominal parallel-resistance range
in the project-owned `tests/electrical.json` contract:

```json
{
  "i2c_pullups": {
    "mode": "required",
    "basis": "Synthetic reviewed bus requirement",
    "buses": [
      {
        "id": "service",
        "basis": "Approved synthetic connector and controller pinout",
        "sda": {
          "net": "I2C_SDA",
          "rail": "+3V3",
          "minimum_ohms": 2200,
          "maximum_ohms": 10000
        },
        "scl": {
          "net": "I2C_SCL",
          "rail": "+3V3",
          "minimum_ohms": 2200,
          "maximum_ohms": 10000
        }
      }
    ],
    "arrays": [
      {
        "reference": "RN1",
        "expected_symbol": "Synthetic:ResistorArray",
        "expected_footprint": "Synthetic:RA4",
        "expected_value": "4x4.7k",
        "expected_part_id": "SYNTHETIC-ARRAY-47K",
        "basis": "Synthetic reviewed datasheet and pin map",
        "channels": [
          {
            "id": "sda",
            "signal_pin": "RN1.1",
            "rail_pin": "RN1.2",
            "signal_net": "I2C_SDA",
            "rail_net": "+3V3",
            "resistance_ohms": 4700,
            "basis": "Synthetic channel one pin pair"
          },
          {
            "id": "scl",
            "signal_pin": "RN1.3",
            "rail_pin": "RN1.4",
            "signal_net": "I2C_SCL",
            "rail_net": "+3V3",
            "resistance_ohms": 4700,
            "basis": "Synthetic channel two pin pair"
          }
        ],
        "unmapped_pin_reasons": {}
      }
    ]
  }
}
```

To check whether a pull-up rail can exceed a connected device pin's reviewed
voltage limit, add `voltage_compatibility` to the SDA or SCL line. The rail
ceiling must include the project's supply tolerance; each input entry names
the exact native pin, symbol, footprint, limit kind, maximum bus voltage, and
its source basis:

```json
"voltage_compatibility": {
  "input_scope_basis": "Synthetic review of all local controller bus endpoints",
  "maximum_rail_voltage_v": 3.45,
  "rail_basis": "Synthetic +3V3 guaranteed maximum including tolerance",
  "input_limits": [
    {
      "pin": "U1.1",
      "expected_symbol": "Synthetic:I2cTarget",
      "expected_footprint": "Synthetic:SOIC8",
      "limit_kind": "absolute_maximum",
      "maximum_bus_voltage_v": 3.6,
      "limit_basis": "Synthetic target datasheet maximum input rating"
    }
  ]
}
```

The check passes at equality and fails when the authored rail ceiling exceeds
any mapped input limit. It also verifies each mapped pin's native symbol,
footprint, pin inventory, population state, and exact line-net assignment.
The project-authored `input_scope_basis` records how reviewers established the
complete local input list; the tool cannot discover an omitted bus endpoint.
These values and source notes are project-authored and source-bound, not
independently verified by tooling. `operating` and `absolute_maximum` identify
which kind of limit the project selected; this check does not establish logic
high margin, transient immunity, bus rise time, capacitance, or sink-current
margin. An absent voltage map means the contract makes no voltage-compatibility
claim.

An optional `electrical_window` on either line derives the lower resistance
bound from the project-reviewed maximum pull-up voltage, maximum low-level
voltage, and weakest-device minimum sink current. It derives the upper bound
from the reviewed maximum bus capacitance and rise-time limit using the
idealized 30%-to-70% relation `tr = 0.8473 × Rp × Cb`:

```json
"electrical_window": {
  "maximum_pullup_voltage_v": 3.45,
  "pullup_voltage_basis": "Synthetic rail maximum including tolerance",
  "maximum_low_level_voltage_v": 0.4,
  "low_level_voltage_basis": "Synthetic weakest-device VOL limit",
  "minimum_sink_current_ma": 3.0,
  "sink_current_basis": "Synthetic weakest-device guaranteed sink current",
  "maximum_bus_capacitance_pf": 100.0,
  "bus_capacitance_basis": "Synthetic total local and cable capacitance bound",
  "maximum_rise_time_ns": 300.0,
  "rise_time_basis": "Synthetic interface timing requirement",
  "maximum_per_resistor_tolerance_percent": 5.0,
  "resistor_tolerance_basis": "Synthetic worst-case datasheet tolerance for every pull-up element"
}
```

The authored `minimum_ohms` and `maximum_ohms` are checked against those
derived bounds. Equality passes. When both optional global tolerance fields
are present, the check applies the per-resistor bound to the nominal equivalent
range, then verifies that its worst-case minimum and maximum remain inside the
derived physical window. For more precise source coverage, use
`resistor_tolerances` instead of the global percentage and basis:

```json
"resistor_tolerances": [
  {
    "element_id": "R10",
    "maximum_tolerance_percent": 1.0,
    "basis": "Synthetic R10 manufacturer tolerance specification"
  },
  {
    "element_id": "RN1.sda",
    "maximum_tolerance_percent": 5.0,
    "basis": "Synthetic resistor-array SDA channel tolerance specification"
  }
]
```

Use a discrete resistor's exact reference or a mapped array channel ID formed
as `ARRAY_REFERENCE.CHANNEL_ID`. Scoped IDs must exactly match every mapped
pull-up element on that line; omitted or stale entries fail the scope check
and keep the `bus.i2c_missing_pullup` prompt open. The largest scoped
percentage is applied conservatively to the full nominal range. Global and
scoped tolerance modes cannot be combined. Omit both modes for the existing
nominal-only check. Neither mode verifies the cited datasheets or that their
contents support the authored bounds. Configured sink-current and rise-time
window checks must also pass before an authored requirement resolves the
heuristic prompt. The window values and source notes remain project inputs;
this is not a waveform simulation.

### Review I2C pull-up input-limit coverage

When a fitted discrete pull-up path or an exact mapped resistor-array channel
reaches a named positive rail, lint reviews whether the project has recorded
the rail ceiling and maximum bus voltage for every recognized fitted U/IC SDA
or SCL pin on that line. Add a
`voltage_compatibility` object to the corresponding `sda` or `scl` requirement;
it records an independently reviewed scope, rail basis, and exact pin limits.
The electrical contract checks the authored maximum rail voltage against those
pin limits. The lint rule only checks that the map covers recognized fitted
peers; it does not infer voltage values or compatibility from names.

The rule defaults to `review` and supports project `block`, `off`, and exact
fingerprint ignores. It recognizes conventional fitted resistor paths from
1 kΩ through 100 kΩ. A resistor array counts only when the project supplies an
exact channel map and native evidence matches its component identity, complete
pin inventory, fitted state, and signal/rail pin assignments; unmapped, stale,
miswired, and DNP channels are excluded. Active and internal pull-ups,
connectors, and off-board endpoints remain outside this coverage prompt. A
passing coverage result does not validate cited datasheets or establish PCB
continuity.

When an open finding has complete native pin inventory, one unambiguous
positive `power_in` rail, and explicit numeric voltage tokens in both the
endpoint supply and pull-up labels, the report also records those exact labels
if their nominal tokens differ. This is context for reviewing the authored
input limit; labels are not measured voltages and do not establish a mismatch,
unsafe condition, or need for level shifting.

An optional `capacitance_scope` inventories fitted C-prefixed components and
components with recognized capacitor-symbol identities whose native pin
assignments connect directly to the bus line. A contributor with another
reference prefix can be counted either through that symbol-based discovery or
by an explicit map when its symbol identity is opaque. Each listed contributor
binds the exact symbol, footprint, optional `PART_ID`, two-pin inventory,
signal and return pins/nets, and nominal capacitance range. It also records a
reviewed maximum effective capacitance for that component, which can include
tolerance and DC-bias derating. A separate residual bound covers bus loading
not represented by those local schematic capacitors. The sum of contributor
maxima and residual must not exceed
`maximum_bus_capacitance_pf`:

```json
"capacitance_scope": {
  "inventory_basis": "Synthetic inventory of fitted capacitors on SDA",
  "maximum_residual_capacitance_pf": 25.0,
  "residual_capacitance_basis": "Synthetic pin, route, and endpoint load bound",
  "contributors": [
    {
      "reference": "C10",
      "expected_symbol": "Device:C",
      "expected_footprint": "Synthetic:0603",
      "expected_part_id": "SYNTHETIC-C10",
      "signal_pin": "C10.1",
      "return_pin": "C10.2",
      "return_net": "GND",
      "minimum_nominal_capacitance_pf": 8.0,
      "maximum_nominal_capacitance_pf": 12.0,
      "nominal_capacitance_basis": "Synthetic component value review",
      "maximum_effective_capacitance_pf": 10.0,
      "effective_capacitance_basis": "Synthetic tolerance and DC-bias bound"
    }
  ]
}
```

Every fitted C-prefixed device and recognized capacitor-symbol component
attached to the line must be mapped. A non-C reference with an opaque symbol is
not discovered automatically; explicitly map it as a contributor or account
for its loading in the residual bound. Stale, missing, DNP, identity, pin,
net, or nominal-range mismatches fail the scope.
The residual must account for endpoint pin loads, board parasitics, and any
off-board loading included in the requirement. Configured sink-current,
rise-time, tolerance, and capacitance checks must all pass before an authored
requirement resolves the heuristic prompt. These maps and source notes remain
project inputs: the tool does not validate cited documents, derive
capacitance from PCB copper, or simulate a waveform. The authored
`maximum_low_level_voltage_v` and `minimum_sink_current_ma` must describe the
same guaranteed operating point for the weakest applicable bus device.
The model does not verify resistor tolerance sources, nonlinear/active
pull-ups, buffers, off-board loading beyond the authored capacitance, or
device-to-device dynamic behavior. The optional tolerance bound does not
account for temperature drift or aging unless the project includes those in
its authored bound. NXP [UM10204 §7.1](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)
derives the 0.8473 factor and pull-up sizing from rise time and bus capacitance;
TI [SLVA689](https://www.ti.com/lit/an/slva689/slva689.pdf) presents the
corresponding sink-current lower bound. Cite the actual part and interface
sources in the project contract rather than copying example values.

To require a conventional resistor chain, add an ordered `series_paths` entry.
List legs from the signal net toward the rail, with an exact identity, net
pair, and nominal range for each resistor:

```json
"series_paths": [
  {
    "id": "sda-chain",
    "basis": "Synthetic reviewed discrete pull-up chain",
    "signal_net": "I2C_SDA",
    "rail_net": "+3V3",
    "resistors": [
      {
        "reference": "R10",
        "expected_symbol": "Device:R",
        "expected_footprint": "Synthetic:R",
        "from_net": "I2C_SDA",
        "to_net": "I2C_SDA_CHAIN",
        "minimum_ohms": 900,
        "maximum_ohms": 1100
      },
      {
        "reference": "R11",
        "expected_symbol": "Device:R",
        "expected_footprint": "Synthetic:R",
        "from_net": "I2C_SDA_CHAIN",
        "to_net": "+3V3",
        "minimum_ohms": 3500,
        "maximum_ohms": 3900
      }
    ]
  }
]
```

The values above are examples, not recommended component values. Electrical
analysis checks the exact named nets against the current source-bound netlist,
combines direct conventional resistors, valid mapped series chains, and
explicitly mapped resistor-array channels in parallel, and fails a configured
line when its equivalent nominal resistance is missing or outside the
inclusive range. A series path must match the declared ordered net sequence;
each leg must match its component identity and resistance range, and every
native pin inventory must contain exactly two pins assigned to the expected
nets. Intermediate nets must contain only the two adjacent resistor pins.
For each array, the contract supplies exact reference, symbol, footprint,
value, channel pins, signal and rail nets, and nominal channel resistance. An
optional `expected_part_id` binds the map to the schematic's exact `PART_ID`
property; a mismatch or missing native `PART_ID` fails the array check. This
can catch a part substitution that keeps the same symbol, footprint, and value.
Every native array pin must appear in a channel map or have an explicit
`unmapped_pin_reasons` entry. The netlist can verify these identities and
assignments; it cannot establish the array's internal pin topology or channel
resistance. Those values must come from an independently reviewed datasheet
pin map. `expected_part_id` binds project identity but does not verify catalog
contents or cited datasheet claims. A direct pull-up to another recognized
positive rail also fails the check. DNP components do not satisfy a required
path or channel. The project contract must be reviewed independently; unless
an optional voltage map is provided, the rule does not determine rail voltage
or pin limits. It does not check bus capacitance, rise time, transient
behavior, sink-current margin, or suitability of an external/internal pull-up.

Set `i2c_pullups` to `{"mode":"not_applicable","reason":"..."}` when the
project has no board-local discrete pull-up requirement, including a reviewed
internal or off-board topology. Set it to `{"mode":"pending","reason":"..."}`
to keep the question visible and prevent the electrical lane from passing.
Older contracts without this section remain readable and make no I2C
pull-up-range claim. Direct paths, exact series paths, and mapped resistor
arrays are only evaluated when the contract declares them.

The deterministic I2C resistor-path checks also recognize an exact native
`Device:R` symbol under a non-R reference when KiCad exports the complete
two-pin inventory (`1` and `2`) and both pins have unique net assignments.
This covers library-identified generic resistors without guessing from a
component value or custom symbol name. Other resistor symbol IDs, custom
symbols, incomplete pin inventories, DNP parts, and ambiguous assignments are
not inferred; use an exact project-authored map when those parts are required.
See the [synthetic fixture README][i2c-device-r-fixture] for the source-bound
native checks and evidence boundary.

[i2c-device-r-fixture]: ../tests/fixtures/design_lint/i2c-device-r-symbol-native/README.md

When the review establishes an actual requirement, express it in the project's
`i2c_pullups`, `can_termination`, grounding, or `pin_connectivity` electrical
contract. Those stronger checks can verify specified bus topology or pin
relationships and can fail a regression even when names or heuristic patterns
change. See [connector pin review](CONNECTOR_PIN_REVIEW.md) and the
[design lint and heuristic backlog](DESIGN_LINT_BACKLOG.md) for planned
coverage, evidence requirements, and synthetic regression criteria.

## Require a CAN termination topology

When the approved bus topology identifies local terminations, record each
required CANH/CANL symbol pin, bus net, logical endpoint, and exact resistor
path in the project-owned `tests/electrical.json` contract:

```json
{
  "can_termination": {
    "mode": "required",
    "basis": "Synthetic reviewed bus topology",
    "buses": [
      {
        "id": "fieldbus",
        "basis": "Approved controller bus interface",
        "high_net": "CAN_H",
        "low_net": "CAN_L",
        "high_pins": ["U1.7"],
        "low_pins": ["U1.6"],
        "endpoints": [
          {
            "id": "local-a",
            "basis": "Local bus-end termination",
            "topology": "direct",
            "resistors": [
              {
                "reference": "R1",
                "first_net": "CAN_H",
                "second_net": "CAN_L",
                "minimum_ohms": 108,
                "maximum_ohms": 132
              }
            ]
          }
        ]
      }
    ]
  }
}
```

The values are examples, not universal CAN requirements. `high_pins` and
`low_pins` identify symbol pins that must map to the corresponding declared
nets; include the bus-facing pins the project wants checked. A second local
end can be added as another direct endpoint. A split endpoint requires two explicitly
mapped resistor legs from `high_net` and `low_net` to one declared
`midpoint_net`, each with its own inclusive resistance range. An `external`
endpoint is reported as `NOT_APPLICABLE` for schematic evidence; an optional
`expected_dnp_resistors` list checks named local options are present, DNP, and
assigned across the declared bus nets. It does not verify remote equipment. A
split endpoint may also declare an optional `midpoint_capacitor` with its exact
reference, symbol, footprint, midpoint and reference pins, reference net, and
inclusive nominal capacitance range. For example:

```json
"midpoint_capacitor": {
  "reference": "C1",
  "expected_symbol": "Device:C",
  "expected_footprint": "Capacitor_SMD:C_0603_1608Metric",
  "midpoint_pin": "C1.1",
  "reference_pin": "C1.2",
  "reference_net": "GND",
  "minimum_nominal_capacitance_pf": 90,
  "maximum_nominal_capacitance_pf": 110
}
```

This check is opt-in and exact: it requires a native pin inventory containing
only the two mapped pins and verifies their net assignments, component
identity, fitted state, and parsed nominal value. It does not infer that every
split termination needs a capacitor, or establish capacitor placement,
bias-voltage derating, impedance, or EMC performance.

An endpoint may describe a multi-channel resistor package with
`resistor_arrays`. Each array records its exact symbol, footprint, value text,
optional `PART_ID`, review basis, and a complete inventory of mapped channels
and explained unmapped pins. Every channel maps two exact component pins to two
distinct nets; shared pins are allowed only when all channels assign that pin
to the same net. Native evidence checks the package identity, fitted state,
full pin inventory, and pin-to-net mapping. KiCad's schematic netlist does not
measure an array channel's internal resistance, so the check reports no
measured total for an endpoint containing an array. The project owner must
review the component's internal resistance and part construction separately.
For example, one split endpoint can map two resistor channels as follows:

```json
"resistor_arrays": [
  {
    "reference": "RN1",
    "expected_symbol": "Vendor:RA4",
    "expected_footprint": "Package:RA4",
    "expected_value": "2x60R",
    "expected_part_id": "APPROVED-PART-ID",
    "basis": "Reviewed manufacturer pin map and part value",
    "channels": [
      {
        "id": "high-leg",
        "first_pin": "RN1.1",
        "second_pin": "RN1.2",
        "first_net": "CAN_H",
        "second_net": "CAN_TERM_MID"
      },
      {
        "id": "low-leg",
        "first_pin": "RN1.3",
        "second_pin": "RN1.4",
        "first_net": "CAN_L",
        "second_net": "CAN_TERM_MID"
      }
    ],
    "unmapped_pin_reasons": {}
  }
]
```

`expected_value` and `expected_part_id` are compared exactly with the exported
schematic properties; neither proves the internal resistor values.

The electrical lane compares these requirements with the current
source-bound native netlist and retained evidence replays the same checks.
Missing, DNP, wrong-value, misassigned, or unlisted direct termination parts
fail the authored requirement. The check cannot prove that named endpoints
are physically at opposite bus ends, evaluate cable impedance, or establish
the physical performance of a split midpoint capacitor. Keep ERC/DRC, physical placement review, and
off-board termination evidence separate. Older contracts without this section
make no CAN termination claim; `pending` keeps an unanswered topology visible.
Use `{"mode":"not_applicable","reason":"..."}` when the project has no
CAN interface requiring termination review. An external endpoint belongs in a
required bus declaration so its unverified evidence remains visible.
The separate `bus.can_missing_termination` lint heuristic still asks for
review when no direct resistor is visible. For an approved split or external
topology, record a reasoned project lint decision; the electrical contract
provides the source-bound regression comparison.

`bus.can_excess_termination` adds a complementary review prompt when more than
two fitted, direct 108 Ω–132 Ω resistors span one recognized CANH/CANL net
pair. Many CAN buses terminate only at their two physical ends, but the
schematic alone does not identify those ends. The rule therefore defaults to
`review`, supports project `block`, `off`, and exact-ignore policy, and does not
require exactly two local resistors. It counts only conventional resistor
references with unique native net assignments; arrays, switchable options,
split networks, off-board termination, tolerance, placement, and PCB copper
remain outside the check. Synthetic controls cover two fitted resistors, a DNP
third resistor, and out-of-window values. Dedicated tooling-owned native
schematics add a two-resistor control and three-resistor fault, exported with
the exact KiCad 10.0.0 and 10.0.5 toolchains. Catalog maturity remains
`synthetic_validated`; native export compatibility is recorded separately and
does not establish field value. See the [synthetic native fault/control fixture
record](../tests/fixtures/design_lint/can-excess-termination-native/README.md)
for source hashes and coverage boundaries.

## Require a USB-C port role and pin map

Add a reviewed `usb_c` section to project-owned `tests/electrical.json` when a
USB-C port needs a deterministic schematic regression check. Each port declares
its role, connector CC pins/nets, resistor Rp/Rd ranges or exact controller pin
mapping, VBUS pin-to-net assignments on the connector and board sides, ground
pins, an explicit VBUS capacitance disposition, and whether exact protection
components are required, pending, or not applicable. The example's capacitance
range is synthetic and is not a USB-C default; each project must cite its own
approved source for an applicable limit. For example, a source port with
discrete Rp resistors can declare:

```json
{
  "usb_c": {
    "mode": "required",
    "basis": "Reviewed source port pinout and CC requirements",
    "ports": [
      {
        "id": "host-port",
        "basis": "Approved synthetic receptacle role",
        "connector": "J1",
        "role": "source",
        "cc1": {
          "connector_pin": "J1.4",
          "net": "CC1",
          "attachment": {
            "kind": "resistor",
            "behavior": "rp",
            "reference": "R1",
            "rail_net": "+5V",
            "minimum_ohms": 50000,
            "maximum_ohms": 60000
          }
        },
        "cc2": {
          "connector_pin": "J1.5",
          "net": "CC2",
          "attachment": {
            "kind": "resistor",
            "behavior": "rp",
            "reference": "R2",
            "rail_net": "+5V",
            "minimum_ohms": 50000,
            "maximum_ohms": 60000
          }
        },
        "vbus_net": "VBUS_PORT",
        "vbus_pins": [
          {"pin": "J1.1", "net": "VBUS_PORT"},
          {"pin": "U1.1", "net": "VBUS_SYSTEM"}
        ],
        "ground_net": "GND",
        "ground_pins": ["J1.2", "J1.3", "U1.5"],
        "vbus_capacitance": {
          "mode": "required",
          "basis": "Synthetic reviewed port-side capacitance requirement",
          "minimum_nf": 4500,
          "maximum_nf": 5000,
          "capacitors": [
            {
              "reference": "C1",
              "symbol": "Device:C",
              "footprint": "Capacitor_SMD:C_0603_1608Metric",
              "pins": [
                {"pin": "C1.1", "net": "VBUS_PORT"},
                {"pin": "C1.2", "net": "GND"}
              ]
            }
          ]
        },
        "source_rail": "+5V",
        "protection": {
          "mode": "not_applicable",
          "reason": "Protection is covered by a separately reviewed module."
        }
      }
    ]
  }
}
```

The values and topology are examples, not universal USB-C requirements. The
check compares exact pin assignments, fitted resistor references and nominal
ranges, controller/protection identity, footprints, declared protection
pin nets, and the required nominal VBUS capacitance inventory with the current
source-bound native netlist. The capacitance check sums explicitly mapped
fitted capacitor nominal values, verifies each symbol, footprint, pin inventory
and pin-to-net assignment, and rejects additional fitted capacitor candidates
touching the port-side VBUS net. It compares the sum to the project's inclusive
minimum and maximum; the tooling supplies no universal threshold. A controller
mapping proves only the symbol/footprint identity and that its named pins map
to CC1 and CC2; it does not inspect firmware, straps, registers, or internal
Rp/Rd behavior. VBUS entries verify the named pins' net assignments separately on
each side; they do not prove continuity through a fuse, switch, connector
contact, or board copper. Current capacity, orientation behavior, PD
negotiation, remote equipment, protection performance, and compliance remain
outside this check. Debug-accessory role is explicitly unsupported and returns
`NOT_RUN`, so it cannot produce a passing electrical lane.

For a controller with a reviewed static mode strap, record the exact pin
relationship in the electrical contract's `pin_connectivity` section. That
shared check can detect a changed or stale schematic pin assignment without
adding controller-specific mode assumptions to the USB-C rule. It verifies the
authored pin/net relationship; the project's cited controller documentation
still determines what that electrical state means.

When the reviewed design requires named series components between connector
VBUS and a board pin, a port may add an optional `vbus_path`. List elements in
connector-to-board order, giving each element's exact symbol, footprint, the
pins on both sides, and the expected net for every mapped pin. A multi-pin
switch can list parallel input pins, output pins, and any control pins whose
net assignment is part of the requirement:

```json
{
  "vbus_path": {
    "id": "input-path",
    "basis": "Reviewed input fuse and load-switch schematic path",
    "connector_pin": "J1.1",
    "connector_net": "VBUS_PORT",
    "board_pin": "U1.1",
    "board_net": "VBUS_SYSTEM",
    "elements": [
      {
        "reference": "F1",
        "symbol": "Device:Fuse",
        "footprint": "Fuse:Fuse_1206_3216Metric",
        "port_side_net": "VBUS_PORT",
        "system_side_net": "VBUS_FUSED",
        "port_side_pins": ["F1.1"],
        "system_side_pins": ["F1.2"],
        "pin_assignments": [
          {"pin": "F1.1", "net": "VBUS_PORT"},
          {"pin": "F1.2", "net": "VBUS_FUSED"}
        ]
      }
    ]
  }
}
```

The contract requires the endpoints to match that port's declared `vbus_pins`
and each element to continue the ordered net chain. The check verifies the
named component exists, is fitted, matches its symbol and footprint, has the
mapped pins in KiCad's native symbol pin inventory, and assigns those pins to
the authored nets. It does not establish conduction through a fuse, switch,
protection device, or connector; switch state or direction; the absence of a
parallel bypass; unlisted component-pin behavior; copper or contact
continuity; current capacity; or power-path suitability. A missing `vbus_path`
does not make a power-path claim and does not change the existing endpoint pin
assignment checks.

Use `{"mode":"pending","reason":"..."}` to keep an unanswered port
capacitance disposition visible and prevent the electrical lane from passing.
Use `{"mode":"not_applicable","reason":"..."}` only when the project has
reviewed why this port has no applicable capacitance requirement. Each
configured USB-C port must state one of `required`, `pending`, or
`not_applicable`; there is no inferred value or default disposition. A
capacitance mismatch is a source-bound contract failure, not a USB compliance
verdict. The check does not account for capacitor tolerance, DC-bias derating,
temperature, frequency, transients, placement, PCB copper, or dynamic source
states. Older contracts without `usb_c` remain readable and make no USB-C role
claim.

### Review likely USB-C ports with no VBUS return capacitor

The default-review `bus.usb_c_vbus_capacitance_review` heuristic recognizes a
fitted connector only when its native pin functions identify exactly one CC1
and CC2 plus unambiguous VBUS and return assignments. It prompts when no
recognized, fitted two-pin capacitor connects those exact VBUS and return nets.
A project USB-C capacitance map with `required` or `not_applicable` owns the
decision and suppresses the heuristic; `pending` remains reviewable. The prompt
asks for an approved requirement or a reasoned exclusion. It does not set a
capacitance value, assert a universal requirement, or establish placement,
copper continuity, USB compliance, or physical behavior. See the
[synthetic fault/control fixture](../tests/fixtures/design_lint/usb-c-vbus-cap-review/README.md)
and the focused `interface_lint` tests.

## Require an SPI controller and device map

When the approved schematic intent names an SPI controller and its devices,
record the exact component identities, signal pins, and chip-select membership
in the project-owned `tests/electrical.json` contract:

```json
{
  "spi": {
    "mode": "required",
    "basis": "Synthetic reviewed controller and device pinout",
    "buses": [
      {
        "id": "sensor-bus",
        "basis": "Controller U1 selects the sensor and write-only memory",
        "controller": {
          "reference": "U1",
          "symbol": "Synthetic:SpiController",
          "footprint": "Package_QFP:LQFP-32",
          "sck": {"pin": "U1.1", "net": "SPI_SCK"},
          "mosi": {"pin": "U1.2", "net": "SPI_MOSI"},
          "miso": {"mode": "connected", "pin": "U1.3", "net": "SPI_MISO"},
          "chip_selects": [
            {"pin": "U1.4", "net": "SPI_CS0"},
            {"pin": "U1.5", "net": "SPI_CS1"}
          ]
        },
        "devices": [
          {
            "id": "sensor",
            "reference": "U2",
            "symbol": "Synthetic:SpiPeripheral",
            "footprint": "Package_SO:SOIC-8",
            "sck": {"pin": "U2.1", "net": "SPI_SCK"},
            "mosi": {"pin": "U2.2", "net": "SPI_MOSI"},
            "miso": {"mode": "connected", "pin": "U2.3", "net": "SPI_MISO"},
            "chip_select": {"pin": "U2.4", "net": "SPI_CS0"}
          },
          {
            "id": "memory",
            "reference": "U3",
            "symbol": "Synthetic:SpiWriteOnly",
            "footprint": "Package_SO:SOIC-8",
            "sck": {"pin": "U3.1", "net": "SPI_SCK"},
            "mosi": {"pin": "U3.2", "net": "SPI_MOSI"},
            "miso": {
              "mode": "not_present",
              "reason": "This reviewed write-only device has no MISO pin."
            },
            "chip_select": {"pin": "U3.4", "net": "SPI_CS1"}
          }
        ]
      }
    ]
  }
}
```

Every declared controller chip-select net must map to one or more declared
devices. Two or more devices may share one select only when each names the same
`shared_select_group`; this records an intentional broadcast selection. For an
unused device MISO pin, use `{"mode":"unconnected","pin":"U3.3"}`. Use
`not_present` with a reason when that symbol has no MISO pin. Buffered or
level-shifted signals can declare bridge component identity and exact
`from_pin`/`from_net` and `to_pin`/`to_net` endpoints under `bridges`.

The electrical lane checks exact net assignments, exported symbol pin
inventory, controller/device/bridge symbol and footprint identity, DNP state,
chip-select ownership, and declared direct or bridged routes against the
current source-bound native netlist from the existing version-pinned native
export path (currently the KiCad 10 profile). It does not infer that similarly named
components belong to one bus or that an omitted device should exist. Bridge
checks compare declared endpoints only; they do not verify a buffer's internal
transfer behavior, enable/power conditions, or signal direction. SPI mode,
clock rate, polarity, firmware setup, board copper continuity, and electrical
performance remain outside this check.

Set `spi` to `{"mode":"pending","reason":"..."}` while the bus map awaits
review, so the electrical lane cannot pass. Use
`{"mode":"not_applicable","reason":"..."}` when no SPI membership check
applies. Older contracts without `spi` remain readable and make no SPI map
claim.

### Review likely SPI participants missing from the device map

The default-`review` rule `bus.spi_unmapped_participant` compares fitted U/IC
references with exported SPI-like pin functions and the authored `spi` roster.
Along with exact aliases such as `SCK`, `SCLK`, `MOSI`, `SDI`, `COPI`, `MISO`,
`SDO`, and `CIPO`, it tokenizes slash-separated functions such as `SCL/SPC`
and `SDA/SDI/SDO`. Plain `SCL` and `SDA` alone are not SPI evidence. A device
that matches but is absent from the roster gets a coverage prompt; an entry in
the roster suppresses the prompt while the separate contract check validates
its mapped pins.

This is a candidate-generation clue. A combo-interface sensor may use I2C or
SPI, and controllers, bridges, or unused alternate functions can also match.
The lint does not select a mode, decide bus membership, or prove firmware
configuration, PCB continuity, or signal behavior. Projects can use the usual
`review`, `block`, or `off` policy and exact-fingerprint ignores.

Focused coverage:

```sh
python -I -m pytest tests/test_spi_composite_pin_functions.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_unmapped_participant")'

KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES=1 python -I -m pytest \
  tests/test_ci_hosted_digital_peer_spi.py::test_spi_composite_pin_alias_fault_and_roster_control_by_native_version \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_unmapped_participant")'
```

The [synthetic combo-interface
fixture](../tests/fixtures/design_lint/spi-composite-participant-native/README.md) uses only
pin-function spellings documented in the
[ST LSM6DSOX datasheet](https://www.st.com/resource/en/datasheet/lsm6dsox.pdf).

### Map an SPI chip-select pull-up resistor array

The `bus.spi_active_low_chip_select_without_pullup` review recognizes an
array channel only when the existing `spi` contract includes an exact map.
Add this optional field alongside `buses`:

```json
{
  "chip_select_pullup_arrays": [
    {
      "reference": "RN1",
      "expected_symbol": "Synthetic:ResistorArray",
      "expected_footprint": "Synthetic:RA4",
      "expected_value": "4x10k",
      "expected_part_id": "SYNTHETIC-ARRAY-10K",
      "basis": "Reviewed synthetic array part and pinout",
      "channels": [
        {
          "id": "flash-select",
          "signal_pin": "RN1.1",
          "rail_pin": "RN1.2",
          "signal_net": "SPI_CS_N",
          "rail_net": "+3V3",
          "resistance_ohms": 10000,
          "basis": "Reviewed nominal value for this array channel"
        }
      ],
      "unmapped_pin_reasons": {
        "RN1.3": "Unused array channel is not connected",
        "RN1.4": "Unused array channel is not connected"
      }
    }
  ]
}
```

Each mapped signal net must be a declared SPI chip-select net. The native
netlist must match the array symbol, footprint, value, optional `PART_ID`,
complete pin inventory, fitted state, and exact channel pin assignments.
The named rail must also be recognized as positive, and the reviewed nominal
channel resistance must fall within the lint's 1 kΩ–100 kΩ screening band.
Missing or stale maps, wrong-net channels, DNP arrays, and extra unreviewed
pins keep the review prompt open. A mapped channel covers only its declared
chip-select net; other active-low select nets remain separate review
candidates. The authored resistance is not measured from the native netlist;
this check does not prove internal array construction, logic thresholds, reset
timing, or that the board requires an external pull-up.

Select the synthetic regression and exact-version native fault/control lane
with:

```sh
.venv/bin/python -I -m pytest tests/test_design_lint_spi_bias_arrays.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_active_low_chip_select_without_pullup")'

KICAD_RUN_NATIVE_SPI_BIAS_ARRAY_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_spi_bias_arrays_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_active_low_chip_select_without_pullup")'
```

The source-hashed fixtures and provenance are recorded in the
[SPI array fixture README](../tests/fixtures/design_lint/spi-bias-array-native/README.md)
and run against the digest-pinned KiCad 10.0.0 and 10.0.5 images in package
acceptance.

## Review unmapped SPI peers across voltage-named rails

`bus.spi_peer_voltage_review` is a default-`review` prompt for a narrow
source-bound case: two fitted U/IC parts share a recognized SPI signal from a
native output-capable pin to a native input-capable pin, each has a complete
native pin-type inventory, and each has exactly one assigned positive
`power_in` rail whose net label contains one explicit voltage token. The rule
reports the two labels and parsed values so a reviewer can check whether a
direct voltage requirement is missing.

The parsed values are clues from net names; they are not measured or sourced
rail voltages. They do not establish device limits or incompatibility. The
rule skips missing or ambiguous pin/supply evidence, DNP parts, unrecognized
SPI names, open-collector signals, and directionally ambiguous peers. It does
not model open-drain or analog buses, translators, external circuitry, timing,
sequencing, loading, or PCB paths.

A complete exact `digital_peer_voltages` entry with sourced output and input
limits suppresses only the matching native pin/net/symbol/footprint link. The
separate mapped voltage check then compares those declared limits. Partial
maps, missing limits, stale identity, or changed assignments leave the review
prompt open. Project lint policy can set the rule to `off` or `block`, and an
exact finding can be ignored through the normal fingerprint workflow. Keep it
at `review` unless a project owner explicitly chooses a stricter policy.

## Review I2C and CAN peer reference domains

`bus.i2c_peer_reference_review` compares fitted ICs that expose one exact
shared native SDA/SCL net pair. `bus.can_peer_reference_review` compares fitted
ICs that expose one exact native CANH/CANL pair. Both are default-`review`
prompts when supported endpoints show explicit return pins on different native
nets. A return pin with native type `passive` or `power_in` is eligible; type
`unspecified` is eligible only when its pin function explicitly identifies a
return role such as `GND` or `VSS`. Shield, chassis, frame, and protective-earth
functions are excluded. These rules ask whether the difference is intentional;
they do not require common grounding, resolve isolated or translated buses, or
prove a physical return path. Projects can use the normal `review`, `block`, or
`off` policy and exact-fingerprint ignores. The I2C and CAN synthetic and
digest-pinned fixture suites are under
[`tests/test_i2c_peer_reference_review.py`](../tests/test_i2c_peer_reference_review.py),
[`tests/test_can_peer_reference_review.py`](../tests/test_can_peer_reference_review.py),
and their native fixture notes.

`bus.i3c_peer_reference_review` applies the same review-only boundary to
fitted ICs with exactly one assigned native I3C SDA/SCL pair for an optional
matching channel. It groups peers only by the exact exported SDA/SCL net pair
and reports when supported explicit return-pin assignments span multiple
nets. A known split remains visible when another endpoint's reference evidence
is incomplete. Duplicate prompts are suppressed when the component-peer return
rule already covers every assignment. It does not infer I3C membership through
translators or isolation, require common grounding, use rail-name similarity,
or prove board copper continuity. The focused tests are
[`tests/test_i3c_peer_reference_review.py`](../tests/test_i3c_peer_reference_review.py)
and [`tests/test_design_lint_mcp_parity_i3c.py`](../tests/test_design_lint_mcp_parity_i3c.py);
the digest-pinned native fixture details are in the
[I3C fixture notes](../tests/fixtures/design_lint/i3c-peer-reference-native/README.md).

## Review SPI peer reference domains

`bus.spi_peer_reference_review` is a default-`review` prompt for fitted ICs
with one unambiguous native SCK/SCLK pin each on the exact same exported clock
net, at least one output-capable clock endpoint and one input-capable endpoint,
and explicit return-like pin assignments spanning multiple schematic nets.
Passive/`power_in` types are eligible; native type `unspecified` is eligible
only when the pin function explicitly identifies a return role. It reports
one finding for the direct clock group. A documented
control keeps both endpoints on `+3V3` and uses a common return; the fault
changes only the return pins to `GND_A` and `GND_B`. The separate
`bus.spi_peer_voltage_review` rule remains quiet on that equal-supply case,
showing the additional coverage is reference-domain review rather than a
duplicate voltage prompt.

The rule stays quiet for common references, separate clocks, DNP endpoints,
shield-only pins, incomplete reference metadata without a known split, and
clocks without a clear input/output relationship. A known split remains
reviewable when another peer's reference evidence is incomplete. Existing
component-peer return findings suppress this prompt only when they cover every
explicit return-pin assignment in a complete group. The heuristic does not
require a common return, identify every SPI endpoint from data or chip-select
pins, interpret translated or isolated clock paths, establish electrical
compatibility, or prove a PCB copper or physical return path. Project policy
can set `block`, `off`, or an exact ignore. Synthetic fault, control, boundary,
policy, duplicate-suppression, coverage, ordering, and CLI/MCP parity cases are
under `tests/test_spi_peer_reference_review.py` and
`tests/test_design_lint_mcp_parity_spi_reference.py`. Exact native fixture
exports repeat on digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[SPI reference fixture notes](../tests/fixtures/design_lint/spi-peer-reference-native/README.md).

## Review UART peers across voltage-named rails

`bus.serial_peer_voltage_review` applies the same bounded prompt to an exact
native UART/USART TX output connected to an RX input. It requires complete
native pin-type inventories and one unambiguous positive `power_in` supply per
endpoint. TX/RX function names and voltage-explicit rail labels are candidate
evidence only; this rule does not establish compatible or incompatible logic
levels. Use the authored `digital_peer_voltages` contract for sourced limits.
A complete exact map suppresses only the matching pin link, while a partial or
stale map leaves it open for review. The rule defaults to `review` and skips
non-U/IC parts, ambiguous directions, open-drain paths, incomplete pin types,
DNP endpoints, and supplies it cannot identify unambiguously.

The source-bound report also includes one `digital_peer_voltage_coverage`
entry for each rule. It counts recognized and assigned pin functions, direct
peer links, voltage-label comparisons, map-covered mismatches, and review
groups. `NO_SUPPORTED_ENDPOINTS`, `NO_DIRECT_PEERS`, `INCOMPLETE`, and
`EVALUATED` describe only this bounded named-function U/IC scope. An empty
finding list alone does not mean that every interface or voltage relationship
was checked. Coverage is bound to the native netlist and, when configured, the
authored map hash. Net labels remain review clues; these counts do not prove
actual rail voltages or electrical compatibility.

## Review GPIO outputs feeding reset, enable, or boot inputs across named rails

`power.gpio_to_control_input_voltage_review` is a default-`review` prompt for
one direct native-net pattern: a fitted U/IC output pin named `GPIO`, `IO`, or
a bounded port form such as `PA0` feeds a fitted U/IC input recognized as a
reset, enable, or boot control. Both components need complete native pin-type
inventories and exactly one unambiguous positive voltage-named `power_in` rail.
The prompt appears only when the endpoint components have different parsed
rail labels. Evidence records which label is higher. Review both whether the
output-high range can exceed the receiver's absolute maximum and whether it
meets the receiver's input-high threshold.

These labels are clues for review, not measured voltage or device-limit data.
The finding does not establish incompatibility or require level translation;
the input may tolerate the output level. It skips ambiguous or unsupported pin
functions, bidirectional and tri-state paths, open-drain signals, DNP parts,
non-U/IC endpoints, incomplete pin metadata, and multiple or unrecognized
supplies. It only checks directly shared schematic nets and does not trace
translators, evaluate sequencing or transients, or prove PCB continuity.

A complete exact `digital_peer_voltages` link with sourced output and input
limits suppresses only the matching current pins, net, symbols, and footprints.
Partial or stale maps leave the heuristic open. Project lint policy can set the
rule to `off` or `block`, and exact findings can be ignored by fingerprint.
Synthetic higher-rail and lower-rail faults, equal-rail control, policy,
boundary, exact-map, and ordering cases are
in [`tests/test_gpio_control_input_voltage.py`](../tests/test_gpio_control_input_voltage.py).
CLI/MCP parity is in
[`tests/test_design_lint_mcp_parity_gpio_control_voltage.py`](../tests/test_design_lint_mcp_parity_gpio_control_voltage.py).

## Review open-collector control pull-up voltage labels

`power.open_drain_control_input_pullup_voltage_review` is a separate default-
`review` prompt for a fitted open-collector output connected to a recognized
reset, enable, or boot input, with visible fitted resistor path evidence that
resolves to one positive voltage-named rail. It prompts when that pull-up label
differs from either endpoint's unique supply label. This covers open-drain
control links that the push-pull GPIO rule above intentionally skips.

The lint recognizes only native pin types, complete endpoint pin inventories,
explicit voltage tokens, and the existing supported resistor-path model.
Multiple possible pull-up rails, DNP resistors, incomplete or ambiguous inputs,
custom rail labels, and unsupported resistor networks stay outside the check.
Values in net labels are review clues. The finding asks the reviewer to check
the source pin's absolute maximum, receiver thresholds and absolute maximum,
and power sequencing; it does not establish incompatibility or require
translation. Projects can turn the rule off, promote it to `block`, or ignore
an exact finding fingerprint.

Synthetic fault, control, policy, boundary, and ordering cases are in
[`tests/test_open_drain_control_voltage.py`](../tests/test_open_drain_control_voltage.py).
CLI/MCP parity is in
[`tests/test_design_lint_mcp_parity_open_drain_control_voltage.py`](../tests/test_design_lint_mcp_parity_open_drain_control_voltage.py).
The digest-pinned KiCad 10.0.0/10.0.5 fault and control exports for this rule
are in the [open-collector native fixture notes][lint278-native-fixture].
The related push-pull GPIO fixtures are described in the
[GPIO native fixture notes](../tests/fixtures/design_lint/gpio-control-voltage-native/README.md).

[lint278-native-fixture]: ../tests/fixtures/design_lint/open-drain-control-voltage-native/README.md

## Review open-collector alert and interrupt pull-up voltage labels

`power.open_drain_alert_input_pullup_voltage_review` extends the voltage-label
prompt to a deliberately bounded set of native alert and interrupt input
functions: `ALERT`, `SMBALERT`, `INT`, `IRQ`, and `DRDY`, including their
explicit active-low spellings. It requires exactly one fitted U/IC
`open_collector` output and one fitted U/IC input on the signal net, a unique
positive voltage-labeled supply for both endpoints, and visible fitted resistor
paths to exactly one positive voltage-labeled rail. It prompts only when that
pull-up label differs from either endpoint supply label.

The rule leaves reset, enable, boot, I2C, and SPI inputs to their specialized
checks. Extra U/IC signal pins, DNP parts, incomplete supply evidence,
ambiguous pull-up rails, and unsupported resistor paths stay quiet. Exact
function matching avoids substring guesses. Voltage labels do not establish
actual voltages, tolerances, incompatibility, or a requirement to translate;
the reviewer checks absolute maximum, input-high limits, and sequencing.
Projects can set the rule to `off` or `block`, or disposition an exact finding
by fingerprint.

Synthetic fault/control, alias, ambiguity, policy, and ordering cases are in
[`tests/test_open_drain_alert_voltage.py`](../tests/test_open_drain_alert_voltage.py).
CLI/MCP parity is in
[`tests/test_design_lint_mcp_parity_open_drain_control_voltage.py`](../tests/test_design_lint_mcp_parity_open_drain_control_voltage.py).
The digest-pinned KiCad 10.0.0/10.0.5 exports are recorded in the
[alert fixture notes](../tests/fixtures/design_lint/open-drain-alert-voltage-native/README.md)
and run through the shared open-drain voltage fixture lane.

## Review direct UART peers with separate reference pins

`bus.serial_peer_reference_review` prompts when a directionally clear UART
TX-to-RX link includes fitted U/IC parts or connector candidates identified by
the bounded connector scan or a project interface review. It also recognizes a
numbered `UART` or `USART` TX/RX label pair when both nets directly join exactly
one pin from the same two fitted U/IC components or bounded connector
candidates. This second path can find generic pins such as `B1`, `B2`, or
`ADBUS0` that native TX/RX function matching misses. It does not treat those
labels as proof of an end-to-end peer or trace through other components. A
connector endpoint must be recognized by the bounded connector scan or an
exact project interface review; an arbitrary component is not accepted as a
connector endpoint.

Both paths require complete native pin metadata and explicit signal-reference
pins assigned to different native nets. Each endpoint must have one unambiguous
return net across explicit return-like functions such as GND, AGND, DGND, PGND,
VSS/VSSA/VSSD/VSSP, 0V, RTN, RETURN, or GROUND. Passive/`power_in` types are
eligible; native type `unspecified` is eligible only when the pin function
explicitly identifies a return role. Pin functions marked SHIELD, CHASSIS,
FRAME, or PE are excluded.
Findings include the exact shared signal pins or label assignments and native
reference-pin assignments.
When one IC drives multiple UART headers, each peer is reviewed separately;
a split reference on one header does not make a correctly referenced peer
look faulty.

This is a review question: the nets may be intentionally isolated or joined
through a designed bond. A complete current `serial_peers` direct map suppresses
the prompt only when both component identities, signal assignments, reference
pin assignments, and the declared reference policy match the native netlist.
For `bonded`, that policy also checks one exact passive two-pin component's
symbol, footprint, value, DNP state, passive pin types, and side-pin net
assignments. The check does not prove that the component conducts, PCB copper
continuity, external bonding, connector wiring, or electrical suitability. It
defaults to `review`; projects can configure the standard `off`/`block`
override or ignore an exact fingerprint.

The source-bound report includes `serial_peer_reference_coverage` for this
rule. Its `NO_DIRECT_PEERS`, `INCOMPLETE`, and `EVALUATED` status distinguishes
no discovered direct links from links whose explicit reference-pin evidence is
incomplete and links the heuristic could compare. Counts separate native
function matches from exact numbered UART/USART label matches. Label matches
require exactly two fitted endpoints on each of one TX and one RX net, each
endpoint appearing once per net, and a matching channel number. For connector
endpoints, the connector identity only bounds which symbol may be considered;
the channel labels remain a review clue and do not establish that the ports
should share a return. The report then shows
supported common-reference and separate-reference links, exact-map-covered
separate links, and emitted review groups. The report binds these counts to the
native netlist hash and records the authored map state and available source and
typed-map hashes. These counts describe only the rule's bounded discovery
predicate; `NO_DIRECT_PEERS` does not establish that a project has no serial
interface, and an evaluated common reference does not establish copper
continuity or external grounding. Design-lint report schema 2 adds this field;
schema 1 reports remain readable. The `link_entries` rows also identify each
peer pair, native net or numbered label channel, signal pins, and whether its
reference evidence is incomplete, common, separately mapped, or still needs
review. This makes an incomplete count traceable to specific endpoints without
expanding the bounded peer-discovery predicate.

## Require an authored UART peer map

When two on-board logic-level UART endpoints are intended to communicate,
record each endpoint's TX/RX perspective, reference pins, identity, and logic
domain in the project-owned `tests/electrical.json` contract:

For direct links, add `logic_limits` to both endpoints. Replace every example
number, source, and condition below with values from the reviewed endpoint
datasheet or interface specification.

```json
{
  "serial_peers": {
    "mode": "required",
    "basis": "Reviewed board UART connection and endpoint pinouts",
    "links": [
      {
        "id": "debug-console",
        "basis": "Board debug connector connects to the onboard controller",
        "endpoint": {
          "id": "debug-connector",
          "reference": "J1",
          "symbol": "Connector_Generic:Conn_01x03",
          "footprint": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
          "logic_domain": "logic-3v3",
          "tx": {"pin": "J1.2", "net": "UART_TX"},
          "rx": {"pin": "J1.3", "net": "UART_RX"},
          "reference_pins": [{"pin": "J1.1", "net": "GND"}],
          "logic_limits": {
            "output": {
              "low_minimum_v": 0.0,
              "low_maximum_v": 0.2,
              "high_minimum_v": 3.0,
              "high_maximum_v": 3.3,
              "source": "Replace with reviewed endpoint source and table",
              "conditions": "Replace with supply, load, and temperature conditions"
            },
            "input": {
              "absolute_minimum_v": -0.3,
              "low_maximum_v": 0.8,
              "high_minimum_v": 2.0,
              "absolute_maximum_v": 3.6,
              "source": "Replace with reviewed endpoint source and table",
              "conditions": "Replace with supply, load, and temperature conditions"
            }
          }
        },
        "peer": {
          "mode": "direct",
          "endpoint": {
            "id": "controller-uart",
            "reference": "U1",
            "symbol": "Vendor:Controller",
            "footprint": "Package_QFP:LQFP-48",
            "logic_domain": "logic-3v3",
            "tx": {"pin": "U1.10", "net": "UART_RX"},
            "rx": {"pin": "U1.11", "net": "UART_TX"},
            "reference_pins": [{"pin": "U1.12", "net": "GND"}],
            "logic_limits": {
              "output": {
                "low_minimum_v": 0.0,
                "low_maximum_v": 0.2,
                "high_minimum_v": 3.0,
                "high_maximum_v": 3.3,
                "source": "Replace with reviewed endpoint source and table",
                "conditions": "Replace with supply, load, and temperature conditions"
              },
              "input": {
                "absolute_minimum_v": -0.3,
                "low_maximum_v": 0.8,
                "high_minimum_v": 2.0,
                "absolute_maximum_v": 3.6,
                "source": "Replace with reviewed endpoint source and table",
                "conditions": "Replace with supply, load, and temperature conditions"
              }
            }
          }
        },
        "reference_policy": "common_net"
      }
    ]
  }
}
```

Direct peers must have opposite TX/RX net membership in both directions and
the same authored logic-domain label. For direct peers, the electrical
contract also compares guaranteed TX-low/high ranges against the other
endpoint's RX thresholds and absolute input limits in both directions. Each
direction reports its minimum voltage margin and the authored source and test
conditions. Missing limits report `NOT_CONFIGURED`; that is a coverage gap,
not a finding that the endpoint is electrically incompatible.
`reference_policy` can require endpoint
reference pins on one common net, record a bond between distinct reference
nets, require pins on distinct unbonded nets, declare the relationship not
applicable, or mark an external peer's reference as unverified. For a
`bonded` policy, add the exact project-reviewed component and side-pin mapping:

```json
{
  "reference_policy": "bonded",
  "reference_bond": {
    "reference": "R3",
    "expected_symbol": "Device:R",
    "expected_footprint": "Resistor_SMD:R_0603_1608Metric",
    "expected_value": "0R",
    "side_a_pin": "R3.1",
    "side_b_pin": "R3.2",
    "side_a_net": "GND_CONNECTOR",
    "side_b_net": "GND_CONTROLLER"
  }
}
```

Replace the sample component and nets with the reviewed design. This checks
schematic assignments, not electrical conduction or PCB copper. For a
`level_shifted` peer, declare the different logic-domain
labels and each bridge's symbol, footprint, direction, and exact input/output
pin/net assignments. For a remote device not represented in the schematic,
use `{"mode":"external","reason":"..."}`; the report marks peer mapping
and remote voltage-domain checks `NOT_APPLICABLE` and still checks the local
endpoint pins.

The checker compares these declarations with the current source-bound native
netlist from the KiCad 10 profile. A missing or wrong endpoint return pin,
same-side TX/TX map, wrong bridge endpoint, unexpected component identity, or
DNP endpoint fails the declared contract. A mapped bond also fails when its
component or pin assignment is missing, DNP, identity-mismatched, non-passive,
or on the wrong net. Keep the section `pending` while the pinout is under
review; use `not_applicable` when no UART peer map is required.
Older contracts without `serial_peers` remain readable.

This contract verifies schematic pin/net membership only. Distinct nets do
not prove galvanic isolation; bridge endpoint membership does not prove
internal transfer, direction, power, or enable behavior. The checker does not
derive voltage limits from domain names, verify that cited limit sources or
conditions are correct, model transients or actual device behavior, verify PCB
copper paths, or infer external wiring. Level-shifted links and external peers
do not receive the direct voltage comparison. The authored `serial_peers`
contract covers logic-level UART mapping. A separate configurable
`bus.rs485_data_direction_label_mismatch` heuristic reviews bounded D/DI and
R/RO transceiver functions against explicit same-channel UART/USART TX/RX net
labels; it does not replace a reviewed RS-485 topology map. RS-232 needs
separate rules and requirements.

## Check mapped digital-peer voltage limits

For a direct, push-pull digital connection outside the UART and I2C contracts,
projects can map one output pin to one input pin and provide their reviewed
limits. This is useful for SPI data, clock, and select lines and direct control
signals. The check does not discover peers or assign voltages from rail, net,
or part names. Do not duplicate UART links here; `serial_peers` already checks
both UART directions. Open-drain buses, analog links, level shifters, and
external peers remain outside this direct-link check.

```json
{
  "digital_peer_voltages": {
    "mode": "required",
    "basis": "Reviewed controller and peripheral interface requirements",
    "links": [
      {
        "id": "spi-mosi",
        "basis": "Controller MOSI connects directly to peripheral SDI",
        "driver": {
          "reference": "U1",
          "symbol": "Vendor:Controller",
          "footprint": "Package_QFP:LQFP-48",
          "pin": "U1.12",
          "net": "SPI_MOSI"
        },
        "receiver": {
          "reference": "U2",
          "symbol": "Vendor:Peripheral",
          "footprint": "Package_SO:SOIC-8",
          "pin": "U2.3",
          "net": "SPI_MOSI"
        },
        "output_limits": {
          "low_minimum_v": 0.0,
          "low_maximum_v": 0.2,
          "high_minimum_v": 3.0,
          "high_maximum_v": 3.3,
          "source": "Replace with reviewed output-limit document and table",
          "conditions": "Replace with supply, load, and temperature conditions"
        },
        "input_limits": {
          "absolute_minimum_v": -0.3,
          "low_maximum_v": 0.8,
          "high_minimum_v": 2.0,
          "absolute_maximum_v": 3.6,
          "source": "Replace with reviewed input-limit document and table",
          "conditions": "Replace with supply and temperature conditions"
        }
      }
    ]
  }
}
```

Each endpoint declaration binds reference, symbol, footprint, pin, and net to
the source-bound native netlist. If the map is stale, a pin is unconnected,
either part is DNP, or the expected net differs, the topology check fails and
the voltage comparison is reported as `NOT_APPLICABLE`. Missing output or
input limits report `NOT_CONFIGURED`. With a matching topology, the checker
compares the full guaranteed output-low and output-high ranges against the
receiver thresholds and absolute input limits. It reports the minimum margin
and project-supplied basis, conditions, and source labels. A negative margin
fails this authored comparison.

These checks do not validate the cited sources, load assumptions, voltage
domain, power sequence, output contention, transient overshoot, slew, timing,
firmware behavior, PCB copper, or off-board wiring. The project owns endpoint
selection, ratings, applicability, and any justified exception. Setup marks
the section pending so an owner can record the map or explicitly mark it not
applicable. Older sidecars without this optional section remain readable and
make no voltage-compatibility claim; an absent map is not evidence of
compatibility.

## Check mapped component voltage-rating margins

Use `component_power_ratings` when a project has a reviewed maximum voltage
stress envelope and a datasheet working-voltage rating for an exact fitted
part. This is an opt-in project requirement, not a generic rail-name heuristic.
Each entry names the component's symbol, footprint, `PART_ID`, two native pins,
their expected nets, rated working voltage, maximum expected voltage, rating
and stress sources, conditions, and an owner-selected maximum utilization
fraction. The native KiCad netlist must export the matching component property
and exact pin inventory before the numeric comparison can pass.
Optionally set `expected_pin_functions` to the two native terminal function
names in pin order. A missing or changed function fails the binding and leaves
the voltage assessment unassessed. This is useful for polarized parts whose
terminal orientation is part of the reviewed stress envelope.
An optional `voltage_transient` records a reviewed rectangular voltage,
duration, allowance, rated duration, and stress and rating bases. Repetitive
events also require the actual and rated minimum periods and a repetition
basis. The voltage comparison is unassessed when duration or repetition is
outside the reviewed scope. The contract does not model arbitrary waveforms.
An optional `effective_capacitance_scope` binds the capacitance assumptions
used by charge, discharge, stored-energy, stored-charge, ramp and hold-up
calculations to the native capacitor value. Supply `tolerance_fraction`,
`minimum_effective_factor`, `maximum_effective_factor`, `tolerance_basis`
and `effective_factor_basis`. The reviewed factors cover the operating
conditions beyond nominal tolerance. The check computes nominal capacitance
times (1 ± tolerance) times the corresponding factor. Maximum assumptions must
cover the upper bound and minimum assumptions must not exceed the lower bound.
Unsupported native value spellings fail the scope check. Dependent calculations
remain unassessed when the scope fails. These factors require independent
part-specific characterization.
For a capacitor with a reviewed linear startup ramp, `charging_envelope`
compares maximum capacitance times voltage change divided by minimum ramp
time, plus concurrent load, against the source-current allowance. Record the
capacitance, ramp and source bases. The check does not model nonlinear ramps,
source current limiting or startup dynamics.
The optional `hold_up_envelope` compares required duration with the ideal
constant-current discharge time from minimum initial voltage to the final
threshold using minimum effective capacitance and maximum load. Record the
capacitance, load and voltage bases. ESR, leakage, conversion losses and
constant-power loads require separate reviewed analysis.
Optionally provide `maximum_series_resistance_ohm` and
`series_resistance_basis` together. The calculation subtracts the constant
load's series voltage drop from the usable window. The optional
`maximum_leakage_conductance_s` and `leakage_conductance_basis` bound
voltage dependent leakage. The duration uses C/G × ln((I + G Vinitial) /
(I + G (Vfinal + I R))), including reviewed constant parallel current in I
and series resistance in R. A nonpositive internal voltage window gives zero
hold-up time.
The initial voltage is the
capacitor's internal voltage before the series drop and the final threshold is
at the load. A nonpositive usable window gives zero hold-up time.
For a constant-power load, `constant_power_hold_up` compares the required
duration with usable capacitor energy times minimum conversion efficiency
divided by maximum load power. The model uses the difference of squared
voltage thresholds. It excludes ESR, leakage and converter dropout effects.
The final voltage must be positive for a finite constant-power load current.
An optional `maximum_leakage_conductance_s` and
`leakage_conductance_basis` bound voltage dependent leakage. The constant
power calculation integrates the reviewed conductance with input power over
the voltage window. This model excludes series resistance. The constant
current hold-up model also supports a conductance bound with zero series
resistance.
An optional `maximum_series_resistance_ohm` and `series_resistance_basis`
add a conservative duration bound. Initial voltage is internal capacitor
voltage and the cutoff is load terminal voltage. With input power P and cutoff
V, the bound uses I = P/V, internal cutoff V + IR, and divides usable energy
by P + I²R. A missing stable operating point or nonpositive voltage window
gives zero guaranteed duration. The ideal check remains separately reported.
Leakage and dynamic converter behavior require separate analysis.
The optional `rc_charge` compares ideal passive RC initial current and time
to a target voltage. It uses the maximum source voltage and minimum series
resistance for current, and minimum source voltage and maximum R and C for
time. Supply the reviewed bounds and bases. The model excludes source limiting,
leakage and concurrent loads.
An optional `maximum_parallel_load_a` and `parallel_load_basis` model a
constant concurrent load. The charging time uses the reduced asymptote
`Vsource − Rmax Iload`; a target at or above it is unreachable in finite time.
Positive parallel load cannot be combined with the unloaded resistor stress
or source delivery models. Optional `rc_charge.loaded_stress` screens resistor
peaks using a reviewed `maximum_peak_power_w` and `power_basis`. It also
accepts paired peak current and voltage limits and bases. This screen requires
a mapped resistor, a reviewed maximum initial voltage, and a declared load.
It bounds both initial and sustained resistor stress under a constant-current
load, including reverse initial current. It does not estimate pulse energy or
source delivery under continuous load.
Optional `rc_charge.loaded_source_peaks` screens forward current and power
at the source, including sustained load. It requires a mapped source endpoint,
declared load, `maximum_forward_current_a` and `current_basis`. Supply
`maximum_forward_power_w` and `power_basis` together when applicable. Full
charge delivery limits remain unavailable for a continuous load.
The maximum source and reviewed initial voltage must fit the declared forward
capacitor stress. The discharge initial voltage must also fit that stress.
Hold-up minimum initial voltages must likewise fit the declared maximum
forward stress. This consistency check does not establish the actual peak.
Optional `source_limits` compares full forward delivered charge `CΔV`, source
energy `Vsource CΔV`, and peak source power `Vsource ΔV/Rmin` with reviewed
limits. Supply each selected `maximum_delivered_charge_c`,
`maximum_delivered_energy_j`, or `maximum_peak_power_w` with its corresponding
`charge_basis`, `energy_basis`, or `power_basis`. These bounds exclude reverse
delivery and source limiting.
For a precharged capacitor, optionally supply `maximum_initial_voltage_v` and
`initial_voltage_basis` together. Add `allowable_reverse_current_a` and
`reverse_current_basis` to compare current back into the source using maximum
initial voltage, minimum source voltage and minimum series resistance. This
ideal resistive screen excludes source blocking, current limiting and transients.
An optional mapped `resistor` binds the fitted Device:R identity and pin
assignments to the source and capacitor nets. A failed path check suppresses
the charge calculations.
An optional `source_endpoint` uses the power-path endpoint contract to verify
a fitted source component and pin on the resistor's source side. This
establishes schematic membership, not the source's electrical behavior.
An optional tolerance fraction and basis reconcile the native resistor
value with the minimum and maximum resistance used in the calculation.
Optional `stress` requires a mapped resistor and compares initial power
(ΔV²/Rmin) and full-charge energy (½ Cmax ΔV²) with reviewed pulse
allowances. ΔV is the maximum source voltage minus the minimum initial
voltage. These bounds assume an ideal unloaded RC path charged to the
source voltage. Pulse shape and thermal derating require separate review.
Optional `allowable_peak_current_a` and `current_basis` compare ΔV/Rmin
with the reviewed current limit. Optional `allowable_peak_voltage_v` and
`voltage_basis` compare ΔV across the resistor with its reviewed voltage limit.
Each allowance requires its basis.
An optional minimum repetition period and average-power allowance compare
full-charge energy per period with the reviewed average limit. Both values
require supporting bases.
An optional `rc_charge.bypass` screen requires a mapped charge resistor,
`maximum_parts` (1–3), `maximum_resistance_ohm`, and a reviewed `basis`.
It searches fitted native Device:R chains across the resistor's two nets,
excluding the mapped resistor and capacitor. A bounded known bridge fails;
an unknown-value bridge makes the screen not run. Either prevents the
ideal charge calculations from passing. This bounded screen does not cover
other component types or establish physical continuity.
With `maximum_parts=1`, optional `include_parallel_direct=true` combines
all fitted direct Device:R bridges in parallel before comparing the limit.
Unknown or incomplete branches prevent a passing result. Series chains
combined in parallel remain outside this option.

The same bounded screen is available as `discharge_time.bypass` for a
mapped discharge resistor. It checks the capacitor's two declared nets and
prevents discharge time and stress comparisons from passing when a bridge
is found or its resistance is unknown.

The constant-power envelope can include `maximum_parallel_power_w` and
`parallel_power_basis` for a separate output-side load. Both the ideal and
series-resistance screens include that load before applying efficiency.
Use the same efficiency bound only when it covers all included loads.

The constant-current `hold_up_envelope` can include a separate
`maximum_parallel_current_a` and `parallel_current_basis`. The bound adds this
current to the main load for both charge depletion and series voltage drop.
Avoid counting the same load twice.

The optional `discharge_time` compares the ideal passive RC duration
Cmax Rmax ln(Vinitial / Vtarget) with an authored maximum time. Both voltage
thresholds must be positive and descending. Provide the effective capacitance,
resistance, voltage and duration bases. The check assumes a continuously
connected resistor and excludes other loads, leakage and switching delays.
An optional `injection` with `maximum_current_a` and `basis` models persistent
current into the node. The equilibrium is Imax Rmax; a target at or below it
cannot be reached in finite time. Otherwise the screen uses
Cmax Rmax ln((Vinitial − Veq) / (Vtarget − Veq)). This assumes constant
worst-case injection and a continuously connected resistor. Positive injection
requires a separate stress analysis and cannot be combined with `stress`.
Optional `injected_stress` supplies a reviewed minimum resistance and peak
power allowance, with optional paired current and voltage limits. It requires
the mapped resistor and injection contract. The peak screen includes the
possible sustained equilibrium voltage and power. It does not establish
finite pulse energy or average power under persistent injection.
An optional `injection.source_endpoint` binds the injection to a fitted native
component pin on a capacitor net. It requires the mapped discharge resistor.
A failed endpoint comparison suppresses the discharge calculations. The
endpoint establishes schematic membership, and the injection bound remains
an independently reviewed operating assumption.
The discharge injection voltage screen compares `Imax × Rmax` with the
declared forward voltage stress. This covers a sustained equilibrium above
the initial voltage and requires the mapped path when one is supplied.
Optional `hold_up_envelope.load_endpoint` and
`constant_power_hold_up.load_endpoint` bind each reviewed load to a fitted
native pin on a capacitor net. A failed path suppresses the corresponding
duration calculation and its series-resistance screen. Load and efficiency
values remain reviewed operating assumptions.
An optional paired `return_endpoint` checks the other load pin on the other
capacitor net. Both endpoints must identify the same fitted component.
An optional `resistor` binds the exact fitted Device:R part, footprint,
and pins directly across the capacitor's declared nets. A mismatched path
fails the path check and makes the duration comparison not applicable.
Optional nominal resistance bounds and a value basis compare the native
resistor value with the reviewed range. These nominal bounds do not establish
tolerance or temperature drift.
An optional tolerance fraction and basis check the native nominal value's
lower and upper bounds against the discharge stress and time assumptions.
Optional `stress` requires that mapped resistor and compares Vmax²/Rmin and
½ Cmax Vmax² against reviewed peak-power and pulse-energy allowances.
These bounds assume the entire initial capacitor energy reaches the resistor.
Pulse shape, repetition and temperature require separate rating review.
An optional peak-current allowance and basis compare Vmax/Rmin against
the resistor's reviewed current limit.
An optional peak-voltage allowance and basis compare the initial capacitor
voltage against the resistor's reviewed pulse voltage limit.
A minimum repetition period and reviewed average-power allowance can also
bound full discharge energy divided by period. Provide both rating bases.
The optional `stored_energy_limit` compares ½ Cmax Vmax² with a reviewed
energy allowance in joules. Supply maximum effective capacitance, maximum
internal voltage and the basis for each value. This bound covers stored energy
and does not establish discharge time or safe handling.
An optional `series_sharing` group on the voltage analysis references an
ordered chain of capacitor requirement IDs and gives each member's effective
capacitance bounds and basis. The ideal capacitive calculation checks each
worst-case voltage against its reviewed working limit and utilization. Native
intermediate nets must contain only the two adjacent capacitor pins. This
assumes an initially uncharged ideal series stack and no midpoint loads.
Leakage, balancing resistors and DC steady-state sharing require separate review.
For a DC divider review, `dc_balancing` may declare one exact `Device:R`
resistor across each capacitor, with pin/net pairs, resistance bounds and a
reviewed negligible-leakage basis. The DC check uses the member's maximum
resistance and the other members' minimum resistances. This model assumes
negligible leakage and no midpoint loads. It does not assess transient
interaction with the balancing network.
Optionally provide `allowable_power_w`, `maximum_power_utilization` and
`power_rating_basis` together for each balancing resistor. The DC power
check maximizes dissipation over the reviewed resistance intervals, using
the other resistors' minimum values. It assumes the same negligible leakage
and unbranched divider conditions as the DC voltage check.
Optionally provide `allowable_voltage_v`, `maximum_voltage_utilization` and
`voltage_rating_basis` together to compare each resistor's worst-case DC
voltage with its reviewed working-voltage limit. Transient resistor stress and
manufacturer pulse ratings require separate evidence.
An optional `leakage_screen` declares the minimum applicable stack voltage,
maximum total leakage current, maximum leakage fraction and supporting basis.
It compares leakage with the minimum ideal divider current and suppresses DC
divider checks when the screen fails. This is an assumption screen, not a
leakage-adjusted voltage calculation. The project must justify the bound and
the operating range, especially near zero voltage.
When the screen passes, a separate conservative voltage check adds the total
leakage bound times each stage's maximum resistance to its ideal DC voltage
bound. This assumes nonnegative parallel leakage and an unloaded series chain.
The bound can be pessimistic and does not establish transient behavior.
For resistors with a reviewed power rating, a separate leakage-adjusted power
check uses the conservative voltage bound squared divided by minimum resistance.
The independent extrema can make this bound pessimistic.
For resistors with a reviewed working-voltage rating, the same conservative
leakage-adjusted voltage bound is checked against the resistor's limit.
For a two-capacitor stack, an optional `single_short_fault_basis` checks each
surviving capacitor against the full maximum stack voltage when its partner
shorts. This steady fault bound excludes surge energy and fault transients.
If balancing resistor ratings are provided, the same fault checks the full
stack voltage and its squared value divided by minimum resistance against
the surviving resistor's voltage and power limits.
Optional initial voltage bounds and a basis on every stack member enable a
conservative positive voltage-increase calculation. It adds the maximum
initial member voltage to its worst capacitive share of the increase from
the minimum initial stack voltage. This assumes a monotonic increase, ideal
capacitors and no midpoint loads. It excludes discharge, reverse voltage,
resistive redistribution and transient overshoot.
An optional minimum discharge stack voltage and basis enable a conservative
reverse-voltage check using the maximum initial stack voltage, worst capacitive
share of the drop, and minimum initial member voltage. Every member requires
an authored reverse-voltage allowance. This models a monotonic ideal discharge
and excludes leakage, resistive redistribution and ringing.

```json
{
  "component_power_ratings": {
    "mode": "required",
    "basis": "Reviewed capacitor selection and input-voltage envelope",
    "requirements": [
      {
        "id": "input-capacitor",
        "reference": "C1",
        "expected_symbol": "Device:C",
        "expected_footprint": "Capacitor_SMD:C_0603_1608Metric",
        "expected_part_id": "CAP-0603-16V",
        "pins": ["C1.1", "C1.2"],
        "nets": ["VINPUT", "GND"],
        "rated_working_voltage_v": 16.0,
        "maximum_expected_voltage_v": 12.0,
        "maximum_utilization_fraction": 0.8,
        "rating_source": "Replace with the exact part datasheet and table",
        "rating_conditions": "Replace with the rated operating conditions",
        "stress_basis": "Replace with the reviewed worst-case voltage envelope"
      }
    ]
  }
}
```

The check compares `maximum_expected_voltage_v / rated_working_voltage_v` with
the project-selected fraction; equality passes. A mismatched reference, DNP
state, symbol, footprint, `PART_ID`, pin inventory, or pin/net assignment fails
the corresponding identity or topology check and leaves utilization
`NOT_APPLICABLE`. Omit the section when no component-rating scope is being
claimed, or record `pending` or `not_applicable` explicitly when that decision
is part of the project review.

For parts with a reverse-voltage limit, supply all three optional fields:
`maximum_expected_reverse_voltage_v`, `allowable_reverse_voltage_v`, and
`reverse_voltage_basis`. Both voltages are nonnegative; a zero allowance is
valid. The check compares the reviewed reverse stress with the allowance,
including equality, only when the exact part and pin assignments match.
The project supplies polarity and operating conditions in the basis; net names
do not establish reverse stress.

For a reviewed temperature or assembly derating, provide both
`derated_allowable_voltage_v` and `voltage_derating_basis`. The allowance must
not exceed the source-rated working voltage. An additional check compares the
same maximum stress against the derated allowance using the same project
utilization fraction. Both comparisons require matching native identity and pins.

An optional RMS ripple-current comparison requires all of
`ripple_allowable_current_a_rms`, `maximum_expected_ripple_current_a_rms`,
`ripple_current_basis`, `ripple_rating_source`, and `ripple_rating_conditions`.
The project supplies the rated frequency and temperature conditions and the
reviewed RMS stress envelope. The same utilization fraction applies. This
comparison does not calculate ESR heating or frequency-dependent derating.

To additionally compare resistive ripple loss, supply `ripple_esr_max_ohm`,
`ripple_loss_allowable_w`, and `ripple_loss_basis` with the RMS ripple fields.
The check compares the authored RMS current squared times the maximum ESR with
the loss allowance at the same utilization fraction. Review the ESR frequency,
temperature, and thermal allowance for the actual operating conditions.
The calculation excludes other loss mechanisms and temperature feedback.

For frequency-banded checks, supply a `ripple_spectrum` instead of the
single-ESR loss fields. Its `bands` each require `minimum_hz`, `maximum_hz`,
`maximum_current_a_rms`, and `basis`. Inclusive frequency bands must be
disjoint. For loss comparison, supply `maximum_esr_ohm` on every band plus
`allowable_loss_w` and `allowance_basis`. Supply `spectrum_basis` for the total.
The check sums each band's RMS current squared
times its maximum ESR and applies the same utilization limit. Review band
coverage, RMS bounds, ESR temperature conditions, and thermal allowance
independently. The check does not establish those bounds from a waveform.
A current-only spectrum can omit the ESR and loss fields. Supply at least one
of the loss or total-current allowances. To compare total RMS, supply
`allowable_total_current_a_rms` and
`total_current_rating_basis` in the spectrum. The additional check compares
the sum of squared band currents against the squared derated total-current
allowance. This assumes mutually orthogonal bands and complete RMS coverage.
Optionally supply `required_frequency_hz` and `frequency_inventory_basis` to
check that every independently reviewed frequency falls within a modeled band.
Band endpoints are inclusive. This inventory check does not establish that the
frequency list or band RMS bounds cover the full waveform.
An optional `ripple_spectrum.thermal` supplies the ambient and node temperature
limits, thermal resistance, other loss and their reviewed bases. The check
adds the banded ripple loss to other loss and compares the resulting steady
node temperature with the limit. ESR and a loss allowance are required.
Review the thermal node, mounting and temperature-dependent ESR independently.
Optional `thermal.esr_temperature_scope` records the minimum ambient and the
minimum and maximum temperatures covered by all band ESR bounds. The thermal
comparison requires the ambient lower bound and calculated node upper bound to
fit that scope. Supply the characterization basis.
Optional `ripple_spectrum.voltage_envelope` bounds signed DC bias and positive
and negative peak excursions. The resulting forward and reverse peaks must
fit the declared stress bounds. An absent reverse stress allowance permits
zero reverse stress only. RMS current alone cannot establish voltage peaks.
Optional `ripple_spectrum.endurance` compares required service hours with a
reviewed minimum endurance rating over a specified temperature range. It
requires the thermal model and matching operating conditions. No lifetime
extrapolation is performed.
An optional `endurance.maximum_rated_voltage_v` and `voltage_scope_basis`
bound the forward voltage covered by the endurance rating. Service-hour
comparison requires the declared voltage to fit that scope.

For series capacitor members, `capacitance_tolerance_fraction` and
`capacitance_tolerance_basis` optionally bind the native nominal value to the
effective capacitance bounds. Nominal bounds and their basis are required.
The nominal value times one minus or plus tolerance must fit the effective
interval. Voltage bias, temperature and ageing effects must be included in the
reviewed effective bounds separately.

The calculated ideal series-sharing voltage must also fit each member's
`maximum_expected_voltage_v`. This consistency check is separate from the
working-rating utilization check and requires matching native stack evidence.
For a reviewed DC balancing network, the ideal resistor-divider voltage bound
must also fit the member's declared forward stress. Leakage-adjusted bounds
require their own reviewed leakage scope.

The checker does not calculate the expected stress from rail names, infer the
part's rating from its value, or validate the datasheet, operating conditions,
source envelope, transient/ripple stress, temperature derating, lifetime, or
component behavior. A passing ratio only confirms that the recorded inputs
satisfy the recorded limit. It is not a part-selection or release approval.

## Check mapped component power-rating margins

Use `component_power_ratings` when a project has an exact component's sourced
power rating, reviewed thermal derating conditions, and a reviewed maximum
dissipation envelope. This section does not calculate device losses or
temperature derating. Each entry binds the exact symbol, footprint, `PART_ID`,
two native pins and their nets, source-rated power, reviewed derated allowable
power, maximum expected dissipation, and project-selected utilization limit.

```json
{
  "component_power_ratings": {
    "mode": "required",
    "basis": "Reviewed resistor loss and thermal limits",
    "requirements": [
      {
        "id": "current-sense-resistor",
        "reference": "R1",
        "expected_symbol": "Device:R",
        "expected_footprint": "Resistor_SMD:R_0603_1608Metric",
        "expected_part_id": "RES-SENSE-0603",
        "pins": ["R1.1", "R1.2"],
        "nets": ["SENSE_P", "SENSE_N"],
        "rated_power_w": 0.125,
        "derated_allowable_power_w": 0.08,
        "maximum_expected_power_w": 0.04,
        "maximum_utilization_fraction": 0.8,
        "rating_source": "Exact part datasheet, power rating table",
        "rating_conditions": "Datasheet board and ambient conditions",
        "derating_basis": "Reviewed derating curve and project thermal conditions",
        "stress_basis": "Reviewed worst-case current, tolerance, and duty-cycle calculation"
      }
    ]
  }
}
```

The analyzer compares `maximum_expected_power_w / derated_allowable_power_w`
with the project-selected fraction; equality passes. It checks that the
derated allowable power does not exceed the source-rated power. A mismatched
reference, DNP state, symbol, footprint, `PART_ID`, pin inventory, or pin/net
assignment fails its identity or topology check and leaves utilization
`NOT_APPLICABLE`. The current schema covers exact two-pin components; arrays
and multi-pin packages need a separate per-element loss model.

An optional `thermal_budget` compares steady-state component temperature with
an authored limit. Supply `maximum_ambient_c`, `maximum_component_c`,
`thermal_resistance_c_per_w`, and `thermal_model_basis`. The calculation uses
ambient plus maximum expected power times thermal resistance. The basis must
identify the applicable mounted thermal path and operating conditions. Equality
passes. This model excludes transient heating and thermal coupling unless the
project's reviewed bounds already account for them.

An optional `resistive_stress` checks that the declared power envelope covers
the square of `maximum_current_a_rms` times `maximum_resistance_ohm`.
Supply `current_basis` and `resistance_basis` with the bounds. Include
tolerance and temperature in the resistance review where applicable. This
conservative comparison covers resistive dissipation for the stated RMS
current and resistance model. It does not establish pulse-energy capability.

An optional `pulse_budget` supplies maximum pulse power and duration, the
reviewed rating duration, allowable pulse power and energy, and rating and
pulse bases. The checks compare duration, peak power and rectangular pulse
energy with the stated limits. Power and energy are left unassessed when the
duration exceeds the rated duration. The project must establish applicability
to the waveform, repetition rate, temperature and mounting conditions.

An optional `transient_thermal` compares initial temperature plus pulse power
times reviewed thermal impedance against the component temperature limit.
For repeated pulses, add `periodic` with `minimum_valid_period_s`,
`maximum_valid_duration_s`, `maximum_peak_impedance_c_per_w`, and `basis`.
The bound must cover the pulse budget and repetition period. Its basis must
establish peak impedance for the actual mounting and pulse train.
Set the derating curve's `thermal_reference` to `component-peak` to require
its evaluation temperature to cover the applicable transient peak. This
requires a reviewed transient thermal model. An unavailable impedance scope
leaves the temperature link unassessed.

For repetitive rectangular pulses, also supply `minimum_repetition_period_s`
and `repetition_basis`. The additional check compares peak power times duration
divided by minimum period with the declared average power envelope. Include
other dissipation in the reviewed envelope separately. The period must be at
least the pulse duration. Repetitive pulse rating applicability still requires
review of the component specification.

The project owns the accuracy of rated and allowable power, temperature
conditions, derating basis, and worst-case dissipation calculation. The
analyzer does not derive power from rail names, net topology, current, duty
cycle, or component value; it does not validate the cited sources, thermal
layout, board temperature, transients, lifetime, or physical component
behavior. A passing ratio confirms only the authored numeric comparison.
Omit the section when no scope is claimed, or mark it pending/not applicable
when that decision is part of project review.

## Check mapped connector contact-current margins

Use `connector_contact_ratings` when a project has reviewed maximum current
for specific contacts and an exact connector contact rating under stated
conditions. Each entry binds the connector reference, symbol, footprint,
`PART_ID`, complete native pin inventory, and each rated pin's function and
net. The project records the source rating, conditions, reviewed derated
allowable current, maximum expected current on that individual contact, the
load and derating bases, and an accepted utilization fraction.

Each requirement may include `loaded_contact_populations` with an `id`,
`contact_ids`, `minimum_ambient_c`, `maximum_ambient_c`, `population_basis`,
and `limits`. Each limit records `minimum_loaded_contacts`,
`maximum_loaded_contacts`, ambient bounds, `allowable_current_per_contact_a`,
and `basis`. The selected count must have continuous ambient coverage.
Every applicable limit bounds each selected contact's reviewed maximum load.
The population and thermal table must reflect the actual installation and wire
conditions. This check does not derive temperature rise or infer loaded pins.
When configured, populations must collectively cover every contact with nonzero
load. `maximum_utilization_fraction` optionally reserves margin against each
thermal limit and defaults to 1.

```json
{
  "connector_contact_ratings": {
    "mode": "required",
    "basis": "Reviewed input-connector contact allocations",
    "requirements": [
      {
        "id": "input-connector",
        "reference": "J1",
        "expected_symbol": "Connector_Generic:Conn_01x02",
        "expected_footprint": "Synthetic:Header_1x02",
        "expected_part_id": "SYNTHETIC-HEADER-2P-3A",
        "native_pin_numbers": ["1", "2"],
        "contacts": [
          {
            "id": "input-current",
            "pin_number": "1",
            "expected_function": "Pin_1",
            "expected_net": "CONTACT_CURRENT",
            "rated_current_a": 3.0,
            "derated_allowable_current_a": 2.0,
            "maximum_expected_current_a": 1.5,
            "maximum_utilization_fraction": 0.8,
            "rating_source": "Exact connector datasheet, contact table",
            "rating_conditions": "Datasheet ambient, wire gauge, and loaded-contact count",
            "derating_basis": "Reviewed derating for the assembly conditions",
            "load_basis": "Reviewed worst-case allocation to this contact"
          }
        ]
      }
    ]
  }
}
```

The checker compares each authored maximum current with that contact's
derated allowable current; equality at the project utilization limit passes.
It does not split a net's total load among multiple contacts. A mismatched
connector identity, population, full pin inventory, pin function, or net
assignment fails the matching check and leaves the current comparison
`NOT_APPLICABLE`.

An individual contact can also include a reviewed `voltage_limit`. For example

```json
{
  "voltage_limit": {
    "reference_pin_number": "2",
    "expected_reference_net": "GND",
    "rated_voltage_v": 30,
    "allowable_voltage_v": 20,
    "maximum_expected_voltage_v": 16,
    "maximum_utilization_fraction": 0.8,
    "rating_basis": "Exact connector voltage specification",
    "conditions": "Reviewed DC operating conditions",
    "load_basis": "Maximum absolute contact-to-return voltage"
  }
}
```

The reference must be a distinct native pin on the same connector and must
match the authored net. The maximum absolute voltage is compared with the
allowable voltage times the utilization fraction, including equality. The
optional `expected_reference_function` also binds the reference pin's native
function, for example `GND`. The
project supplies the applicable voltage rating and conditions. This check
does not establish creepage, clearance, transients, or insulation suitability.

For a reviewed connector-wide or contact-bank limit, add `current_groups` to
the connector entry. Each group references two or more distinct contact IDs.
The checker sums their authored maximum currents and compares the sum with
`allowable_total_current_a` times `maximum_utilization_fraction`. For example

```json
{
  "current_groups": [
    {
      "id": "input-bank",
      "contact_ids": ["input-current", "return-current"],
      "rated_total_current_a": 4.0,
      "allowable_total_current_a": 3.0,
      "maximum_utilization_fraction": 0.8,
      "rating_source": "Reviewed connector total-current specification",
      "rating_conditions": "Reviewed ambient and loaded-contact count",
      "derating_basis": "Reviewed assembly conditions",
      "load_basis": "Sum of maximum allocations for this rated group"
    }
  ]
}
```

Both contact IDs must have their own contact entries. The allowable total
cannot exceed the recorded source-rated total. The sum is conservative
when individual maxima cannot occur simultaneously. Group membership and the
applicable rating conditions require project review. A mismatched connector
or group contact assignment leaves the group comparison `NOT_APPLICABLE`.

For contacts explicitly assigned to the same net, a group can also declare
`required_parallel_current_a` and `parallel_current_basis` together. The
required load must fit the sum of each contact's smaller authored maximum
current and derated allowance times its utilization limit. The check provides
a necessary envelope only. Unequal current sharing and simultaneous loading
require independent review.

The same parallel demand is also compared directly with the reviewed bank
allowance times its utilization limit. A sufficient sum of individual contact
bounds cannot override a lower bank rating.

To check a reviewed simultaneous operating point, add `parallel_allocation`
with a `basis` and a `contacts` array of `contact_id` and `current_a` entries.
Every group contact must appear exactly once. The allocation must sum exactly
to the declared parallel demand, and each allocated current must fit that
contact's permitted bound. For example, a 1.4 A demand can be allocated as
0.7 A on each of two contacts. An allocation of 0.9 A and 0.5 A fails if the
first contact's bound is 0.8 A. Record the evidence for the simultaneous
allocation in `basis`. The checker does not establish that the circuit
actually shares current as authored.

For a reviewed single-contact-open requirement, add `open_contact_scenarios`
to the group. Each entry names an `open_contact_id`, a `required_current_a`, a
scenario `basis`, and an `allocation` with its own basis and surviving contacts.
The allocation must cover every other group contact exactly once. The checker
compares the surviving currents and the group allowance against the scenario
demand. A reduced demand requires `load_shedding_basis` describing the reviewed
load-shedding decision.
Only explicitly listed scenarios are checked. The result does not establish
that the circuit maintains operation after a contact opens.
Set `require_all_single_open_scenarios` to `true` to require a scenario for
every group contact. Missing scenarios then fail the coverage check.

Set `require_single_open_capacity` to screen unchanged demand after the
worst single contact loss. Set `open_contact_capacity_loss_count` to an integer
of at least two and less than the group size to screen multiple losses.
Both require `required_parallel_current_a` and `parallel_current_basis`.
These screens establish necessary capacity only.

For reviewed simultaneous losses, add `multiple_open_scenarios` with
`open_contact_ids`, `required_current_a`, `basis`, and an `allocation` covering
every survivor. Reduced demand also requires `load_shedding_basis`. Each
distinct loss set is checked independently.
Set `required_multiple_open_scenario_size` to require every loss combination
of that size. The size must leave at least one surviving contact.

This contract does not calculate contact rating, derating, current sharing,
wire or cable limits, PCB track/plane/via capacity, physical continuity, or
temperature rise. It cannot prove the assembly follows the cited datasheet
conditions. Project owners must source and review every numeric input; the
result only compares those recorded inputs against the recorded limit. Mark
the section pending or not applicable when that decision belongs in project
review.

## Check MOSFET terminal stress across required states

Use `mosfet_stress` when an owner has reviewed the operating states and voltage
envelopes for an exact three-pin MOSFET. Each requirement binds the fitted
symbol, footprint, `PART_ID`, drain/gate/source pin numbers, native pin
functions, and expected nets. Each required state supplies a minimum and
maximum potential for all three terminal nets. The owner also records the
MOSFET's sourced maximum VDS/VGS ratings and an accepted utilization fraction.
A contract can cover multiple MOSFETs; each device keeps its own exact pin and
net mapping while state intervals are keyed by their authored net names.

```json
{
  "mosfet_stress": {
    "mode": "required",
    "basis": "Reviewed switch operating states and MOSFET absolute ratings",
    "required_states": ["off", "on"],
    "states": [
      {
        "id": "off",
        "net_potentials": {
          "D_NET": {"minimum_v": 0.0, "maximum_v": 0.0},
          "G_NET": {"minimum_v": 0.0, "maximum_v": 0.0},
          "S_NET": {"minimum_v": 0.0, "maximum_v": 0.0}
        }
      },
      {
        "id": "on",
        "net_potentials": {
          "D_NET": {"minimum_v": 47.0, "maximum_v": 49.0},
          "G_NET": {"minimum_v": 9.0, "maximum_v": 11.0},
          "S_NET": {"minimum_v": -0.5, "maximum_v": 0.5}
        }
      }
    ],
    "requirements": [
      {
        "id": "main-switch",
        "reference": "Q1",
        "expected_symbol": "Device:Q_NMOS_GDS",
        "expected_footprint": "Package_TO_SOT_THT:TO-220-3_Vertical",
        "expected_part_id": "EXACT-MOSFET-MPN",
        "drain_pin": "Q1.1",
        "drain_function": "D",
        "drain_net": "D_NET",
        "gate_pin": "Q1.2",
        "gate_function": "G",
        "gate_net": "G_NET",
        "source_pin": "Q1.3",
        "source_function": "S",
        "source_net": "S_NET",
        "rated_maximum_vds_v": 60.0,
        "rated_maximum_vgs_v": 20.0,
        "maximum_utilization_fraction": 0.8,
        "rating_source": "Exact MOSFET datasheet, absolute maximum ratings table",
        "rating_conditions": "Datasheet conditions reviewed for this application",
        "stress_basis": "Reviewed steady-state voltage bounds for off and on states"
      }
    ]
  }
}
```

For interval bounds D=[Dmin,Dmax] and S=[Smin,Smax], the analyzer uses
`max(abs(Dmin-Smax), abs(Dmax-Smin))`; it applies the same calculation to G-S.
This is a conservative bound when terminal intervals are independent. Every
required state must be declared and provide all three terminal-net intervals;
missing state or potential coverage fails that authored requirement. VDS and
VGS are calculated independently when their own terminal-pair intervals are
present, so a missing drain interval can leave a valid G-S comparison
available. Stress is not calculated if native identity, DNP population, exact
three-pin inventory, pin functions, or pin/net assignments do not match.

For asymmetric limits, a requirement may also provide `signed_vds_rating`
or `signed_vgs_rating` with `minimum_v`, `maximum_v`, and a reviewed
`basis`. Limits must straddle zero. The signed comparison uses
`[positive_min - source_max, positive_max - source_min]` and includes both
boundaries. The existing absolute rating and utilization checks still apply
independently. Missing pair evidence leaves the signed check unavailable.

An optional `expected_pin_electrical_types` tuple supplies native electrical
types in drain, gate, source order. Missing, ambiguous, or changed types
prevent dependent stress comparisons.

The project owns state selection, all interval endpoints, exact part identity,
datasheet source and conditions, and its utilization limit. The analyzer does
not infer voltages from net names or values, predict switching waveforms, or
check gate timing, safe operating area, avalanche, thermal limits, PCB copper,
or device suitability. The current schema supports one native pin each for
drain, gate, and source; multi-pin power packages and Kelvin terminals need an
explicit extension. When the section is declared required, its missing
coverage and over-limit checks participate in the electrical gate. This is
source-bound requirement evidence, not electrical or manufacturing approval.

## Review BJT bases directly connected to output pins

The catalog rule `component.bjt_base_direct_drive` defaults to
`REVIEW` when a supported basic BJT's native base net also contains a fitted
pin whose native electrical type is output-capable (`output`, `power_out`,
`bidirectional`, `tri_state`, `open_collector`, or `open_emitter`). Because
both pins occupy the same native net, the schematic has no series resistor
between those two pins. Review the intended driver and base-current limit.

The rule recognizes only the twelve basic KiCad NPN and PNP pin-order symbols
with complete, unique B/C/E pin functions. It skips DNP devices, custom and
compound symbols, incomplete or ambiguous assignments, and pins without
native output-type metadata. It does not prove that a resistor is required or
missing elsewhere, that the driver lacks internal current limiting, or that
the transistor's operating point is safe. It does not evaluate footprint
mapping, PCB copper, or physical behavior. Projects can override the rule to
`block` or `off`, or ignore an exact reviewed finding.

The exact-version native fixture lane exports a tooling-owned direct-drive
fault and a series-resistor control twice on KiCad 10.0.0 and 10.0.5. It
confirms native B/C/E functions, output pin types, net membership, and repeatable
findings for both NPN and PNP examples. The control remains a schematic
connectivity example; it does not establish resistor sizing or physical
performance.

## Review BJT bases without a visible base-emitter bias resistor

The opt-in catalog rule `component.bjt_base_without_visible_emitter_bias`
defaults to `off`. When enabled, it prompts if an exact supported basic BJT
has complete native base, collector, and emitter roles; the base and emitter
have distinct unambiguous nets; another fitted pin shares the base net; and no
recognized fitted nonzero two-terminal resistor directly spans the base and
emitter nets. A direct output-capable peer is left to
`component.bjt_base_direct_drive`.

This is a review question about a possible off-state path. Push-pull drive,
internal bias, or another topology can make an external resistor unnecessary.
The rule does not determine whether a resistor is required or adequate and
does not evaluate indirect paths, unparsed values, PCB routing, or physical
behavior. It skips unsupported and compound symbols, DNP devices, incomplete
or ambiguous pin data, open bases, and same-net base/emitter assignments.
Projects can set the rule to `review`, promote it to `block`, leave it `off`,
or ignore an exact reviewed finding. Same-net base/emitter assignments have
their own separate review rule.

The synthetic fixtures cover NPN and PNP faults, direct base-emitter resistor
controls, output-drive delegation, DNP and unsupported cases, policy behavior,
and ordering. Digest-pinned native schematic fixtures repeat netlist and ERC
exports on KiCad 10.0.0 and 10.0.5; their source hashes are recorded in the
[fixture README](../tests/fixtures/design_lint/bjt-base-bias-native/README.md).

## Review BJT base and emitter assigned to one net

The opt-in catalog rule `component.bjt_base_emitter_same_net` defaults to
`off`. It prompts when an exact supported basic NPN or PNP symbol has complete
native B/C/E pin roles and its base and emitter pins have one unambiguous
assignment to the same schematic net. Pin functions determine terminal roles;
pin numbers are not assumed.

A shared base/emitter net may intentionally hold the transistor off. This is a
review clue, not a required connection or proof of a defect. The rule skips DNP,
custom or compound devices, incomplete pin evidence, duplicate role metadata,
open pins, and ambiguous assignments. It does not establish PCB continuity,
footprint pin mapping, external circuitry, or physical behavior. Project
policy can enable review, promote it to block, leave it off, or ignore an exact
finding.

Tooling-owned NPN and PNP fault fixtures and a distinct-net control repeat
native netlist and ERC exports on digest-pinned KiCad 10.0.0 and 10.0.5. Source
hashes are recorded in the
[fixture README](../tests/fixtures/design_lint/bjt-be-same-net-native/README.md).

## Review BJT base and collector assigned to one net

The opt-in catalog rule `component.bjt_base_collector_same_net` defaults to
`off`. It prompts when an exact supported basic NPN or PNP symbol has complete
native B/C/E pin roles and its base and collector pins have one unambiguous
assignment to the same schematic net. Pin functions determine terminal roles;
pin numbers are not assumed.

A base/collector tie can be an intentional diode-connected transistor, such as
a current-reference element. This prompt asks for review; it does not label the
topology defective or infer intended behavior. It skips DNP, custom or
compound devices, incomplete pin evidence, duplicate role metadata, open pins,
and ambiguous assignments. It does not establish PCB continuity, footprint pin
mapping, external circuitry, or physical behavior. Project policy can enable
review, promote it to block, leave it off, or ignore an exact finding.

Tooling-owned NPN and PNP fault fixtures and a distinct-net control repeat
native netlist and ERC exports on digest-pinned KiCad 10.0.0 and 10.0.5. Source
hashes are recorded in the
[fixture README](../tests/fixtures/design_lint/bjt-bc-same-net-native/README.md).

## Require an authored RS-485 topology

The `bus.rs485_data_direction_label_mismatch` review heuristic checks a fitted
transceiver with one native D/DI driver-data input and one R/RO receiver-data
output against explicit UART/USART TX/RX labels on the same channel. It can
prompt when those directions disagree, but does not determine which UART
endpoint is intended or verify the differential bus topology. The default is
`review`; projects may use `block`, `off`, or exact finding ignores through the
design-lint policy.

See the [synthetic fault/control fixture record][rs485-data-fixture] for
source hashes and reproduction details.

The configurable `bus.rs485_data_input_output_same_net` heuristic separately
reviews a fitted RS-485 transceiver whose native D/DI driver input and R/RO
receiver output are assigned to one exact schematic net. It requires an
explicitly RS-485-specific component identity, complete pin inventory, and
unique assignments, so generic D/R functions on unrelated ICs are outside its
scope. A shared net may be intentional for echo or single-wire operation; the
default is `review`, and the rule does not infer the required transceiver mode
or PCB continuity. See the
[fixture README](../tests/fixtures/design_lint/rs485-data-same-net/README.md).

The configurable `bus.rs485_generic_connector_pair_review` rule asks whether
generic connector contacts on both exact line nets of an explicitly identified
RS-485 transceiver have a reviewed pinout. It requires complete native
connector and endpoint inventories and distinct A/B assignments. A current
source-matched A/B pin map or `NOT_APPLICABLE` disposition suppresses the
prompt. The check does not infer connector purpose, common return or supply
intent, off-board wiring, or PCB copper. Its default is `review`; see the
[synthetic fixture record](../tests/fixtures/design_lint/rs485-generic-connector-native/README.md).

When the reviewed bus design identifies the duplex arrangement and local
electrical strategy, record each differential pair, endpoint pin map,
termination, and bias decision in the project's `tests/electrical.json`
contract. This two-wire example uses a fitted local termination and local
bias, while recording the remote endpoint as external:

```json
{
  "rs485": {
    "mode": "required",
    "basis": "Reviewed transceiver data sheet, cable, and system topology",
    "buses": [
      {
        "id": "fieldbus",
        "basis": "Reviewed two-wire half-duplex interface",
        "topology": "two_wire_half_duplex",
        "pairs": [
          {
            "id": "shared",
            "basis": "Transceiver and connector signal pinout",
            "purpose": "bidirectional",
            "line_1_net": "RS485_A",
            "line_2_net": "RS485_B",
            "terminations": [
              {
                "id": "local-end",
                "basis": "Board is a reviewed bus endpoint",
                "topology": "direct",
                "resistors": [
                  {
                    "reference": "R10",
                    "symbol": "Device:R",
                    "footprint": "Resistor_SMD:R_0603_1608Metric",
                    "first_net": "RS485_A",
                    "second_net": "RS485_B",
                    "minimum_ohms": 117,
                    "maximum_ohms": 123
                  }
                ]
              },
              {
                "id": "remote-end",
                "basis": "Remote endpoint is a separately reviewed assembly",
                "topology": "external"
              }
            ],
            "bias": {
              "mode": "local",
              "basis": "Reviewed board-level idle-bus bias requirement",
              "pull_up": {
                "reference": "R11",
                "symbol": "Device:R",
                "footprint": "Resistor_SMD:R_0603_1608Metric",
                "bus_net": "RS485_A",
                "rail_net": "+5V_BIAS",
                "minimum_ohms": 600,
                "maximum_ohms": 750
              },
              "pull_down": {
                "reference": "R12",
                "symbol": "Device:R",
                "footprint": "Resistor_SMD:R_0603_1608Metric",
                "bus_net": "RS485_B",
                "rail_net": "GND_BUS",
                "minimum_ohms": 600,
                "maximum_ohms": 750
              }
            }
          }
        ],
        "endpoints": [
          {
            "id": "transceiver",
            "kind": "transceiver",
            "reference": "U1",
            "symbol": "Vendor:Rs485Transceiver",
            "footprint": "Package_SO:SOIC-8",
            "pins": [
              {"role": "bus_line_1", "pair_id": "shared", "pin": "U1.6", "net": "RS485_A"},
              {"role": "bus_line_2", "pair_id": "shared", "pin": "U1.7", "net": "RS485_B"},
              {"role": "driver_input", "pin": "U1.4", "net": "UART_TX"},
              {"role": "receiver_output", "pin": "U1.1", "net": "UART_RX"},
              {"role": "driver_enable", "pin": "U1.3", "net": "RS485_DE"},
              {"role": "receiver_enable", "pin": "U1.2", "net": "RS485_RE_N"},
              {"role": "reference", "pin": "U1.5", "net": "GND_BUS"}
            ]
          },
          {
            "id": "bus-connector",
            "kind": "connector",
            "reference": "J1",
            "symbol": "Connector_Generic:Conn_01x03",
            "footprint": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
            "pins": [
              {"role": "bus_line_1", "pair_id": "shared", "pin": "J1.1", "net": "RS485_A"},
              {"role": "bus_line_2", "pair_id": "shared", "pin": "J1.2", "net": "RS485_B"},
              {"role": "reference", "pin": "J1.3", "net": "GND_BUS"}
            ]
          }
        ],
        "external_peers": ["Remote transceiver pin map is maintained with the remote assembly"]
      }
    ]
  }
}
```

The numbers and pin names above are synthetic examples, not recommended values
or universal RS-485 rules. Replace them with the reviewed vendor pinout and
project topology. For four-wire full-duplex buses, declare separate
`board_to_peer` and `peer_to_board` pairs. A split termination uses two
resistor paths, each from one line to the same authored midpoint net. External
termination may list `expected_dnp_resistors` to check that optional local
parts remain DNP. The bias mode can instead be `remote`, `internal_failsafe`,
or `not_required`, each with its reason or authored basis. Internal fail-safe
behavior remains a project declaration: netlist evidence verifies the local
transceiver identity and mapped pins, not its data-sheet feature.

The electrical analysis compares exact endpoint symbol/footprint identity,
mapped pin/net assignments, fitted state, and the inclusive nominal resistor
ranges with the current source-bound native netlist from the version-pinned
KiCad 10 export path. Retained evidence replays the same checks. The result can
catch a changed or DNP declared return pin, pair line, termination resistor,
or local bias path. External peers, remote termination/bias, and internal
fail-safe claims remain unverified or `NOT_APPLICABLE` in the local netlist.
Keep the section `pending` while the topology is under review; use
`not_applicable` when no RS-485 interface requires this map. Older contracts
without `rs485` make no RS-485 topology claim.

This is a schematic pin/netlist check. It does not prove that termination is
at a physical bus end, cable impedance, transceiver feature claims, resistor
tolerance or power rating, common-mode range, timing, polarity conventions,
PCB copper continuity, split-midpoint capacitor behavior, galvanic isolation,
or off-board wiring. It does not choose universal termination or bias values.
For topology and device-specific decisions, follow the selected transceiver
data sheet and the project's cable/system design; see
[ADI AN-960](https://www.analog.com/en/resources/app-notes/an-960.html) and the
[TI RS-485 Design Guide](https://www.ti.com/lit/an/slla272d/slla272d.pdf) for
examples of the design considerations.

## Record power source and load pin membership

The `power` section budgets the reviewed load currents and simulation cases.
Each rail can additionally specify `continuous_limit_w` or `peak_limit_w`.
Supply `maximum_power_voltage_v` and `power_limit_basis` with either limit.
The check multiplies simultaneous current bounds by the maximum reviewed voltage.
The voltage must be at least the nominal rail voltage.
Set `peak_power_duration_limit_s` with a continuous watt limit to bound the
time simultaneous startup demand exceeds that limit. Sustained overload fails
the duration check as well.
Add `power_connectivity` when the project also needs a pin-level regression
for which declared sources and loads belong to each schematic rail:

```json
{
  "power_connectivity": {
    "mode": "required",
    "basis": "Reviewed supply tree and populated board options",
    "rails": [
      {
        "id": "supply",
        "basis": "Unregulated board input rail",
        "net": "VIN_IN",
        "source_groups": [
          {
            "id": "approved-inputs",
            "basis": "Either reviewed connector can provide the external supply",
            "selection": "any",
            "endpoints": [
              {
                "id": "barrel-input",
                "reference": "J1",
                "symbol": "Connector:BarrelJack",
                "footprint": "Connector_BarrelJack:BarrelJack_Horizontal",
                "pins": ["J1.1"]
              },
              {
                "id": "terminal-input",
                "reference": "J2",
                "symbol": "Connector_Generic:Conn_01x02",
                "footprint": "Connector_Generic:TerminalBlock_1x02_P5.08mm",
                "pins": ["J2.1"]
              }
            ]
          }
        ],
        "loads": [
          {
            "id": "load",
            "basis": "Budgeted input-stage load endpoints",
            "endpoints": [
              {
                "id": "regulator-input",
                "reference": "U1",
                "symbol": "Vendor:Regulator",
                "footprint": "Package_SO:SOIC-8",
                "pins": ["U1.1"]
              },
              {
                "id": "voltage-monitor",
                "reference": "U2",
                "symbol": "Vendor:VoltageMonitor",
                "footprint": "Package_SOT:SOT-23-5",
                "pins": ["U2.1"]
              }
            ]
          }
        ]
      }
    ]
  }
}
```

The source groups state required component endpoints and population choices.
With `selection: "all"`, every listed source endpoint must be fitted and
assigned to the named net. With `selection: "any"`, at least one listed
alternative must match; this is useful for reviewed mutually exclusive input
connectors. Every listed load group and endpoint is required. If the same
contract has a configured `power` budget, rail IDs and the complete set of
budget load IDs must match the connectivity map so a load cannot silently drop
out of the pin map. The example is synthetic and makes no voltage or current
recommendation.

The check compares exact symbol/footprint identity, DNP state, and declared pin
membership in the current source-bound KiCad 10 netlist. It names expected
sources and loads from the reviewed contract; it does not infer their role
from a symbol or a net name. It cannot prove that an external source or load
exists, verify physical current direction, identify omitted devices that were
never declared, verify the voltage/current rating,
sequencing, protection, regulator behavior, or copper path, or decide whether
ERC findings are acceptable. Continue to run ERC and review the complete supply
tree. Keep the section `pending` until the source/load map is reviewed; use
`not_applicable` when this map is not relevant. Older contracts without
`power_connectivity` make no pin-level source/load membership claim.

An endpoint can optionally declare `pin_signatures` for individual listed
pins. Each entry names `pin` and at least one of `function` or
`electrical_type`. For example, a synthetic endpoint with
`pins: ["U1.1"]` may include
`pin_signatures: [{"pin": "U1.1", "function": "VIN", "electrical_type": "power_in"}]`.
The check compares native function names exactly and electrical types
case-insensitively.
Missing or ambiguous metadata fails the comparison. Shared direct and series
requirements must agree on any jointly specified signature.

For a direct rail, set `power_connectivity.rails[].require_pcb_copper` to
true in the electrical analysis. The native PCB check requires a single
copper component satisfying all required source groups and loads. An `any`
source group may use one fitted alternative in that component. Each listed
endpoint must have all its pins connected. Net ties and component conduction
are not inferred. The check requires an authoritative PCB and source-bound
native evidence. Current probe schema 18 is required. Ambiguous stacked pads
leave continuity unproven.

## Require a mapped series power path

Use `design_lint.power_path_map` when a reviewed supply-tree requirement crosses
one or more fitted two-terminal parts, such as a fuse or ferrite bead. A direct
same-net source/load requirement belongs in `power_connectivity`; this map is
for a named chain of components between distinct nets. It records the intended
relationship without asking a naming heuristic to guess which parts conduct
power:

```json
{
  "design_lint": {
    "power_path_map": {
      "basis": "Synthetic reviewed input-power tree",
      "paths": [
        {
          "id": "input-to-controller",
          "basis": "Synthetic schematic requirement for a fitted input bead",
          "start": {
            "reference": "J1",
            "pin": "J1.1",
            "symbol": "Synthetic:PowerInput",
            "footprint": "Synthetic:Conn2",
            "net": "VIN"
          },
          "end": {
            "reference": "U1",
            "pin": "U1.3",
            "symbol": "Synthetic:Controller",
            "footprint": "Synthetic:QFN",
            "net": "VIN_FILTERED"
          },
          "elements": [
            {
              "reference": "FB1",
              "symbol": "Device:FerriteBead",
              "footprint": "Synthetic:0603",
              "side_a_pin": "FB1.1",
              "side_b_pin": "FB1.2",
              "side_a_net": "VIN",
              "side_b_net": "VIN_FILTERED",
              "value": "Reviewed bead value",
              "part_id": "REVIEWED-BEAD-001"
            }
          ]
        }
      ]
    }
  }
}
```

Set path-level `require_pcb_copper` to true to require native PCB copper
between each adjacent pair of mapped pins on the same net. The electrical
analysis captures the pinned KiCad PCB snapshot and checks fitted footprints,
net assignments, and physical connectivity. Each component separates two spans.
Missing or stale evidence and ambiguous stacked pads cannot pass. This option
requires an authoritative PCB project and a configured electrical analysis.
Copper continuity does not establish current capacity or component conduction.

Set `review_reverse_diode_bypass` to review an additional fitted supported
diode facing opposite a mapped series diode. The screen identifies a possible
reverse-blocking bypass across that element. It requires an authored diode
direction and does not establish actual reverse leakage or blocking voltage.

Set path-level `review_parallel_diodes` to review additional fitted supported
diodes directly across a mapped diode in the same authored forward direction.
At least one element must declare `entry_diode_role`. Opposite-direction and
DNP parts do not trigger this screen. It does not establish current sharing.

For a supported `Device:D` or `Device:D_Schottky` element, set
`entry_diode_role` to `anode` or `cathode` to require the native A/K terminal
functions to agree with the ordered path. Missing or ambiguous terminal roles
produce a review. This checks the authored direction and native pin mapping;
it does not establish forward voltage, current capacity, or reverse blocking.

An optional path-level `forbidden_bypass_references` array names two-terminal
parts that must not directly bridge the start and end nets or any contiguous
span of mapped elements. A fitted listed
part bridging both nets produces a review; incomplete pin evidence also
produces a review. An absent or DNP listed part does not bridge the path.
The optional path-level `review_low_resistance_bypass` flag also reviews fitted
exact `Device:R` parts of at most 1 ohm directly across the endpoint nets
or across any contiguous span of mapped elements.
It defaults to false and avoids duplicate findings for explicitly forbidden
references. It requires two assigned native pins numbered 1 and 2.
Custom symbols are outside this check. Set
`low_resistance_bypass_max_parts` to 2 or 3 to also review simple resistor
chains with total resistance at most 1 ohm. The default is one part. Set
`low_resistance_bypass_max_ohms` to a stricter limit between 0 and 1 ohm.
With direct-only review enabled, `low_resistance_bypass_parallel_direct=true`
compares the equivalent resistance of fitted direct bridges. Unknown or
incomplete branches prompt review.
A fitted resistor chain with an unparseable value prompts review when its
known resistance remains within the bound. Its actual resistance is unknown.
Chains may use intermediate nets; paths through mapped components are excluded. A named
forbidden part can still appear in a multi-part chain; only duplicate direct
findings are suppressed.
Neither check establishes conduction through a part.

The map checks exact symbol and footprint identity, native pin inventory,
fitted state, and every declared pin's net. Ordered elements must form a
continuous chain with distinct nets. Optional element `value` and `part_id`
compare the exact native value and the case insensitive PART_ID when supplied.
Elements also accept `side_a_function`, `side_b_function`,
`side_a_electrical_type`, and `side_b_electrical_type` to compare native pin
metadata. This can distinguish reversed polarized contacts when the symbol
provides distinct functions. Endpoints accept an optional exact `value`.
Omitting these fields preserves
the previous map digest and leaves those fields unconstrained. The check does
not verify rating, infer applicability, prove conduction or electrical
suitability, discover additional paths, or validate PCB copper. A schematic
pass is not proof of a physical supply path. Findings default to `review`; set
`power.mapped_series_path_mismatch` to `block` or `off` only with a project
reason, or record an exact fingerprint ignore for a reviewed exception.

## Require a project-authored IC decoupling minimum

Use `design_lint.ic_decoupling_map` when a reviewed electrical requirement sets
a minimum total nominal capacitance for one exact IC power pin. The map names
the IC identity, supply and return nets, every capacitor counted toward the
minimum, and the source basis. No required IC, rail, capacitor, or threshold is
inferred from a design:

```json
{
  "design_lint": {
    "ic_decoupling_map": {
      "schema_version": "1",
      "requirements": [
        {
          "id": "controller-vdd-decoupling",
          "basis": "Example only; replace with the reviewed source and requirement",
          "ic_reference": "U1",
          "expected_ic_value": "Synthetic controller",
          "expected_ic_symbol": "Synthetic:Controller",
          "expected_ic_footprint": "Synthetic:QFN",
          "power_pin": "U1.1",
          "power_net": "+3V3",
          "return_net": "GND",
          "minimum_total_capacitance_pf": 100000.0,
          "capacitors": [
            {
              "reference": "C1",
              "expected_symbol": "Device:C",
              "expected_footprint": "Synthetic:0603",
              "power_pin": "C1.1",
              "return_pin": "C1.2"
            }
          ]
        }
      ]
    }
  }
}
```

For each mapped requirement, the check verifies exact component identity,
IC fitted state, power-pin type and assignment, capacitor identity and fitted
state, exact two-pin inventory, passive pin types, and supply/return
assignments. A mapped DNP IC is a stale requirement: it produces `REVIEW` and
does not evaluate the capacitor total. The check parses explicit capacitance
units, sums mapped nominal values in pF, and reviews a total below the authored
inclusive minimum. Stale identity or topology also produces a review before a
capacitance comparison can be relied on. Findings default to `REVIEW`; the
normal rule override and exact-fingerprint ignore lifecycle applies.

The report includes a `mapped_check_runs` entry for this rule. It records the
authored map digest, native netlist digest, requirement count, finding count,
and policy mode. `NOT_CONFIGURED` means no map was supplied. `BLOCKED` means
a configured map lacked a source-bound netlist digest. `EVALUATED` records
execution, including when there are no findings or the rule is off. A quiet
receipt does not establish that every IC supply pin has a requirement.

For ICs already named in the map, `power.ic_decoupling_pin_unreviewed`
reviews additional native power-input pins with recognized supply functions.
Its `mapped_check_runs` receipt records the map and netlist digests, policy
mode, finding count, and execution state, including when no findings are emitted.
Record a requirement for each applicable pin or add an `excluded_pins` entry
with `pin`, `expected_function`, and a reviewed `basis`. A changed function
reopens review. Pin exclusions also reopen when the mapped IC identity changes.
Missing or ambiguous IC pin inventories, missing function names on native
power inputs, and missing electrical types
on recognized supply functions also request review. Unmapped ICs and
unrecognized functions remain outside this heuristic. A supply name alone cannot
establish a decoupling requirement.

When schematic and PCB decoupling maps are both configured, shared component
footprints and pad-to-net declarations must agree. Contradictions are rejected
as invalid policy. The maps may cover different subsets of components.
Set `pcb_decoupling_map.require_schematic_match` to require each PCB supply
and return pad and each capacitor pad pair to appear in the same schematic
requirement. The schematic map must then specify `return_pin`. This is an
opt-in policy validation of the authored maps; native copper checks still run
independently. The default is false.
Set `require_schematic_coverage` to additionally require every schematic
decoupling supply and capacitor pair in the PCB map. This implies the matching
check. Multi-capacitor banks must use PCB selection `all` when coverage is
required. Shared capacitor placement limits still follow the PCB map.

Set `review_all_ics` on the map to also review fitted numeric U/IC references
absent from the map. Add `excluded_ics` entries with `reference`,
`expected_symbol`, `expected_footprint`, at least one of `expected_value` and
`expected_part_id`, and a
reviewed `basis` for devices
that do not require an external decoupling map. Exclusions reopen when the
native identity changes or the component disappears. This inventory heuristic
uses reference prefixes and can include non-IC components.

Each capacitor may specify `retained_capacitance_fraction` between 0 and 1
(exclusive of 0). The check multiplies its nominal value by that authored
fraction before summing. The default is 1. Use a reviewed worst-case factor
for the applicable bias, tolerance and temperature conditions; the tool does
not derive it from a part number or datasheet.

Alternatively, supply `capacitance_bounds` with `tolerance_fraction`,
`bias_fraction`, `temperature_fraction`, and a `basis`. The checker multiplies
these reviewed lower bounds. Use this only when the factors apply sequentially
to the stated operating envelope. A non-default combined retention fraction
cannot be used with separate bounds. Each factor must be greater than zero
and at most one. The basis should identify the part data and conditions.

A mapped capacitor may specify `expected_power_function` and
`expected_return_function` to bind its native pin functions to the reviewed
orientation. A missing or changed function prevents the total from being
assessed. This checks authored pin labels and assignments, which must be
verified against the part datasheet.

The requirement may specify `expected_power_function` to compare the exact
native function of its mapped IC supply pin. Missing or changed functions
prevent the capacitance comparison.

Set `return_pin` to check the exact IC return pin against `return_net`.
The pin must belong to the IC and differ from the supply pin. A missing or
misassigned return prevents the capacitance comparison. The field is optional
and does not infer which IC return pin should be used.
Set `expected_return_function` to also bind the native return-pin function.
This field requires `return_pin`.
`expected_return_type` can additionally require the reviewed native electrical
type (`power_in`, `power_out`, or `passive`). It also requires `return_pin`.

The requirement may specify `expected_ic_part_id` to bind the IC supply
requirement to the exact native `PART_ID`. A missing or different ID prevents
the capacitance comparison.

A mapped capacitor may also specify `expected_part_id`. When set, the native
component `PART_ID` must match exactly before its capacitance counts. This
keeps reviewed operating bounds tied to the intended part. The tool does not
verify the part data or approve a substitute.

For an exact capacitor part, optional `voltage_envelope` compares
`maximum_expected_voltage_v` against `rated_working_voltage_v` times
`maximum_utilization_fraction` (greater than zero and at most one). Supply
`rating_basis` and `stress_basis` for the reviewed conditions. The expected
part ID is required with this envelope. An exceeded limit produces review and
prevents the total from being relied on. The tool does not derive transient
stress or the rating from the schematic.

The example values are synthetic and are not design guidance. The check does
not choose a universal capacitor value, discover missing map entries, validate
the source requirement, derive tolerance or DC-bias derating, evaluate voltage
rating or transient response, check PCB placement, or prove copper/return-path
continuity. Pair it with the separate PCB decoupling and return-path checks
where those requirements apply.

## Require mapped power-sequence dependencies

Use `design_lint.power_sequence_map` when an approved requirement says one
regulator's power-good signal must control another rail's enable pin. This is
an opt-in source-to-schematic comparison; it does not infer a sequence from
pin labels or device families. Keep the source document and page in each
`basis` field so reviewers can trace the requirement.

Each endpoint may also specify `native_function` and
`native_electrical_type` when the reviewed requirement depends on the KiCad
pin metadata. These are exact native strings. Missing or different metadata
produces a mismatch. Duplicate pin inventories and conflicting reference
spellings cannot establish an endpoint. Omitting the optional fields preserves
the existing map digest.

For a bounded startup review, a predecessor stage may specify `timing` with
`output_valid_latest_ms`, `power_good_earliest_ms`, and a source `basis`.
The dependency may specify `timing` with `propagation_minimum_ms`,
`required_separation_ms`, and its own `basis`. Stage bounds use the same
upstream enable assertion as time zero. The check compares earliest downstream
enable against latest upstream output validity plus the required separation.
Equality passes. The propagation bound must include the complete PG-to-EN
control path, including any firmware delay when applicable. Supply bounds
for the reviewed operating conditions. This calculation does not measure
startup behavior or establish a device's timing limits.

To check a latest-enable deadline, also supply `power_good_latest_ms` on
the predecessor and both `propagation_maximum_ms` and `enable_deadline_ms`
on the dependency. The deadline uses the same upstream enable assertion as
time zero. Equality passes. Incomplete or reversed bounds are rejected.

For a multi-stage deadline, add `path_deadlines` to the map. Each entry names
an ordered, contiguous list of at least two `dependency_ids`, an `id`, a
`latest_enable_ms` deadline and a reviewed `basis`. The time origin is the
first stage's enable assertion. Each predecessor must supply
`power_good_latest_ms` and each dependency must supply
`propagation_maximum_ms`. A local `enable_deadline_ms` remains optional. The bound sums the latest
power-good and propagation times along the named path. Repeated stages and
disconnected paths are rejected. Parallel branches require separate paths.

An optional `earliest_enable_ms` checks the sum of each predecessor’s earliest
power-good time and each dependency’s minimum propagation time. The bound
uses the same time origin and must not exceed `latest_enable_ms`. Equality
passes. This can flag a final stage enabled before a required startup holdoff.

To check a minimum output-valid time, supply
`final_output_valid_min_after_enable_ms`, `earliest_output_valid_ms` and
`earliest_output_valid_basis` together. The check adds minimum final-stage
settling to the earliest path enable. If maximum settling is also supplied,
the minimum cannot exceed it. Equality passes.

An optional `output_valid_deadline_ms` also includes the final stage's
`final_output_valid_max_after_enable_ms`. Supply both fields and an
`output_valid_basis` together. These bounds describe the reviewed serial
model, including control delays, and do not establish measured startup timing.

```json
{
  "path_deadlines": [
    {
      "id": "startup",
      "dependency_ids": ["a-before-b", "b-before-c"],
      "latest_enable_ms": 1.7,
      "earliest_enable_ms": 0.7,
      "basis": "Synthetic startup budget",
      "final_output_valid_max_after_enable_ms": 0.3,
      "output_valid_deadline_ms": 2.0,
      "output_valid_basis": "Synthetic final-stage settling bound"
    }
  ]
}
```

For a reviewed all-of join, add `join_deadlines` with an `id`,
`path_ids`, `latest_enable_ms`, optional `earliest_enable_ms`, and a
reviewed `basis`. The named paths must share their final stage and
arrive through distinct final dependencies. A common first stage is required
unless reviewed root offsets are supplied. The join uses the
maximum of the paths' earliest bounds and the maximum of their latest bounds.
By default times share the first stage's enable assertion. The project must establish
that the controller actually waits for every input. The current endpoint map
represents a single enable pin, so incoming power-good signals must share its
net. A wired all-of arrangement requires independently reviewed output
compatibility and pull-up behavior. The checker does not infer that logic from
a schematic. Separate controller inputs, any-of joins and unmodeled
controller delays require separate analysis.

For independent roots, supply `origins` with a common `event`, reviewed
`basis`, and an `offsets` entry for every path containing `path_id`,
`earliest_ms` and `latest_ms`. These offsets describe each root enable after
the common event. Paths sharing a root must agree on its offsets. Join limits
then use the common event as time zero. Individual path limits retain their
own root-enable origin.

A join can also specify `output_settling_min_ms` with
`output_valid_earliest_ms`, or `output_settling_max_ms` with
`output_valid_latest_ms`. Supply `output_valid_basis` for either pair.
The bounds add final-stage settling to the corresponding all-of enable
arrival. Equality passes. When both settling bounds are supplied they must
be ordered.

An optional `propagation` supplies `minimum_ms`, `maximum_ms` and a reviewed
`basis` for control delay after the last ready input. These bounds are added
before checking enable and output validity. Avoid counting the same delay in
both the input paths and join propagation.

For an open-drain power-good output requiring a direct pull-up, a stage may
also declare `power_good_pullup`. Supply `reference`, `footprint`,
`supply_net`, `minimum_ohms`, `maximum_ohms` and a reviewed `basis`.
An optional `part_id` binds the resistor to its approved identity. The native
netlist must show a fitted Device:R directly between the mapped power-good
net and the named supply. Bounds are inclusive. Omit this requirement for
push-pull outputs or externally supplied pull-ups. The check does not establish
voltage compatibility, rise time, or PCB continuity.

Optional `tolerance_percent` expands the nominal resistance interval for
leakage, sink-current and rise-time calculations. Supply nominal bounds when
using this field. The native value is still compared with the nominal interval.
Omit the field if the supplied interval already includes tolerance.

For an optional static high-state check, add `supply_voltage` to the pull-up
with `minimum_v`, `maximum_v`, `maximum_drop_v`, `source` and `conditions`.
On the dependency add `receiver_voltage` with `high_required_v`,
`absolute_maximum_v`, `source` and `conditions`. The minimum supply less
the reviewed worst-case drop must meet the receiver high threshold. The maximum
supply must stay within its absolute limit. Equality passes. This comparison
does not establish low-state voltage, leakage, rise time or operating conditions.
The supply and receiver bounds require independent review.

For low-state and sink-current checks, add `sink_limits` to the pull-up with
`low_minimum_v`, `low_maximum_v`, `sink_capacity_ma`, `source` and `conditions`.
Add `receiver_low_limits` to the dependency with `absolute_minimum_v`,
`low_maximum_v`, `source` and `conditions`. The check uses maximum supply,
minimum output low and minimum pull-up resistance to bound resistor current.
Review other loads separately and ensure the sink guarantee applies under the
stated operating conditions. This calculation does not model transients.
Sink capacity is checked whenever `sink_limits` is configured, including
when no receiver low limits are supplied.
An optional `low_source_load` with `maximum_source_ma`, `source`, and
`conditions` adds reviewed external current injected into the asserted net
to the resistor current. Include all applicable simultaneous loads.

For a lumped RC estimate, add `rise_time` to the dependency with
`maximum_capacitance_pf`, `initial_minimum_v`, `maximum_rise_us`, `source`
and `conditions`. The check estimates time to the reviewed input high threshold
using maximum resistance and capacitance and minimum effective supply.
A threshold at or above the effective supply is unreachable in this model.
The model assumes a single passive RC and does not establish actual waveforms,
leakage, hysteresis, or propagation delay.

To include a reviewed DC load, add `high_leakage` to the pull-up with
`maximum_sink_ua`, `source`, and `conditions`. The bound represents total
current drawn from the released net. The static high and RC calculations use
minimum supply less the declared drop and maximum resistor drop from this
load. The RC estimate assumes a constant worst-case sink and lumped
capacitance. Review other load behavior and operating conditions separately.

For current injected into the released net, add `high_source_load` with
`maximum_source_ua`, `source`, and `conditions`. The maximum static high uses
maximum supply plus maximum resistance times this current. Supply bounds are
required. The model does not account for active clamps or transients.

For continuous pull-up dissipation, add `resistor_power_limit` with
`allowable_w`, `maximum_utilization_fraction`, `source`, and `conditions`.
This requires supply and sink bounds. The check uses the largest absolute
voltage difference across their endpoints and minimum resistance. Supply a derated
allowance for the reviewed temperature and mounting conditions. Pulse energy
and thermal rise require separate review.

For the asserted-state voltage across the resistor, add
`resistor_voltage_limit` with `allowable_v`, `maximum_utilization_fraction`,
`source`, and `conditions`. This requires the same supply and sink bounds.
The check compares the largest absolute difference between their endpoints
with the derated continuous working-voltage allowance. Transients and pulse
ratings require separate review.

For a falling power-good transition, add `fall_time` to the dependency with
`maximum_capacitance_pf`, `maximum_sink_ohms`, `initial_maximum_v`,
`low_required_v`, `maximum_source_ua`, `maximum_fall_us`, `source`, and
`conditions`. This reviewed resistive sink model includes the pull-up and
simultaneous source current. It checks the low threshold is reachable and
conservatively bounds the transition using maximum capacitance. The model
excludes propagation delay and nonlinear sink behavior.

For a receiver that can be off while the pull-up is energized, add
`power_off_limits` to the dependency with `pullup_maximum_v`,
`receiver_absolute_maximum_v`, `source` and `conditions`. Use simultaneous
worst-case bounds for that state. The comparison flags an exceeded absolute
limit. Optionally add `clamp_current` with `clamp_minimum_v`,
`allowable_injection_ma`, `source` and `conditions`. The check bounds current
through the pull-up using the minimum resistance and reviewed clamp voltage.
This model assumes the pull-up is the only source. It does not establish
clamp behavior, sequencing switch behavior or actual back-powering.

```json
{
  "design_lint": {
    "power_sequence_map": {
      "basis": "Synthetic source page 4, startup dependency table",
      "stages": [
        {
          "id": "rail-a",
          "output": {
            "reference": "U1",
            "pin": "U1.2",
            "symbol": "Synthetic:Regulator",
            "footprint": "Synthetic:SOT23-5",
            "part_id": "SYNTH-REG-A",
            "net": "RAIL_A"
          },
          "power_good": {
            "reference": "U1",
            "pin": "U1.3",
            "symbol": "Synthetic:Regulator",
            "footprint": "Synthetic:SOT23-5",
            "part_id": "SYNTH-REG-A",
            "net": "GOOD_A"
          },
          "enable": null,
          "enable_control": "always_on",
          "basis": "Synthetic source says this upstream stage is always on"
        },
        {
          "id": "rail-b",
          "output": {
            "reference": "U2",
            "pin": "U2.2",
            "symbol": "Synthetic:Regulator",
            "footprint": "Synthetic:SOT23-5",
            "part_id": "SYNTH-REG-B",
            "net": "RAIL_B"
          },
          "power_good": null,
          "enable": {
            "reference": "U2",
            "pin": "U2.1",
            "symbol": "Synthetic:Regulator",
            "footprint": "Synthetic:SOT23-5",
            "part_id": "SYNTH-REG-B",
            "net": "GOOD_A"
          },
          "enable_control": "firmware",
          "basis": "Synthetic downstream regulator enable"
        }
      ],
      "dependencies": [
        {
          "id": "rail-a-before-rail-b",
          "predecessor_stage": "rail-a",
          "successor_stage": "rail-b",
          "signal_net": "GOOD_A",
          "basis": "Synthetic source requires rail A power-good to enable rail B"
        }
      ]
    }
  }
}
```

For a `firmware`-controlled enable, this check can confirm only the schematic
net assignment; it does not inspect firmware behavior. `external` and
`unmodeled` control may be stated without a local enable endpoint, but then
that control path is outside the comparison. If an always-on stage has a
visible enable pin, mapping it checks only its declared schematic net. Cycles
in the declared dependency graph are reported. The linter also finds cycles
where exact mapped stage output nets drive mapped enable pins in a closed
topology, even if those output-to-enable edges are absent from the dependency
list. It skips this inference when a participating stage's mapped endpoints do
not match the native netlist. This remains a review question about topology;
enable polarity, other control paths, and startup behavior are not known.
An absent or incomplete map is not itself a finding, so the requirement still needs owner
review. Findings default to `review`; policy can set them to `block` or `off`,
or record an exact fingerprint ignore for a reviewed exception. No timing
claim is made, and this feature does not establish silicon startup, rail
thresholds, loaded ramp behavior, brownout recovery, firmware state, external
wiring, or PCB copper continuity.

Synthetic fault/control cases cover an open endpoint, an open or DNP element, a
wrong component identity, a mapped-net mismatch, and a two-stage bead/fuse
chain. The CLI and MCP adapters compare the same synthetic retained netlist
evidence. A tooling-owned ferrite-path control and wrong-source-net fault are
exported twice with the digest-pinned KiCad 10.0.0 and 10.0.5 profiles. The
fault keeps `U2.1` assigned to `VLOAD` but assigns `FB1.1` to `GND`; the
project-authored map reports that its expected source-to-load chain differs.
The synthetic `PWR_FLAG` marks the load rail as powered across the ferrite and
is not a physical component. Both fixtures produce zero native ERC errors on
both versions, while only the mapped-path fault receives the lint finding.
Warnings for synthetic library configuration and a one-pin local label remain
on the fixtures. This demonstrates incremental detection over ERC for the
declared map on this synthetic case; it does not establish a field
false-positive rate or prove physical current flow. Separate open-pin unit
cases can also trigger existing generic unconnected-pin checks and are not
counted as this incremental result. See the
[fixture and native regression record](../tests/fixtures/design_lint/power-path-native/README.md).

## Require reviewed reset, enable, and boot-strap connections

Add `control_inputs` when a device data sheet or interface requirement names
control pins whose net, bias, or approved drivers must remain stable. The
contract uses exact component references, symbol and footprint identities,
pin numbers, schematic nets, and KiCad library electrical pin types:

```json
{
  "control_inputs": {
    "mode": "required",
    "basis": "Reviewed controller and supervisor reset requirements",
    "signals": [
      {
        "id": "main-reset",
        "basis": "Controller reset and two approved supervisor sources",
        "signal_net": "RESET_N",
        "driver_policy": "shared_open_drain",
        "driver_basis": "The device documents wired open-drain reset contributors",
        "endpoints": [
          {
            "role": "controlled_input",
            "reference": "U1",
            "symbol": "Vendor:Controller",
            "footprint": "Package_QFN:QFN-16",
            "pin": "U1.1",
            "electrical_type": "input"
          },
          {
            "role": "approved_driver",
            "reference": "U2",
            "symbol": "Vendor:Supervisor",
            "footprint": "Package_SO:SOIC-8",
            "pin": "U2.1",
            "electrical_type": "open_collector"
          },
          {
            "role": "approved_driver",
            "reference": "U3",
            "symbol": "Vendor:Supervisor",
            "footprint": "Package_SO:SOIC-8",
            "pin": "U3.1",
            "electrical_type": "open_collector"
          },
          {
            "role": "external_interface",
            "reference": "J1",
            "symbol": "Connector:DB9",
            "footprint": "Connector:Dsub-9_Male",
            "pin": "J1.9",
            "electrical_type": "passive"
          }
        ],
        "bias": {
          "mode": "local",
          "basis": "Reviewed controller reset pull-up requirement",
          "resistors": [
            {
              "reference": "R1",
              "symbol": "Device:R",
              "footprint": "Resistor_SMD:R_0603_1608Metric",
              "signal_net": "RESET_N",
              "bias_net": "+3V3",
              "direction": "pull_up",
              "minimum_ohms": 9000,
              "maximum_ohms": 11000
            }
          ]
        }
      }
    ]
  }
}
```

For a resistor network, replace or supplement `resistors` with an explicit
`arrays` mapping. Each channel names its signal pin, bias pin and net,
direction, reviewed nominal resistance and accepted range. The array map also
binds the component symbol, footprint, value, optional part ID, and every
otherwise-unmapped native symbol pin:

```json
{
  "mode": "local",
  "basis": "Reviewed reset bias network and resistor-array datasheet",
  "arrays": [
    {
      "reference": "RN1",
      "expected_symbol": "Synthetic:ResistorArray",
      "expected_footprint": "Synthetic:RA4",
      "expected_value": "4x10k",
      "expected_part_id": "SYNTHETIC-ARRAY-10K",
      "basis": "Reviewed channel pinout and nominal resistance",
      "channels": [
        {
          "id": "reset",
          "signal_pin": "RN1.1",
          "bias_pin": "RN1.2",
          "bias_net": "+3V3",
          "direction": "pull_up",
          "nominal_ohms": 10000,
          "minimum_ohms": 9000,
          "maximum_ohms": 11000,
          "basis": "Synthetic reviewed reset channel range"
        }
      ],
      "unmapped_pin_reasons": {
        "RN1.3": "Unused channel is not connected on this board",
        "RN1.4": "Unused channel is not connected on this board"
      }
    }
  ]
}
```

An array may share a bias pin across mapped channels only when those channels
declare the same bias net and direction. Every native array pin must be mapped
or have an explicit reason. Stale identity, DNP state, unaccounted pins, or a
wrong/unconnected channel keeps the heuristic prompt open. The nominal channel
resistance is a project-authored assumption tied to the selected part/value;
the netlist cannot prove the array's internal construction or measured value.

The example is synthetic. Replace all endpoints, pin types, nets, resistor
ranges, and driver decisions with the reviewed device and system requirements.
`driver_policy` is one of `none`, `single`, `shared_open_drain`, or
`reviewed_multiple`. Shared and multiple-driver policies need an authored
review basis. The checker confirms the approved pins remain on the declared
net and that their exported pin types still match. It also reports any
output-capable pin type on that net that is absent from the endpoint list.

For `bias.mode: "local"`, each named conventional fitted two-terminal resistor
must retain its exact symbol, footprint, signal/bias net pair, DNP state, and
inclusive nominal resistance range. A mapped array must retain its exact
component identity, fitted state, complete pin inventory, and mapped channel
net assignments; its nominal resistance range comes from the authored part
review. For `internal`, `external`, or
`not_required`, the contract records the reviewed decision and the bias check
reports `NOT_APPLICABLE`; the native schematic cannot prove those behaviors.
New electrical setup contracts leave `control_inputs` pending until each
control signal is reviewed or explicitly marked not applicable.

The comparison runs against the source-bound native KiCad 10 netlist and is
replayed from retained evidence. KiCad pin electrical types are symbol-library
metadata: they do not identify firmware runtime direction, prove that two
drivers contend, or reveal external device behavior. The check does not infer
requirements from pin names, choose reset polarity or resistor values, verify
resistor tolerance or rating, prove copper continuity or test access, or
validate internal/remote bias. Continue to review ERC, the device data sheet,
the PCB return path, and required first-article tests. Older contracts without
`control_inputs` make no control-signal claim.

## Require reviewed schematic test and service access

Use `test_access` to name rails, programming lines, and factory measurement
nets that need a board-level access point. Each required net names the exact
component pin, symbol, footprint, and exported electrical pin type. `selection`
may be `all` when every listed point is required or `any` for reviewed
alternatives. A net may instead be marked `not_required` with a review basis and
reason, such as a hazardous high-voltage node excluded from routine probing:

```json
{
  "test_access": {
    "mode": "required",
    "basis": "Reviewed service procedure and electrical safety assessment",
    "pcb_accessibility": {
      "mode": "required",
      "basis": "Reviewed factory probe approach and PCB access requirement"
    },
    "decisions": [
      {
        "mode": "required",
        "id": "logic-rail",
        "basis": "Factory procedure measures the logic rail at this point",
        "net": "+3V3",
        "selection": "all",
        "endpoints": [
          {
            "kind": "test_point",
            "reference": "TP1",
            "symbol": "TestPoint:TestPoint",
            "footprint": "TestPoint:TestPoint_Pad_D1.0mm",
            "pin": "TP1.1",
            "electrical_type": "passive",
            "approach_side": "front",
            "probe_envelope": {
              "tip_diameter_mm": 0.8,
              "clearance_mm": 0.2
            }
          }
        ]
      },
      {
        "mode": "not_required",
        "id": "high-voltage-output",
        "basis": "Reviewed hazardous-energy assessment",
        "net": "HV_OUT",
        "reason": "Routine manufacturing and service procedures do not probe this node."
      }
    ]
  }
}
```

The example is synthetic. Substitute only project-reviewed nets, component
identities, pin types, and access decisions. The source-bound KiCad 10
schematic check fails if a required endpoint is absent, DNP, assigned to a
different net, or no longer has the declared symbol, footprint, pin inventory,
or electrical type. Missing `test_access` configuration is reported as
`NOT_CONFIGURED`; use `not_applicable` only when the project has no required
schematic test/service access and record the reason.

For an `any` access decision, one endpoint must satisfy all requested stages.
When a potentially viable endpoint lacks native probe or copper evidence, the
joint result is `NOT_RUN`. A witnessed failure is reported when every endpoint
has a failing stage. A fully verified endpoint can satisfy the decision.

When the same component appears in a connector review, power path, or direct
power contract, its authored symbol and footprint must agree with the test-access
identity. Optional connector review fields are compared when supplied. This
catches conflicting component references before source verification.

The PCB stage is separate. With `pcb_accessibility.mode: "required"`, the
source-bound KiCad 10 board check requires the exact footprint and pad to be
placed on the expected net and the pad layers to declare outer copper and the
corresponding solder-mask layer. Each endpoint can set `approach_side` to
`front`, `back`, or `either`; the default is `either`. A selected side must
have both copper and mask declarations on that same side. On schematic-only
projects or boards without a required physical access point, record a reasoned
`not_applicable` decision for this stage. A pending board-stage decision cannot
pass electrical policy.

An endpoint may add `probe_envelope` with a reviewed `tip_diameter_mm` and
`clearance_mm`. For circular, oval, and rectangular undrilled target pads, the
pinned KiCad 10 geometry probe combines pad dimensions with KiCad's resolved
solder-mask expansion. The fit diameter is bounded by both copper and mask
opening. Positive mask expansion cannot enlarge the conductive target. It uses
the smaller native axis for oval and rectangle pads as a conservative
inscribed-circle diameter and requires that diameter to
fit `tip_diameter_mm + 2 * clearance_mm`. Custom, other unsupported shapes, and
drilled pads are reported as unproven with `NOT_RUN` for this configured fit
check. A measured undersize aperture or clearance violation reports `FAIL`. The
probe also measures from the target pad center to the nearest fitted,
mask-layer-assigned pad on the same board side that belongs to a different net
or has no net. It compares this distance with
`tip_diameter_mm / 2 + clearance_mm`, rounded upward to the nearest nanometer.
The measured copper distance is rounded down to a nanometer and reduced by
the neighbor's positive resolved solder-mask expansion. Negative expansion
receives no clearance credit. This conservative bound prevents expanded mask
openings from making a marginal placement pass.
For `approach_side: "either"`, at least one exposed side must meet the envelope;
a fixed side checks only that side. The native probe request and result are
retained and rechecked against the exact board, requirement, KiCad image, and
probe source.

The synthetic native acceptance fixture exercises a fitted different-net pad,
a closer same-net pad, a closer DNP pad, a no-net obstacle, front-only access,
an undersize circular aperture, an exact-fit aperture with a mask contraction,
an exact-fit rectangular aperture, narrow-axis oval and rectangular faults, and
a drilled target. It checks front/back/either-side behavior, exact aperture and
clearance boundaries, unsupported-shape reporting, expected faults, and
repeatability across two native loads. Package acceptance
runs it against the project's digest-pinned KiCad 10.0.0 and 10.0.5 images and
retains the request, snapshot, probe, and command receipt under ignored
`build/ci/` output.

An endpoint can also declare a `copper_target` such as
`{"pin": "U1.3", "symbol": "Synthetic:Controller", "footprint": "Package_QFN:QFN-16"}`.
This opt-in requirement checks that the access pad and the independently
reviewed, fitted target with the specified symbol and footprint share one native
copper component on the declared net.
A shared net name alone cannot prove the route. Stacked or incomplete physical
pad evidence cannot establish continuity. For `selection: "any"`, one
endpoint must satisfy the schematic, pad, copper, and configured probe stages
together. An endpoint without a copper target has no copper constraint.
Component internals and net ties are not implicitly joined.

This is a bounded pad-aperture and pad-neighbor check. It skips DNP footprints
and same-net neighbor pads; it does not inspect exposed tracks, vias,
copper-zone mask openings, custom or drilled target-pad fit, component
bodies, fixtures, covers, probe reach, or manufacturing test coverage. A
passing result describes only the configured geometry around the selected PCB
pad. Review the physical access path and first-article test separately.

[electrical-drc-items-100]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/drc/drc_item.cpp
[electrical-drc-items-105]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/drc/drc_item.cpp
[electrical-drc-settings-100]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/board_design_settings.cpp
[electrical-drc-settings-105]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/board_design_settings.cpp
[misc-drc-items-100]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/drc/drc_item.cpp
[misc-drc-items-105]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/drc/drc_item.cpp
[misc-drc-settings-100]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/board_design_settings.cpp
[misc-drc-settings-105]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/board_design_settings.cpp
[rs485-data-fixture]: ../tests/fixtures/design_lint/rs485-data-direction-label-mismatch/README.md

## Review mapped regulator passive topology variants

`power.regulator_required_passive_topology_mismatch` compares a project-authored
regulator identity and complete pin map with the source-bound native netlist.
The primary `required_passives` set and each `approved_alternatives` entry are
complete, exact component and pin-to-net maps. The rule is quiet only when the
regulator matches and one whole passive set matches; it never combines parts
from separate alternatives. Parts exclusive to other variants must be absent
or DNP, so a mixed fitted population remains reviewable. Reviewers must approve
every variant and its source basis independently. This review does not establish component
electrical adequacy, compensation stability, placement, PCB copper, or
manufacturing readiness. The rule defaults to `review` and supports project
`block`, `off`, and exact-finding ignores.

A policy may declare an alternative like this:

```json
{
  "design_lint": {
    "regulator_passive_topology_map": {
      "basis": "Reviewed regulator application note and approved BOM variants",
      "requirements": [
        {
          "id": "main-regulator",
          "basis": "Reviewed primary compensation topology",
          "regulator": {
            "reference": "U1",
            "value": "ADJ-REGULATOR",
            "symbol": "Regulator:Example",
            "footprint": "Package_SO:SOIC-8",
            "pins": [
              {"pin": "U1.1", "net": "REG_OUT"},
              {"pin": "U1.2", "net": "FB"},
              {"pin": "U1.3", "net": "VIN"},
              {"pin": "U1.4", "net": "GND"},
              {"pin": "U1.5", "net": null},
              {"pin": "U1.6", "net": null},
              {"pin": "U1.7", "net": null},
              {"pin": "U1.8", "net": null}
            ]
          },
          "required_passives": [
            {
              "role": "feedback-compensation",
              "component": {
                "reference": "C1",
                "value": "100pF",
                "symbol": "Device:C",
                "footprint": "Capacitor_SMD:C_0603_1608Metric",
                "pins": [
                  {"pin": "C1.1", "net": "REG_OUT"},
                  {"pin": "C1.2", "net": "FB"}
                ]
              }
            }
          ],
          "approved_alternatives": [
            {
              "id": "alternate-compensation",
              "basis": "Reviewed alternate BOM population",
              "required_passives": [
                {
                  "role": "feedback-compensation",
                  "component": {
                    "reference": "C2",
                    "value": "10pF",
                    "symbol": "Device:C",
                    "footprint": "Capacitor_SMD:C_0603_1608Metric",
                    "pins": [
                      {"pin": "C2.1", "net": "REG_OUT"},
                      {"pin": "C2.2", "net": "FB"}
                    ]
                  }
                }
              ]
            }
          ]
        }
      ]
    }
  }
}
```

This example is structural only. Replace identities, pin maps, and bases with independently reviewed
project requirements. Every alternative must identify a whole acceptable population; a mixed or
partial population remains reviewable. See the
[LINT-270 backlog record](DESIGN_LINT_BACKLOG.md#lint-270--review-mapped-regulator-required-passive-topology-mismatches)
and the
[synthetic native fixtures](../tests/fixtures/design_lint/regulator-required-passive-native/README.md).

## Review conflicting duplicate schematic Value fields

`schematic.duplicate_value_property_conflict` finds placed schematic symbols
with multiple direct `Value` properties whose decoded texts differ. It defaults
to `REVIEW`, since the source alone cannot establish which value KiCad should
display or which value the project intends. Identical duplicate texts are
quiet. Each finding includes the source and source-tree hashes, exact sheet
instance, symbol UUID, exact source field order, the native-netlist component
value, and the digest used by the inspection. This makes the exported value
visible to the reviewer without claiming that it matches project intent.

The rule follows a review signal described in
[kicad-happy's v3.0.2 release notes](https://github.com/aklofas/kicad-happy/releases/tag/v3.0.2).
The implementation here is a deterministic source check; it does not import
cohort code or treat a duplicate as an electrical defect. A stale or unreadable
schematic tree produces an explicit incomplete-scan review finding.

Projects may set this rule to `block` or `off`, or ignore a finding by its exact
fingerprint in the design-lint policy. Use the narrow selector for its synthetic
fault, control, source-binding, and policy regressions:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_design_lint_schematic_property_integrity.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.duplicate_value_property_conflict")'
```

The fixture is also checked with the digest-pinned native schematic lane for
KiCad 10.0.5 and 10.0.6. Native acceptance does not identify the intended value
or establish electrical approval.

## Review conflicting duplicate schematic Footprint fields

`schematic.duplicate_footprint_property_conflict` finds placed symbols with
multiple direct `Footprint` properties whose decoded texts differ. It defaults
to `REVIEW`: the source and native netlist show the conflict and KiCad's
selected value for the exported netlist, but they do not establish which
library footprint the project intends. Identical duplicate texts are quiet.
Findings retain the source and source-tree hashes, exact sheet instance,
symbol UUID, source property order, native-netlist footprint, and the digest
used by inspection.

The predicate uses the shared source-bound schematic property scan and does
not import cohort code or project fixtures. A stale or unreadable source tree
or an unsupported KiCad version produces an explicit incomplete-scan finding.
Projects may set the rule to `block` or `off`, or ignore a finding by exact
fingerprint.

Use the rule-scoped synthetic fault/control and policy selection:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_design_lint_schematic_property_integrity.py \
  -m 'design_lint and schematic_lint and evidence_lint and design_lint_rule(rule_id="schematic.duplicate_footprint_property_conflict")'
```

Digest-pinned native exports verify that KiCad 10.0.5 and 10.0.6 select the
last duplicate Footprint property in these synthetic fixtures. That behavior
does not establish footprint availability, part compatibility, pad mapping,
or manufacturing readiness.

## Review conflicting duplicate schematic Datasheet and Description fields

`schematic.duplicate_datasheet_property_conflict` and
`schematic.duplicate_description_property_conflict` report differing direct
properties on placed symbols, matching property names case-insensitively. They
default to `REVIEW`; identical duplicate text is quiet. Findings retain the
source, source-tree, hierarchy occurrence, and native-netlist digest. The
normalized netlist stores only `Value` and `Footprint`, so these findings do
not claim which metadata text KiCad selected.

These checks extend the property behavior documented by
[kicad-happy v3.0.2](https://github.com/aklofas/kicad-happy/releases/tag/v3.0.2)
with a source-bound local predicate; no cohort code or project fixture is
imported. They do not validate Datasheet URLs or content, determine intended
Description text, or establish electrical correctness. Each project may set
either rule to `block` or `off`, or ignore an exact fingerprint.

The tooling-owned synthetic fault and control sources are described in the
[fixture README](../tests/fixtures/design_lint/duplicate-metadata-property/README.md).

Run the focused fault, valid-control, source-binding, and policy regressions:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_schematic_metadata_property_integrity.py \
  -m 'design_lint and schematic_lint and evidence_lint and design_lint_rule(rule_id="schematic.duplicate_datasheet_property_conflict")'
.venv/bin/python -I -m pytest -q \
  tests/test_schematic_metadata_property_integrity.py \
  -m 'design_lint and schematic_lint and evidence_lint and design_lint_rule(rule_id="schematic.duplicate_description_property_conflict")'
```

The exact KiCad 10.0.5 and 10.0.6 Docker lane checks that both synthetic
schematics export repeatedly. It does not establish which metadata value is
selected or whether the metadata is correct.

## Review custom two-pin fuses bypassed by one net

`component.two_pin_fuse_same_net` reports a fitted native `Device:Fuse` or
`Device:Polyfuse` whose two pins share one schematic net. A custom two-pin fuse
is eligible only when the project supplies an exact `fuse` role binding for
its `PART_ID`, symbol, footprint, and both passive native pins including pin
number, function, and electrical type. Missing, stale, incomplete, or
non-passive maps do not classify custom symbols. DNP parts are skipped.

The finding defaults to `REVIEW`: a same-net assignment may be intentional.
This schematic check does not prove the fuse is populated, its footprint maps
the contacts correctly, or PCB copper and physical continuity exist. The
[synthetic fault and control fixtures](../tests/fixtures/design_lint/two-pin-fuses/README.md)
include a mapped custom fuse as well as native fuse and polyfuse symbols.

Run only this rule's focused regression and native acceptance lane with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_two_pin_fuses.py tests/test_design_lint_mcp_parity_custom_fuse.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.two_pin_fuse_same_net")'
KICAD_RUN_NATIVE_TWO_PIN_COMPONENT_FIXTURES=1 \
.venv/bin/python -I -m pytest -q tests/test_two_pin_component_native_fixture_lane.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.two_pin_fuse_same_net")'
```

The native lane repeats both fault and distinct-net control exports on the
digest-pinned KiCad 10.0.0 and 10.0.5 toolchains. It remains a schematic check,
not a continuity or electrical-approval test.

## Review generic open connector power outputs through project gates

`connector.unconnected_power_output` requests REVIEW for a fitted connector
contact typed `power_out` with no assigned net and absent or generic function
metadata. The type alone does not establish that the contact must be wired.
Named supply, return, and output roles use their specific checks. Project
policy can block, disable, or ignore an exact finding. The `verify` and
`check_all` regressions preserve the current netlist and policy digests and
exercise a connected control and each policy decision.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest -q \
  tests/test_verify_connector_unconnected_power_output.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.unconnected_power_output")'
```

The existing synthetic native fault/control lane uses
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` on the pinned KiCad versions. Schematic
assignments do not establish PCB continuity or an intended external load.

## Review open named connector power inputs

`connector.unconnected_named_power_input` reports a fitted connector pin when
the native symbol marks it `power_in`, gives it a meaningful function that is
not already handled by the exact-name supply, return, or shield checks, and the exported
netlist assigns it to no net. This fills the gap between the generic
`connector.unconnected_power_input` check and exact-name supply/return checks;
for example, a custom function such as `USB_VBUS` is no longer silently
omitted when its native power-input pin is open. The rule defaults to
`REVIEW` and supports project `block`, `off`, and exact-fingerprint ignore
overrides.

The electrical type and custom function still do not prove the contact must
be connected. A no-connect marker, an externally supplied pin, or a deliberate
open contact may be valid. DNP connectors, non-connectors, generic functions,
recognized exact supply/return names, shield pins, and pins absent from the
exported inventory stay with their existing checks or outside this rule. A
matching repeated-role peer may still produce a separate contextual finding.
When every pin in a repeated supply role is already represented by these open
pin findings, the repeated-role prompt is suppressed to avoid duplicate
review. If an eligible footprint-peer all-open or mixed open-outlier finding
already covers the same named `power_in` pin, the richer peer-context finding
also replaces the duplicate single-pin prompt. Exact pin identity is required;
standalone open named inputs still receive their single-pin review. This rule
does not infer a voltage, source, peer relationship, or PCB continuity.

The digest-pinned fault and assigned control schematics are documented in the
[fixture README](../tests/fixtures/design_lint/connector-unconnected-named-power-input-native/README.md).
Run the focused synthetic and parity regressions with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_unconnected_named_power_input.py \
  tests/test_design_lint_mcp_parity_unconnected_named_power_input.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.unconnected_named_power_input")'
```

The exact KiCad 10.0.0 and 10.0.5 Docker lane repeats native schematic
exports and verifies the source-derived pin evidence:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_connector_unconnected_named_power_input_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.unconnected_named_power_input")'
```

[lint-462-fixture]: ../tests/fixtures/design_lint/connector-footprint-named-power-input-unanchored-open-native/README.md
[lint-463-fixture]: ../tests/fixtures/design_lint/connector-footprint-named-power-output-unanchored-open-native/README.md
[lint-466-fixture]: ../tests/fixtures/design_lint/connector-footprint-named-power-output-unanchored-divergence-native/README.md
[lint-464-fixture]: ../tests/fixtures/design_lint/connector-footprint-named-signal-unanchored-open-native/README.md

### Stateful connector contacts in project gates

The project-authored contact map is read from the design lint policy. Both
project gates retain its source-bound finding and policy disposition. A
separate net for each contact is a schematic condition; review the exact
part's contact table to establish the physical behavior.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test python -I -m pytest \
  tests/test_verify_connector_stateful_contacts.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.stateful_contact_topology_mismatch")'
```

The [native crystal-network fixture lane][crystal-native] verifies a synthetic control, a
capacitor value fault and a wrong-node fault against repeated KiCad exports
on the supported pinned versions. It checks source hashes and ERC as well as
the mapped result; it does not establish oscillator startup or layout.

[crystal-native]: ../tests/fixtures/design_lint/crystal-network-native/README.md

[rc-capacitor-functions-fixture]: ../tests/fixtures/design_lint/rc-capacitor-functions-native/README.md

When `power_derating` and `thermal_budget` are both reviewed, set
`power_derating.thermal_reference` to `ambient` or `component` to bind the
curve evaluation temperature to the corresponding steady-state thermal node.
The component estimate uses maximum ambient plus declared power times thermal
resistance. The curve temperature must cover the selected bound and remain
inside the reviewed curve. This option requires a steady-state thermal budget.

## Review connector contacts without a board-side endpoint

`connector.board_side_endpoint_missing` reviews source-matched mapped supply
and return contacts whose native net has no known fitted non-connector endpoint.
Power symbols and DNP components do not count. Unknown or ambiguous peer
metadata suppresses the prompt. Connector-only distribution and off-board
connections can be intentional. The rule defaults to REVIEW and cannot prove
voltage, copper continuity, or required electrical intent.

## Review power-input-only nets

`component.power_inputs_without_source_peer` requests review when a native
net contains at least two fitted internal `power_in` pins and no other fitted
physical endpoint. DNP parts and power symbols do not count. Unknown metadata,
ambiguous assignments and connector peers suppress the prompt. An external
supply or an intentionally isolated reference may be valid. The default is
REVIEW and the project can override the rule or ignore an exact fingerprint.

[Power input-only native control](../tests/fixtures/design_lint/power-input-only-net-native/README.md)

## Review shared power input and output nets

`component.power_input_output_same_net` reviews an exact native net shared
by explicitly named VIN/IN/INPUT power inputs and VOUT/OUT/OUTPUT power outputs
on the same fitted non-connector component. Generic functions, ambiguous
assignments and DNP parts are excluded. This can indicate an unintended
regulator bypass, although the device and intended topology need review.
The default is REVIEW and project policy can override or ignore the finding.

[Power input/output native fixtures](../tests/fixtures/design_lint/power-input-output-native/README.md)

## Review direct optocoupler side joins

`component.optocoupler_sides_share_net` reviews a native net shared by
LED and transistor terminals on fitted `Isolator:PC817` and
`Isolator:LTV-817` symbols. The supported pinout places the LED on
pins 1/2 and the transistor on pins 3/4. Only complete four-pin inventories
and uniquely assigned pins participate. The default is REVIEW and a project
can override or ignore a finding. A common reference may be intentional.
The check cannot establish isolation ratings, external paths, or PCB clearance.

[Native synthetic controls](../tests/fixtures/design_lint/optocoupler-join-native/README.md)

## Review relay coils without a visible direct diode

`component.relay_coil_without_direct_diode` reviews fitted
`Relay:Relay_SPDT` coils with distinct assigned A1/A2 nets and no fitted
supported two-terminal diode directly across them. The default is REVIEW.
Projects can override the rule or ignore a finding. Integrated clamps, TVS
devices and other suppression networks can be valid. This check does not
establish diode orientation, ratings, placement or driver protection.

[Native synthetic controls](../tests/fixtures/design_lint/relay-coil-native/README.md)

## Review bypassed relay contacts

`component.relay_contact_bypassed` reviews a native net shared by common
pin 11 and throw 12 or 14 on a fitted `Relay:Relay_SPDT`. The default is
REVIEW and projects may override or ignore the finding. A bypass can be
intentional. External wiring and physical continuity remain unverified.

[Native synthetic controls](../tests/fixtures/design_lint/relay-contacts-native/README.md)

## Review relay suppression diode orientation

`component.relay_suppression_diode_reversed` reviews supported diodes
directly across generic SPDT relay coils when the anode is on the higher
named rail. The default is REVIEW. Projects can override or ignore findings.
Actual drive polarity, diode ratings and physical placement require review.

[Native synthetic controls](../tests/fixtures/design_lint/relay-diode-native/README.md)

### Fuse interrupting capacity

A component power-rating requirement may include `fuse_interrupting`
for an exact `Device:Fuse` identity. Supply circuit and rated AC/DC kinds,
maximum circuit voltage, rated interrupting voltage, prospective fault
current, rated interrupting current, and the fault, rating and conditions
bases. The scope check must pass before comparing current. This comparison
does not establish clearing time, coordination or conductor protection.

For DC ratings, optional `dc_time_constant` records the maximum circuit L/R
and the maximum time constant covered by the reviewed interrupting rating.
Its optional `circuit_parameters` supplies maximum loop inductance, minimum
loop resistance, and a basis. The calculation checks that L/R fits the
declared circuit bound. The rating scope must also cover circuit voltage.
These bounds require project review of the fault loop and rating conditions.

An optional `fuse_interrupting.clearing` compares a reviewed total-clearing
I²t upper bound with the protected element's minimum withstand. Declare the
fault-current range, the range covered by the clearing bound, and the fault,
clearing and withstand bases. The comparison requires the interrupting scope
and both current ranges to cover the declared fault conditions. The clearing
bound must include arcing energy and applicable tolerances. This does not
establish selectivity or protection outside the reviewed range.

For a conductor-based bound, add `clearing.conductor_withstand` with
`minimum_cross_section_mm2`, `minimum_k_a_sqrt_s_per_mm2`, and `basis`.
The declared withstand must fit the adiabatic k²S² bound. Review the conductor
material, initial and final temperatures, and adiabatic applicability.

Optional `clearing.curve_intervals` contains closed intervals with
`minimum_current_a`, `maximum_current_a`, `maximum_total_clearing_a2s`, and
`basis`. Their union must cover the fault range without gaps. The largest
applicable interval bound must fit the declared total-clearing bound.

Optional `fuse_interrupting.startup` screens startup pulse I²t against a
minimum pre-arcing bound. Supply the pulse and rating durations and bases,
including matched waveform and temperature conditions. The pulse must be
strictly below the bound. Repeated pulses and ageing require separate review.
Optional `startup.time_curve` supplies a reviewed maximum current and closed
intervals of minimum pre-arcing time, with matching-condition and current bases.
Intervals must cover zero through the maximum current. Startup duration must
be strictly below every applicable time bound. A declared current envelope
must also fit the curve and pulse-duration scope.
Optional `startup.burst` compares the sum of pulse I²t with a reviewed burst
pre-arcing bound. Supply maximum pulse count and burst duration, minimum start
period, the corresponding rated scope, and matching-condition bases. The
strict energy comparison requires the train to fit that scope. Review ageing,
waveform and temperature independently.

Optional `fuse_interrupting.clearing_time` compares maximum total clearing
time with the protected circuit's allowable fault duration. Supply the fault
range, curve coverage range, time bounds and supporting bases. The reviewed
curve must cover the entire declared fault range and circuit conditions.
Optional `clearing_time.curve_intervals` records `minimum_current_a`,
`maximum_current_a`, `maximum_total_clearing_time_s` and `basis` for each
reviewed closed interval. The intervals must cover the full fault range and
their largest applicable time must fit the declared maximum. Touching
boundaries are accepted. Overlapping bounds are treated conservatively.

Optional `fuse_interrupting.selectivity` maps a fitted upstream fuse to
the downstream input net. Supply both curve bounds, the fault range,
upstream interrupting scope and matched condition bases. The downstream
total-clearing I²t must be strictly below upstream minimum pre-arcing I²t.
This energy screen requires independently reviewed curves and does not
establish selectivity outside their common range.

When the circuit has a reviewed `dc_time_constant`, selectivity also requires
`upstream_rated_maximum_time_constant_s` and `upstream_time_constant_basis`.
The upstream DC interrupting scope must cover the circuit L/R bound. A missing
or insufficient upstream bound makes the selectivity comparison unavailable.

To compare piecewise bounds, provide both `selectivity.downstream_intervals`
and `selectivity.upstream_intervals`. Each interval has `minimum_current_a`,
`maximum_current_a` and `basis`. Downstream intervals also have
`maximum_total_clearing_a2s` and upstream intervals have
`minimum_pre_arcing_a2s`. Both lists must cover the entire declared fault range.
Every overlapping pair, including a shared boundary, must satisfy strict energy
separation. Overlapping bounds are treated conservatively. These checks require
the mapped path and interrupting scope to match.

Optional `fuse_interrupting.bypass` screens fitted Device:R chains across
the mapped fuse using a reviewed maximum resistance and up to three parts.
A finding requires review of the parallel path. Other component types,
copper paths and paths beyond the declared bounds require separate review.

A rated fuse must span distinct declared nets. A same-net fuse contract is
rejected before interruption or bypass comparisons are performed.

When both `selectivity` and `bypass` are configured, the same bounded
resistor screen also checks the mapped upstream fuse. The upstream path
must match before that comparison is made.

For `maximum_parts=1`, optional `include_parallel_direct=true` compares the
equivalent resistance of all fitted direct bridges with the reviewed limit.
The option also applies to the mapped upstream fuse. Series chains combined
in parallel are outside this screen.

A possible bounded bypass chain containing an unparseable resistor value
leaves the screen not run unless a known bypass already fails it.
A required electrical analysis cannot pass with a not-run check.

### Board-wide thermal relief spoke minimum

`pcb.thermal_spoke_minimum_underconfigured` compares an optional
`pcb_thermal_spoke_minimum_map` with the source-bound KiCad project setting
`board.design_settings.rules.min_resolved_spokes`. Supply a reviewed `basis`
and an integer `minimum_resolved_spokes` from 1 to 4. The default mode is
`review`; normal project rule overrides and fingerprint ignores apply.

For KiCad 10.0.0 and 10.0.5 the audited absent-setting default is two.
A lower effective count produces a finding. The native fixture refills zones
and exercises a clipped thermal connection and an exact boundary. This
setting check does not establish actual spoke geometry or current capacity.

### Board-wide copper connection width minimum

`pcb.connection_width_minimum_underconfigured` compares an optional
`pcb_connection_width_minimum_map` with KiCad's source-bound
`board.design_settings.rules.min_connection`. Supply a reviewed `basis` and
a positive integer `minimum_connection_width_nm`. The default mode is
`review`. Project overrides and fingerprint ignores apply.

KiCad 10.0.0 and 10.0.5 default the setting to zero. Native fixtures refill
zones and test a narrow copper neck at the boundary and above it. The
comparison does not establish current capacity, actual geometry, or custom
rule behavior.

### Nominal board thickness

`pcb.board_thickness_outside_range` compares the saved PCB's explicit
`general/thickness` with `pcb_board_thickness_map`. Supply a reviewed
`basis`, `minimum_thickness_nm` and `maximum_thickness_nm`. The inclusive
range defaults to REVIEW policy, with normal overrides and fingerprint ignores.
An absent or malformed saved thickness prevents assessment when the map is
present. KiCad 10.0.0 and 10.0.5 are supported.

By default the check covers nominal source thickness. An optional
`fabrication_tolerance` supplies `minus_nm`, `plus_nm` and a reviewed
`basis`. When present, the entire finished-thickness interval must fit within
the allowed range. The physical stackup still requires separate approval.

### Copper layer stack

`pcb.copper_stack_mismatch` compares the saved board's ordered canonical
copper layers with the project-authored `pcb_copper_stack_map.copper_layers`.
Supply a reviewed `basis` and the full stack from `F.Cu` to `B.Cu`.
The default mode is REVIEW. The rule supports KiCad 10.0.0 and 10.0.5 and
rejects malformed layer inventories. Normal overrides and ignores apply.

The layer inventory does not establish dielectric construction, copper weight,
impedance or fabrication acceptance.

### Mapped signal and supply sharing a net

`connector.mapped_signal_supply_share_net` requests REVIEW when complete,
current connector maps assign fitted signal and supply contacts to the same
unclassified native net. Intentional straps can be valid. Named rails remain
with the named-rail checks. Project overrides and fingerprint ignores apply.

### Mapped shield and supply sharing a net

`connector.mapped_shield_supply_share_net` requests REVIEW for fitted mapped
shield and supply contacts on one unclassified native net. An intentional
shield bias may be valid. Named rails remain with the named-rail checks.

### Mapped shield and return sharing a net

`connector.mapped_shield_return_share_net` requests REVIEW when fitted mapped
shield and return contacts share an unclassified native net. Direct bonding
can be intentional. Named rails remain with the named-rail checks.

### Zone thermal bridge width

`pcb.zone_thermal_bridge_width_below_minimum` compares an explicit saved zone
thermal bridge width with a project-authored minimum. Set
`pcb_zone_thermal_width_map.requirements` to zone UUID, minimum width in
nanometers and review basis. Missing zones or settings leave the check blocked.
The default is REVIEW. The setting does not prove filled copper or thermal capacity.

### Zone thermal gap

`pcb.zone_thermal_gap_below_minimum` compares each explicitly saved zone thermal gap with the
project-authored `pcb_zone_thermal_gap_map.requirements` UUID, minimum in nanometers and review
basis. Missing settings block evaluation. The default is REVIEW. Filled copper remains
unverified.

### Zone copper clearance

`pcb.zone_clearance_below_minimum` compares explicit saved zone copper
clearance with `pcb_zone_clearance_map.requirements` UUIDs, minima in
nanometers and review basis. Missing settings block evaluation. The default
is REVIEW. Filled copper clearance remains unverified.

### Zone minimum fill thickness

`pcb.zone_thickness_below_minimum` compares the saved zone minimum fill
thickness with `pcb_zone_thickness_map.requirements` UUIDs, minima in nanometers
and review basis. Missing zones block evaluation. An omitted priority uses the native zero default.
The default is REVIEW.
Filled copper geometry remains unverified.

### Zone pad connection mode

`pcb.zone_pad_connection_mismatch` compares each saved zone mode with
`pcb_zone_pad_connection_map.requirements`, using zone UUID, mode and review
basis. Missing settings block evaluation. The default is REVIEW. Pad overrides
and filled copper remain unverified.

### Zone priority

`pcb.zone_priority_mismatch` compares saved priorities with
`pcb_zone_priority_map.requirements` using zone UUID, priority and review basis.
Missing zones block evaluation. An omitted priority uses the native zero default.
The default is REVIEW.

### Zone island removal mode

`pcb.zone_island_removal_mismatch` compares saved zone island removal modes
with `pcb_zone_island_removal_map.requirements`, using zone UUID, mode and review
basis. Missing settings block evaluation. The default is REVIEW.

### Zone island area threshold

`pcb.zone_island_area_below_minimum` compares area-mode zone thresholds
with `pcb_zone_island_area_map.requirements`, using zone UUID, minimum in
square nanometers and review basis. Missing active thresholds block evaluation.
The default is REVIEW.

### Zone fill mode

`pcb.zone_fill_mode_mismatch` compares saved polygon or hatch mode with
`pcb_zone_fill_mode_map.requirements`, using zone UUID, mode and review basis.
Missing fill settings block evaluation. The default is REVIEW.

### Zone hatch gap

`pcb.zone_hatch_gap_below_minimum` compares saved hatch gaps with
`pcb_zone_hatch_gap_map.requirements` using zone UUID, minimum gap in nm and
review basis. Missing or non-hatch settings block evaluation. Default is REVIEW.

### Zone hatch thickness

`pcb.zone_hatch_thickness_below_minimum` compares saved hatch thickness with
`pcb_zone_hatch_thickness_map.requirements` using zone UUID, minimum thickness in nm
and review basis. Missing or non-hatch settings block evaluation. Default is REVIEW.

### Additional RC output branches

The mapped RC filter screen reports fitted two-pin resistors and capacitors
connected from the filtered node to another net, including nets outside the
mapped filter. Such branches require a separate model. This does not identify
arbitrary active loads or prove their impedance.

### Loaded RC corner precision

The loaded corner comparison uses rational component bounds and the shared
finite-precision constant for twice pi. Reported floating-point values can
round to the same number on either side of a limit.

### Source-bound RC receiver loads

An optional `receiver_load` on an RC filter names a receiver reference, pin,
expected symbol, footprint, pin function and basis. An optional part ID
further binds the identity. With terminations configured, the native receiver
must be fitted, have an input pin with that function and connect to the
filtered net. A mismatch makes the calculation incomplete. The project still
supplies and reviews the actual load resistance bounds.

#### Bounded parallel series branches

Fuse and capacitor bypass contracts can opt into `include_parallel_chains=true`
with `maximum_parts=2` or `3`. Power-path contracts use
`low_resistance_bypass_parallel_chains=true` with the corresponding
enabled review and part bound. Direct-only mode must be disabled.

The screen combines exact nominal resistance for independent fitted resistor
branches between the mapped nets. Shared junctions are evaluated using
exact nodal analysis of the bounded known edges, with a limit of 64 nodes.
Networks outside that bound require review. Unknown values and incomplete
native evidence cannot establish a pass. The bound applies to each branch and does not establish
behavior of other component types, tolerances, or the complete circuit.

The bounded series-branch export is covered on both pinned KiCad versions. See the
[native fixture notes][parallel-resistor-native].

[parallel-resistor-native]: ../tests/fixtures/design_lint/resistor-parallel-native/README.md

Parallel bypass screens may supply a `parallel_tolerance_fraction` below one
and a `parallel_tolerance_basis`. The same reviewed fraction applies to every
resistor in the bounded network. The screen evaluates the minimum equivalent
resistance. Power paths use `low_resistance_bypass_tolerance_fraction` and
`low_resistance_bypass_tolerance_basis` for the same purpose. Component-specific
tolerances and temperature coefficients require separate review.

For parallel chains, `resistor_tolerances` can specify a reference, fraction
and basis for each participating resistor. This mode requires complete
coverage and excludes the uniform tolerance option. Power paths use
`low_resistance_bypass_resistor_tolerances`. Missing coverage requires review.

Individual tolerance records may also declare an absolute temperature
coefficient in ppm per degree Celsius, a maximum excursion from the reviewed
reference temperature, and a temperature basis. The screen adds the resulting
fractional decrease to the initial tolerance. Combined decrease must remain
below one. Nonlinear behavior and temperature-dependent power ratings require
separate review.

Fuse and capacitor parallel-chain screens may also declare
`maximum_terminal_voltage_v` and `terminal_voltage_basis` with individual
resistor tolerances. Each resistor may specify a derated `allowable_power_w`
and `power_basis`. For independent series branches, the check maximizes
V²R/(R+S)² over the reviewed resistance interval, with other branch
resistances at their minima. Shared networks use the full terminal voltage
squared divided by minimum resistance. Both bounds assume a passive DC network with
no other sources or driven internal nodes. A missing allowance, zero-ohm
link or exceeded conservative bound requires review. The bound does not
establish pulse, thermal coupling or transient behavior.

Individual bypass resistor records may also declare `allowable_voltage_v` and
`voltage_basis` together. The DC screen bounds each working voltage using
reviewed resistance intervals for independent series branches. Shared
networks use the full terminal voltage. Partial voltage coverage requires
review when any voltage allowance is supplied. These checks exclude transients.

Stress-screen details include each computed DC upper bound and its reviewed
allowance. Unresolved bounds and missing allowances are shown explicitly.
These values are calculated bounds, not measured stress.

Individual bypass resistor records may declare `allowable_current_a` and
`current_basis` together. The DC screen uses minimum series resistance for
independent branches and full terminal voltage over minimum resistance for
shared networks. Partial current coverage requires review. The allowance must
reflect the reviewed operating conditions and does not establish pulse capability.

The optional `stored_charge_limit` compares Cmax Vmax with a reviewed
`allowable_stored_charge_c`. Supply maximum effective capacitance, internal
voltage and a basis for each bound and the allowance. The exact capacitor
identity and pins must match. This calculation does not establish discharge
time or accessible charge at a connector.

## Review board solder-mask expansion

Set `design_lint.pcb_mask_expansion_map` to a reviewed signed range, for example
`{"basis":"Synthetic fabrication review","minimum_expansion_nm":0,"maximum_expansion_nm":50000}`.
The check reads the source-bound board setup and uses the audited zero default when absent. Negative
values shrink apertures. The range applies to the board default and effective pad overrides.
Explicit pad margins take precedence over footprint margins, including zero.

## Review solder-paste ratios

Set `design_lint.pcb_paste_ratio_map` to a reviewed range in parts per million, for example
`{"basis":"Synthetic stencil review","minimum_ratio_ppm":-50000,"maximum_ratio_ppm":0}`. Board and
effective pad overrides are checked. A ratio of -50000 means -0.05 in KiCad. Absolute margins and
aperture geometry also affect the final opening.

## Review absolute solder-paste margins

Set `design_lint.pcb_paste_margin_map` to a reviewed signed range, for example
`{"basis":"Synthetic stencil review","minimum_margin_nm":-50000,"maximum_margin_nm":0}`. The check
covers board and effective local absolute margins. Paste ratio and pad shape also affect aperture
dimensions.

## Review rectangular solder-paste apertures

Set `design_lint.pcb_paste_aperture_map` to a basis and exact pad requirements with footprint
identity and inclusive `minimum_x_nm`, `maximum_x_nm`, `minimum_y_nm`, and `maximum_y_nm`.
Dimensions use the pad’s local axes and effective paste margin and ratio. The check supports
rectangular SMD pads on explicit paste layers. Stencil thickness and paste transfer remain outside
the model.

An optional stencil area-ratio screen on each mapped rectangular pad requires
`stencil_thickness_nm`, `minimum_area_ratio_ppm`, and `stencil_basis` together. It compares opening
area to wall area, using the nominal rectangular aperture. A ratio of 500000 represents 0.5. It does
not predict paste transfer.

## Review native creepage coverage

Set `design_lint.pcb_creepage_rule_map` with a `basis`, `rule_name`, and `minimum_creepage_nm`. The
named native rule must be unconditional, enabled at error severity, and cover the minimum without a
later creepage override. Conditional rules and safety-standard selection require separate review.

## Review physical hole clearance coverage

Set `design_lint.pcb_physical_hole_clearance_rule_map` with a `basis`, `rule_name`, and
`minimum_clearance_nm`. The named rule must be unconditional, enabled at error severity, and cover
the minimum without a later override. The native physical search radius must cover the minimum. This
checks rule configuration; native DRC measures geometry.

## Review physical clearance coverage

Set `design_lint.pcb_physical_clearance_rule_map` with a `basis`, `rule_name`, and
`minimum_clearance_nm`. The named rule must be unconditional, enabled at error severity, and cover
the minimum without a later override. Native physical clearance includes same-net objects and
applicable physical layers. The native search radius must cover the minimum.

### Native clearance finding identity

For creepage, courtyard-edge, silkscreen, physical clearance, and physical hole clearance rule
coverage, exact ignores retain their identity across equivalent native runs. Native summary and DRC
receipt hashes remain visible in the finding evidence. Changes to the board, project, custom rules,
or authored requirement invalidate the decision. Recheck the finding after any such change.

### Expiring exact ignores

An exact ignore may include `valid_through` in `YYYY-MM-DD` form. Set the
policy's `review_date` explicitly when using expiry. An ignore applies through
that day and reopens its finding afterward. Expired decisions remain visible
in the report and require review. The project must advance `review_date` as
part of its review or CI process. Undated ignores retain their existing behavior.
Rule overrides also accept `valid_through`. After that date the catalog mode
applies again, including during native evidence capture. Expired overrides
remain visible in the report for renewal or removal.

### Reviewed shutdown ordering

A power-sequence dependency may specify `shutdown_timing` with
`predecessor_invalid_earliest_ms`, `successor_safe_latest_ms`,
`required_separation_ms` and a reviewed `basis`. All times must use the same
shutdown event as their origin. The predecessor must remain valid until the
successor is safe plus the required separation. An optional
`predecessor_invalid_latest_ms` must be at least the earliest bound.
The comparison uses the supplied bounds and does not infer discharge behavior,
shutdown causality, or sequencing from the schematic.

Optional `predecessor_invalid_latest_ms` and
`predecessor_invalid_deadline_ms` must be supplied together. The latest
invalid time must meet the deadline and cannot precede the earliest bound.

### Reviewed startup excess energy

A power rail can specify `startup_excess_energy_limit_j` and
`startup_excess_energy_basis` together with the reviewed continuous watt limit
and maximum operating voltage. The check integrates demand above the
continuous limit over the simultaneous rectangular startup intervals. A steady
overload is unbounded and fails. This envelope does not model thermal dynamics,
waveform shape, or converter protection behavior.

### Reviewed repeated-start average power

Set `repeated_start_period_s`, `repeated_start_average_limit_w` and
`repeated_start_basis` together on a rail with a maximum operating voltage.
The check averages steady demand and rectangular startup excess over one
period. Each excess interval must fit within that period. The result does
not establish thermal equilibrium or protection behavior.

### Reviewed repeated-start energy window

Set `repeated_start_energy_window_s`, `repeated_start_energy_limit_j` and
`repeated_start_energy_basis` together with the repeated-start period and
continuous watt limit. The check bounds above-continuous energy in the worst
window of the periodic rectangular envelope. It includes complete cycles and
the worst partial cycle. Thermal recovery requires separate evidence.

### Reviewed repeated-start RMS current

Set `repeated_start_rms_limit_a` and `repeated_start_rms_basis` with the
repetition period. The screen integrates squared simultaneous current and
compares its mean with the squared RMS limit. The report gives mean-square
current in A². The project must establish that the rating applies to this
waveform and thermal environment.

### Reviewed startup excess charge

Set `startup_excess_charge_limit_c` and `startup_excess_charge_basis` on a
rail to bound charge above steady demand. The calculation sums each positive
rectangular current excess times its duration. Source impedance and voltage
droop require separate analysis.

Periodic RMS and average-power limits can be configured independently.
A repeated-start period requires at least one reviewed periodic limit.

### Reviewed overload duty

Set `repeated_start_overload_duty_limit` and
`repeated_start_overload_duty_basis` with the repetition period and continuous
watt limit. The limit is a fraction up to one. The screen compares the fraction
of the period above continuous power. A steady overload occupies the full period.

### Reviewed periodic thermal recovery

A periodic thermal impedance may specify `minimum_valid_off_time_s` and
`off_time_basis` together. The minimum operating period minus the maximum
thermal pulse duration must meet the reviewed recovery interval. An insufficient
interval makes the impedance comparison inapplicable.

### Reviewed fuse selectivity curve consistency

When both interval curves are supplied, complete fault-range coverage is
required. Applicable downstream upper bounds must fit the declared aggregate
upper bound, and upstream lower bounds must meet the declared aggregate lower
bound. The consistency screen compares the supplied bounds.

### Strict connector symbol inventory

Set `connector_inventory_review.require_complete_native_symbols` to true
to require explicitly complete native symbol inventories for mapped connector
reviews. An incomplete inventory prevents source-matched pin evidence from
being used. Every inventoried pin must have a native assignment or explicit
native open record. The default preserves existing coverage behavior. A not-applicable
review remains a project disposition.

### Return endpoint schematic mappings

When a return domain declares `schematic_pin` for every endpoint, electrical
analysis checks those pins against the current source-bound native netlist.
The mapped pin may have a different number from the PCB pad, but must belong
to the same reference. Each pin must be on a fitted component and assigned
exclusively to the endpoint's exact net. An unavailable netlist yields NOT_RUN.
The separate PCB checks still verify pad assignment and physical connectivity.
Domains without mappings do not request a schematic capture for this check.

Mapped return endpoints also check the schematic component's footprint against
the reviewed endpoint footprint. The schematic-footprint result is separate
from the pin-to-net result and the physical PCB pad check.

A mapped pin also needs complete native library inventory evidence. A matching
assignment seen only in a fallback inventory remains NOT_RUN.
An optional `schematic_identity` supplies the exact native symbol, `part_id`
and review basis. A same-footprint substitution then fails identity review
and cannot establish the mapped return assignment.
Optional `pin_function` and `pin_electrical_type` fields in that identity
also require matching native pin metadata for the mapped schematic pin.
Identity declarations for different endpoints on the same component must
agree on the symbol and PART_ID.

A schematic pin may map to only one return endpoint in a contract. This
prevents one verified pin from standing in for multiple reviewed pads.

Incomplete library inventory leaves an unproven pin NOT_RUN. Explicitly open,
wrong-net or ambiguous assignments and DNP components still fail.

Return connectivity requires one known physical pad per logical reference.
Coincident physical pads can share a center, so the native probe also records
their count. Legacy snapshots without that count remain NOT_RUN for physical
return connectivity and isolation.

A bond can optionally declare `schematic_nets`, mapping every exact bridge
pad reference to its native net name. Each group must bridge distinct nets.
The electrical gate compares the map against both schematic pins and PCB pads.
Omitting the map leaves those assignment checks unconfigured.

Set `require_direct_pad_contact` on a bond to require a connected graph of
direct pad-shape contacts within each declared group. Native shape collision
on a shared copper layer supplies the evidence. This screen excludes copper
graphics and other footprint primitives. A footprint whose bond relies on
those needs a separate review. Duplicate physical pad references or missing
native contact evidence yield NOT_RUN.

The falling screen also includes any reviewed `low_source_load` as
simultaneous with `maximum_source_ua`. Keep the two bounds distinct when
they represent separate sources. This conservative screen can overestimate
current when the loads cannot coincide.

When sink limits are supplied, the rising screen also considers the reviewed
output low minimum as a possible initial voltage.

The falling screen also includes `high_source_load` when supplied.
Transition, released and asserted source bounds are treated as simultaneous
independent sources. Avoid duplicating a physical source across these fields.

Stages sharing a power-good pull-up reference must agree on the complete
pull-up declaration, including reviewed supply, load and rating bounds.
Distinct pull-ups on the same signal require a separate parallel model. Native
fitted resistors directly across the reviewed signal and supply also invalidate
the single-resistor screen, including zero-ohm and unknown-value parts.
Other fitted direct resistor branches on the signal also require a separate
model, including branches to a different rail or signal.
Mapped shared power-good outputs with a pull-up require native
`open_collector` metadata on each output. Review aggregate leakage and source
loads across all connected devices in the supplied bounds.

If a required ripple frequency or range lacks a modeled band, aggregate ripple
current and loss results are withheld until coverage is complete.

Regulator coverage retains the ordered exact decimal resistances and replays
the output and optional power calculations when validating a report. Complete
results must also satisfy the authored limits. This validates calculation
consistency with retained evidence; it does not authenticate a datasheet or
replace the source-bound native export.

For mapped feedback resistors, optional `voltage_limits` supplies
`upper_allowable_v`, `lower_allowable_v`, `maximum_utilization_fraction`
and `basis`. Both reviewed resistor tolerances are required. The upper
resistor voltage includes signed feedback-pin current, and the lower voltage
equals the feedback reference. The check covers bounded DC working voltage.

Optional `current_limits` supplies signed `upper_minimum_a` and
`upper_maximum_a`, positive `lower_minimum_a` and `lower_maximum_a`, and
a reviewed `basis`. Both resistor tolerances are required. The upper branch
includes signed FB input current. These windows can screen reviewed divider
loading requirements.

For a reviewed linear regulator, optional `headroom` specifies `input_pin`,
`expected_input_pin_function`, `input_net`, `minimum_input_v`,
`maximum_input_v`, `maximum_dropout_v`, `required_margin_v` and `basis`.
The minimum input minus maximum calculated setpoint and maximum dropout must
meet the required margin. Use dropout bounds for the applicable load and
temperature. This DC screen does not establish transient regulation or thermal
adequacy.

The optional `maximum_operating_input_v` and `operating_limit_basis` fields
on `headroom` check the maximum supply against a reviewed operating ceiling.
Supply both together. Use an operating limit applicable to the reviewed
conditions; absolute-maximum ratings require separate assessment.

Optional `thermal` requires `headroom` and reviewed `maximum_load_a`,
`maximum_quiescent_a`, `maximum_ambient_c`, `maximum_theta_ja_c_per_w`,
`maximum_junction_c` and `basis`. The steady-state linear-regulator estimate
uses max(0, Vin_max − Vout_min) × Iload_max + Vin_max × Iq_max and adds
the resulting temperature rise to ambient. Thermal resistance must represent
the actual board and cooling conditions. Transients and thermal shutdown
behavior remain outside this screen.

A regulator required passive can include `capacitor_envelope` for an explicit
`Device:C` value. Supply minimum and maximum retained fractions, effective
capacitance limits in pF, reviewed ESR bounds and allowed ESR bounds in ohms,
and a `basis`. The check compares these bounds for each approved topology.
Obtain operating-condition data separately. This screen does not establish
control-loop stability.

Optional `minimum_load` specifies external load bounds, a required minimum
output load and a reviewed `basis`. Both resistor tolerances are required.
The calculation adds the signed upper feedback branch current to external
load. Exclude the divider from the authored external load to avoid double
counting. This check assumes the mapped conventional DC topology.

The `minimum_load` requirement also accepts `maximum_allowed_output_load_a`
and `maximum_load_basis` together. The upper calculated output-load endpoint
must remain within this reviewed allowance.

When `minimum_load` and `thermal` are both configured, the thermal
`maximum_load_a` must cover the calculated maximum total output load,
including feedback-divider current. An insufficient thermal assumption leaves
coverage incomplete.

Optional `reverse_bias` requires a mapped `headroom` input. Supply
`maximum_off_output_v`, `minimum_off_input_v`,
`maximum_reverse_voltage_v` and a reviewed `basis`. The screen compares
the positive output-to-input voltage in the specified off state against the
allowance. Reverse current and transient behavior require separate review.

A `capacitor_envelope` may include `working_voltage` with
`maximum_applied_v`, `allowable_v`, `maximum_utilization_fraction` and
`basis`. The applied voltage must not exceed the derated working rating.
Use an independently reviewed bound for the relevant operating conditions.

### Reviewed connector contact resistance

A contact in `connector_contact_ratings` may specify a `loss_limit` containing
`maximum_resistance_ohms`, `maximum_drop_v`, `maximum_power_w`, and `basis`.
Use an independently reviewed resistance bound for the relevant contact,
environment, and lifetime. The check compares the contact's maximum expected
current with the inclusive limits using I × R and I² × R. It requires verified
native contact identity and net assignment. It does not infer current sharing,
contact temperature, or cable resistance. A failed identity or assignment
leaves the loss check unevaluated and the underlying check fails.

### Reviewed connector contact pulses

An optional `pulse_limit` on a rated contact compares the maximum rectangular
pulse current and duration against reviewed current, duration and I²t limits.
The project supplies the limit basis for the exact installed contact. A duration
outside the reviewed range prevents the current and I²t comparisons. This
single-pulse screen does not establish repetitive-pulse or temperature suitability.

### Reviewed connector pulse trains

A contact with a `pulse_limit` may also specify `repetition_limit` with
`minimum_period_s`, `rated_minimum_period_s`, `maximum_idle_current_a`,
`allowable_rms_current_a`, and `basis`. The check bounds rectangular duty
and mean-square current using the shortest period and longest pulse. It includes
between-pulse current and compares against the squared RMS allowance. The
project must establish that the reviewed rating applies to the pulse train.

### Reviewed connector pulse losses

A contact with a `pulse_limit` may specify `pulse_loss_limit` with
`maximum_resistance_ohms`, `maximum_drop_v`, `maximum_energy_j`, and `basis`.
The check bounds pulse voltage drop and resistive energy using I × R and
I² × R × duration. Use a resistance bound applicable to the transient
conditions. The comparison requires verified contact assignment and a pulse
duration within the reviewed rating.

### Reviewed contact temperature

A contact with a `loss_limit` may specify `thermal_limit` with
`maximum_ambient_c`, `maximum_contact_temperature_c`,
`thermal_resistance_c_per_w`, and `basis`. The check compares ambient plus
I²R times the reviewed thermal resistance with the contact temperature limit.
The thermal model must cover the installed contact, loading and cooling
conditions. This steady-state screen does not establish transient temperature.

When a thermal contact belongs to reviewed loaded-contact populations, its
ambient bound must cover the maximum ambient of every applicable population.
An insufficient bound fails the ambient coverage check.

The thermal model may include `maximum_external_heat_w` and
`external_heat_basis` together to account for reviewed heat entering the
contact from nearby sources. The same thermal resistance is applied to the
combined heat bound. Use a model that supports this assumption.

When a reviewed pulse train is also configured, the steady-state temperature
screen uses the larger of the steady-current square and the pulse-train
mean-square bound. This covers separate operating envelopes. An invalid pulse
train leaves the temperature comparison unevaluated. Transient peak temperature
still requires a separate thermal model.

### Reviewed fuse and connector withstand

A contact may specify `fuse_withstand` with `fuse_requirement_id`,
`fuse_terminal_pin`, `minimum_fault_current_a`, `maximum_fault_current_a`,
`minimum_contact_withstand_a2s`, `basis`, and `fault_path_basis`. The named
component-power requirement must identify a fitted fuse with reviewed interrupting
and total-clearing limits. The contact net must directly meet the specified fuse
terminal. The fuse clearing range must cover the contact fault range, and its
total clearing I²t must fit the contact withstand. Missing or inconsistent
evidence fails the check. The project must establish that the fault current
actually passes through this fuse, including any parallel paths.

The contact fuse contract may also specify `maximum_contact_fault_duration_s`
and `duration_basis` together. The fuse must then provide reviewed total-clearing
time covering the contact fault range. The time bound must fit the contact limit.
An optional `peak_limit` supplies a maximum contact peak current and basis.
The fuse clearing contract must provide a reviewed `peak` bound and conditions
covering the same fault range. Peak comparison requires verified withstand.

Connector fuse coordination also requires a configured fuse resistive-bypass
screen to pass. Its bounded resistor search covers only the authored scope.
Other parallel paths remain part of the reviewed fault-path basis.
If a fuse declares piecewise clearing-energy bounds, their continuous coverage
and maximum bound must also pass before contact coordination can pass.
Optional `clearing.peak.intervals` bounds peak let-through across the declared
fault range. Each interval supplies current bounds, peak current and basis.
Coverage and the largest applicable peak must fit the reviewed aggregate bound.

When downstream clearing and selectivity contracts are both configured, the
clearing range must cover the selectivity range and its total-clearing bound
must fit the selectivity bound. Configured clearing intervals must also pass.
This comparison uses the reviewed aggregate bounds and does not establish
manufacturer-certified selectivity.

Set `transient_thermal.initial_thermal_reference` to `steady-state` when the
initial temperature must cover the component's reviewed steady-state thermal
budget. The check compares ambient plus expected dissipation times thermal
resistance with the authored initial temperature. The project must establish
that this steady-state model bounds the initial condition.

## Review sheet pins on wire interiors

`schematic.sheet_pin_on_wire_interior` is off by default. It identifies sheet pins on a wire segment
interior without an explicit wire endpoint.
Review the intended connection in KiCad. Geometry alone cannot establish electrical connectivity.
A junction marker alone does not split a wire in the tested native sheet-pin fixture.

## Review labels on wire interiors

`schematic.label_on_wire_interior` is off by default. It locates labels on unsplit
wire interiors for review. An explicit wire endpoint clears the screen. Native ERC
may also report a dangling label.

## Review collinear wire overlaps

`schematic.collinear_wire_overlap` is off by default. It locates overlapping
orthogonal wire objects for review. Endpoint-only joins are excluded.

## Review bus-entry attachments

`schematic.bus_entry_attachment_missing` is off by default. It checks that one
entry endpoint touches a bus segment and the other a wire endpoint. Review
bus membership and native ERC separately.

## Review shared power outputs

`component.power_outputs_share_net` prompts for distinct fitted internal
components with native power outputs on one net. Project policy can disable,
block or exactly ignore the finding. Review source compatibility and arbitration.

## Review supply inputs on signal drivers

`component.power_input_on_signal_driver` reviews named supply inputs connected
to signal outputs on another fitted component. Check the intended source and
its electrical capability before deciding whether the connection is acceptable.

## Review no-connect markers on wires

`schematic.no_connect_on_wire` is off by default. It locates markers on wire
segments and endpoints. Review the intended open pin and connection in KiCad.

## Review no-connect markers on labels

`schematic.no_connect_on_label` is off by default. Review markers coincident
with label anchors. Native ERC can omit a dangling-marker diagnostic at that location.

## Review coincident label names

`schematic.label_anchor_name_collision` is off by default. It localizes
different label names at one anchor. Separate anchors can still share a net.

## Review orphan junction markers

`schematic.orphan_junction` is off by default. It reviews junctions without
incident wire geometry. Direct pin contacts can be intentional.

## Review duplicate no-connect markers

`schematic.duplicate_no_connect` is off by default. It reviews distinct markers
at the same source position. Check the intended open pin.

## Review schematic object identities

`schematic.object_uuid_collision` is off by default. It reviews repeated UUIDs
among supported top-level objects within each sheet occurrence.

## Review explicit supply voltage labels

The following rules request review by default. The labels provide nominal
voltage clues. They do not establish measured voltage, device tolerance, or
a required electrical connection.

| Rule                                                | Comparison                                                       |
| --------------------------------------------------- | ---------------------------------------------------------------- |
| `power.named_supply_voltage_label_mismatch`         | Native pin function against its assigned net label               |
| `power.shared_net_distinct_voltage_labels`          | Native power-pin functions on the same opaque net                |
| `connector.mapped_supply_voltage_label_mismatch`    | Reviewed connector supply domain against the native net label    |
| `connector.mapped_supply_function_voltage_mismatch` | Reviewed connector supply domain against the native pin function |

The parser accepts a bounded set of explicit numeric labels such as `3V3`,
`3.3V`, and `1V1`. Generic names such as `VCC` and domain identifiers such as
`logic-3v3` remain unresolved. Exact `GND` and `0V` can establish a reference
label in the supported comparisons. Connector-domain checks require complete,
current, source-matched interface coverage and fitted contacts.

For a reviewed project requirement, configure a rule in the project-owned
design-lint policy, for example

```json
{
  "schema_version": "1",
  "rules": [
    {
      "rule_id": "connector.mapped_supply_voltage_label_mismatch",
      "mode": "block",
      "reason": "Reviewed connector supply labels must match the approved pinout"
    }
  ]
}
```

Use `review` for advisory findings and `off` for an inapplicable rule. An
exact fingerprint ignore records a reason for one finding. Changed source
evidence can reopen review. Confirm the actual pinout, rail and component
ratings independently.

`connector.mapped_return_negative_voltage` reviews an exact `GND` or `0V`
return domain assigned to an explicitly negative native net label. An isolated
or shifted reference can be intentional. Review the source pinout and reference
relationship before changing the design.

`connector.mapped_return_function_voltage_mismatch` reviews a source-matched
return mapped to exact GND or 0V when its native pin function encodes a
supported nonzero voltage. The assigned net may have an opaque name. The
default is REVIEW, and project policy can change the disposition. Labels do
not establish actual voltage or the intended reference.

The mapped supply function review also compares exact native `GND` and `0V`
functions with the reviewed numeric supply domain. An opaque net name does not
prevent this comparison. The label alone does not establish actual potential.

### Undefined PCB net-class references

For KiCad 10.0.0 and 10.0.5, `pcb.undefined_netclass_reference` reviews
explicit project net-class assignments and patterns whose class name is absent
from the declared class inventory. The implicit Default class is recognized.
The source path and hash accompany each finding. Missing class inventories are
unclassified. This check does not evaluate patterns, resolve class priorities,
or establish routing constraints. Use the usual rule mode and exact-ignore
controls after reviewing the project intent.

### Net-class routing widths

`pcb.netclass_track_width_below_minimum` reviews explicit net-class track
widths below the explicit board-wide minimum on KiCad 10.0.0 and 10.0.5.
Routing defaults do not establish actual copper width or effective custom
rules. Missing or zero widths and missing board minima are unclassified.

### Net-class differential-pair gap

`pcb.netclass_diff_pair_gap_below_minimum` reviews positive explicit
differential-pair gap defaults below the board-wide minimum copper clearance
on KiCad 10.0.0 and 10.0.5. Missing or zero defaults and missing minima remain
unclassified. This configuration comparison does not establish effective
custom rules, pair impedance or routed geometry. Use the standard rule modes
and fingerprint-based exceptions for reviewed cases.

### Net-class via annuli

`pcb.netclass_nonpositive_via_annulus` reviews explicit positive via and
microvia dimensions when the diameter is no larger than the drill. Zero or
missing dimensions are unclassified. The check does not measure placed vias,
plating, or fabrication tolerances.

### Net-class via drill floors

`pcb.netclass_via_drill_below_minimum` compares explicit positive through
and microvia drill defaults against their respective explicit board minima.
Missing and zero defaults are unclassified. Custom rules and placed vias
require separate checks.

### Net-class annular floor

`pcb.netclass_annular_width_below_minimum` compares positive nominal through
via annuli with the explicit board minimum. Nonpositive annuli have their own
rule. The comparison uses twice the radial width to preserve half-nanometer
boundaries. Placed vias and custom rules require separate checks.

## Review placed via fabrication dimensions

The placed-via checks use source-bound native PCB schema 18 evidence.
Configure only reviewed limits. For example, the following synthetic project
selects through and blind vias for a nominal copper-diameter screen.

```json
{
  "design_lint": {
    "pcb_placed_via_diameter_map": {
      "basis": "Synthetic fabrication capability",
      "kinds": ["through", "blind"],
      "minimum_diameter_nm": 600000
    },
    "pcb_placed_via_drill_map": {
      "basis": "Synthetic drill capability",
      "kinds": ["through"],
      "minimum_drill_nm": 300000
    },
    "pcb_placed_via_annular_map": {
      "basis": "Synthetic radial copper minimum",
      "kinds": ["through"],
      "minimum_annular_width_nm": 150000
    },
    "pcb_placed_via_aspect_map": {
      "basis": "Synthetic reviewed drilling process",
      "spans": [
        {
          "kind": "through",
          "start_layer": "F.Cu",
          "end_layer": "B.Cu",
          "drill_depth_um": 1600,
          "maximum_ratio_milli": 8000
        }
      ]
    },
    "pcb_placed_microvia_diameter_map": {
      "basis": "Synthetic laser copper minimum",
      "minimum_diameter_nm": 400000
    },
    "pcb_placed_microvia_drill_map": {
      "basis": "Synthetic laser drill minimum",
      "minimum_drill_nm": 100000
    },
    "pcb_placed_microvia_annular_map": {
      "basis": "Synthetic laser radial copper minimum",
      "minimum_annular_width_nm": 100000
    }
  }
}
```

The non-microvia dimension maps require a nonempty selection from through,
blind and buried vias. Microvia dimensions have separate maps. Copper and
annular checks inspect every layer in the via span. Annular width is half
the difference between copper and drill diameters, with subtraction performed
before division. Equality passes. Aspect limits use the exact authored via kind, layer
span and depth. Unmapped spans are outside the screen. Supply process-specific
depths and limits from the fabricator.

These checks use nominal dimensions and default to review. Project rule
overrides can select blocking or disable a check. Missing native evidence
leaves the configured review incomplete. The checks do not establish plating
quality, manufacturing tolerances, current capacity or physical continuity.

Select a focused test with the corresponding `design_lint_rule` marker.
The pinned native fixture switch is `KICAD_RUN_NATIVE_PCB_PLACED_MICROVIA=1`.

## Review required via transitions

Use `pcb_required_via_span_map` to screen an explicitly reviewed via count
on an exact net and copper span. For example, under `design_lint` use

```json
{
  "pcb_required_via_span_map": {
    "basis": "Synthetic return transition",
    "requirements": [
      {
        "id": "return-transition",
        "basis": "Synthetic two-center requirement",
        "net": "RETURN",
        "kind": "through",
        "start_layer": "F.Cu",
        "end_layer": "B.Cu",
        "minimum_count": 2
      }
    ]
  }
}
```

The check counts distinct centers matching the net, kind and span. It does
not establish a routed connection to a particular pad or a manufactured
connection. The project must review the count and scope independently.

For a pad-specific requirement, use `pcb_pad_via_span_map` with the same
requirement fields and add `pad` and `footprint` to each entry. The native
pad must match the fitted footprint and net. Only via centers in its native
copper component count. The connection may run through other copper.
An optional positive `maximum_center_distance_nm` restricts the count to
via centers within that straight-line distance of the unique physical pad
center. The boundary is inclusive. Multiple physical pad centers leave the
distance requirement unverified. This distance does not measure routed length.

### Reviewed connector supply/return loop loss

A connector rating requirement may include `loop_loss_limits`. Each entry
names distinct `supply_contact_id` and `return_contact_id`, a
`maximum_loop_current_a`, inclusive `maximum_loop_drop_v` and
`maximum_loop_power_w`, and a `basis`. Both contacts require reviewed
`loss_limit` resistances and sufficient individual current bounds. The
project establishes that the same current flows through both contacts at the
reviewed operating point. The check compares I × (R_supply + R_return) and
I² × (R_supply + R_return). Both native assignments must match. Cable loss,
parallel sharing, and transient behavior remain outside this calculation.

An optional `voltage_budget` on each loop supplies
`minimum_source_voltage_v`, `minimum_load_voltage_v`, and `basis`. The
conservative load voltage is the minimum source voltage minus the combined
contact drop. Other wiring and source losses require separate budgets.

The voltage budget can include `maximum_external_loop_resistance_ohm` and
`external_resistance_basis` together to cover reviewed cable and trace
resistance. This affects load-terminal voltage. Contact power and drop
limits continue to cover the two contacts alone.

A loop may also specify `total_power_budget` with
`maximum_total_power_w`, `maximum_external_resistance_ohm`, and `basis`.
The check compares I² times the sum of both contact and external resistance
against the total dissipation allowance. It leaves the contact-only power
check independent. Use reviewed resistance bounds for the operating conditions.

### Reviewed single-pulse connector temperature

A rated contact may include `pulse_thermal_budget` with
`maximum_initial_temperature_c`, `maximum_contact_temperature_c`,
`impedance_valid_duration_s`, `maximum_impedance_c_per_w`,
`initial_temperature_basis`, and `impedance_basis`. The contact also needs
reviewed loss and pulse limits. The screen adds I²R times the applicable
impedance to the initial temperature. Repeated pulses require a separately
reviewed periodic impedance model and are outside this single-pulse screen.

For a reviewed periodic pulse train, add `periodic_thermal_budget` with
`minimum_valid_period_s`, `maximum_valid_duration_s`,
`maximum_peak_impedance_c_per_w`, and `basis`. The contact also requires
`pulse_thermal_budget` and `repetition_limit`. The initial-temperature bound
and contact-temperature limit come from the thermal budget. The periodic
impedance must cover the stated train and initial conditions. The screen
uses peak I²R and the reviewed peak impedance.

The periodic budget may additionally specify `minimum_valid_off_time_s`
and `off_time_basis` together. The shortest period minus the longest pulse
must meet this reviewed recovery interval.

Set `initial_thermal_reference` to `steady-state` in the pulse budget to
require its initial temperature bound to cover the contact's reviewed DC
steady-state estimate. This requires `thermal_limit` and includes its
optional external heat bound. A failed initial comparison leaves the
transient temperature unevaluated.

### Reviewed connector current derating curves

A contact may specify `current_derating` with a maximum operating temperature,
temperature and curve bases, and at least two ordered temperature/current
points. Current must be nonincreasing. The check interpolates within the
reviewed range and applies the contact utilization fraction to the smaller
of the curve and existing allowable current. It does not extrapolate.

An optional `thermal_reference` of `ambient` or `contact` requires the
contact's thermal limit and loss bound. The reference check compares the
reviewed ambient or calculated steady-state contact temperature with the
curve evaluation temperature. Pulse peak temperature needs its own review.

The `contact-peak` thermal reference uses the reviewed single-pulse or
periodic peak impedance and initial temperature. It requires a pulse thermal
budget and its applicable scope. An invalid initial or impedance scope leaves
the peak-reference comparison unevaluated.

When a contact also has a steady-state thermal limit, its maximum contact
temperature bounds the transient calculation as well. The effective ceiling
is the lower of the thermal and pulse-budget ceilings. A linked steady-state
initial temperature includes the larger of DC and reviewed periodic
mean-square heating, plus any configured external heat.

Parallel demand, allocation and open-contact capacity use the reviewed
temperature-dependent current allowance where configured. An out-of-range
curve or an unestablished thermal reference contributes no capacity to this
necessary bound. Passing the capacity screen still requires a separately
reviewed allocation to establish current sharing.
