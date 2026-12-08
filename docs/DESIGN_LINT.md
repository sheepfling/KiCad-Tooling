# Design lint and project review decisions

Design lint finds patterns that merit review in a source-bound KiCad netlist. It
cannot infer whether matching connector pins should share a net. The project
repository owns the pinout, electrical requirements, and decisions about each
finding. Tooling owns the rules and report format.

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

A separate native fixture now checks the same-net Ethernet TX case against
this existing rule. It exports a distinct-net control and a `TDP`/`TDN`
same-net fault twice on KiCad 10.0.0 and 10.0.5; the finding retains the PHY
reference, recognized pair, and assigned net. Run it with
`KICAD_RUN_NATIVE_ETHERNET_DATA_SAME_NET_FIXTURES=1` and
`tests/test_ethernet_data_pair_same_net_native_fixture_lane.py` under
`design_lint and interface_lint and native_kicad`. The tooling-owned fault and
control are described in the
[fixture README](../tests/fixtures/design_lint/ethernet-data-pair-same-net-native/README.md).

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

## Review open named active pins on singleton IC symbols

`component.unreviewed_open_named_active_pin` emits a per-pin prompt when a fitted `U` or `IC`
reference has a meaningful native pin function, an active electrical type, a native pin-number
inventory that records the pin, no net assignment, and a native symbol identity that occurs once
among fitted non-connectors. Repeated native symbols remain with peer-pin checks. Recognized
supply, return, and shield functions, generic pin labels, connectors, DNP components, and missing
native netlist digests are excluded. The rule is `off` by default because intentional no-connects
are common; a project can select `review`, `block`, or `off`, and can ignore an exact finding with
a reason. An exported
netlist does not distinguish a KiCad no-connect marker from an omitted connection, infer that a pin
must be wired, establish protocol or interface direction, or prove PCB continuity. The native
adapter is tested on exact KiCad 10.0.0 and 10.0.5 images. See the
[source-hashed synthetic fault/control](../tests/fixtures/design_lint/component-open-active-pin-native/README.md).

Native ERC also reports `pin_not_connected` for U1.2 in the synthetic fault on
both tested versions and is clear of that finding in the assigned control.
This rule adds an individually configurable review disposition; it has no
unique open-pin detection over ERC in the tested case.

```sh
.venv/bin/python -I -m pytest tests/test_component_unreviewed_open_named_active_pin.py \
  tests/test_design_lint_mcp_parity_unreviewed_open_active_component_pin.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.unreviewed_open_named_active_pin")'
```

Set `KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES=1` to include the exact-version native
fault/control lane in `tests/test_component_unreviewed_open_active_pin_native.py`.

## Review assigned pins named NC

`component.nc_named_pin_assigned` prompts when a fitted component pin's exact normalized native
function is `NC` and the native netlist assigns it to exactly one net. It is `off` by default:
`NC` can mean no internal connection, a do-not-connect instruction, or another component-specific
role. Projects can select `review`, `block`, or `off`, and can ignore an exact finding with a
reason. The prompt does not establish the required connection or prohibit one; use the approved
component pinout to decide. Missing or ambiguous pin evidence stays quiet. The native lane exports
the synthetic fault and explicit no-connect control twice on digest-pinned KiCad 10.0.0 and 10.0.5.
ERC does not report a pin-specific NC violation in the connected fault, so this provides a distinct
review cue for that case. The export still does not prove PCB copper continuity. See the
[source-hashed synthetic fixtures](../tests/fixtures/design_lint/component-nc-pin-assigned-native/README.md).

```sh
.venv/bin/python -I -m pytest \
  tests/test_component_nc_named_pin_assigned.py \
  tests/test_design_lint_mcp_parity_nc_named_pin_assigned.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.nc_named_pin_assigned")'
```

Set `KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES=1` to include the exact-version lane in
`tests/test_component_nc_named_pin_native.py`.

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
```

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

## Review separately numbered power supply nets

`net.numbered_power_rails` asks for review when explicit net names share a
recognized supply stem but have different numeric indexes. The bounded
vocabulary includes positive labels such as `+5V_1` and `CH2_VDD`, plus
explicitly negative numeric-voltage labels such as `-5V_1` / `-5.0V-2` and
`CH2_-5V` / `CH3_-5.0V`. Compact suffixes, symbolic names such as `VEE1`,
mixed polarities, and different voltage magnitudes remain outside the check.

This is a configurable `review` clue. Separate numbered rails may be
intentionally isolated or driven by independent sources; matching names do not
require a tie and do not establish actual voltage or PCB continuity. Project
policy can keep review, block, turn the rule off, or ignore an exact finding.
The synthetic fault/control and exact-version Docker cases are recorded in the
[fixture README](../tests/fixtures/design_lint/negative-numbered-power-rails/README.md).

```sh
.venv/bin/python -I -m pytest \
  tests/test_design_lint_numbered_power_rails.py \
  tests/test_design_lint_determinism_numbered_power_rails.py \
  tests/test_numbered_negative_power_rail_native_fixture_lane.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="net.numbered_power_rails")'
```

## Review an enable input assigned to a return-like label

`power.enable_control_tied_to_return` emits REVIEW for a fitted native input
whose exact function is `EN` or `ENABLE` and whose unique net assignment has
an explicitly return-like label such as `GND`, `0V`, or `RTN`. It excludes
polarity-marked and compound function names, unassigned or ambiguous pins, DNP
components, and VSS-prefixed labels. The latter may name a negative supply.

This is a bounded prompt, not an assertion that the component is disabled or
that the connection is wrong. Pin names and net labels do not establish active
polarity, logic state, or intent; for example, a fixed active-low enable may be
valid. Project policy can promote the finding to `block`, turn it `off`, or
ignore its exact fingerprint. The native test exports synthetic fault and
control schematics with digest-pinned KiCad 10.0.0 and 10.0.5 images; it does
not inspect PCB copper.

```sh
.venv/bin/python -I -m pytest tests/test_power_enable_control_to_return.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.enable_control_tied_to_return")'

KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_power_pin_net_role_native_fixture_lane.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.enable_control_tied_to_return")'
```

## Review mapped IC supply-pin coverage

`power.component_supply_range_pin_coverage` checks each fitted component named
in the project-authored `component_supply_voltage_range_map`. It compares the
native pin-number inventory and electrical types against the map's per-pin
operating-range entries. An unmapped `power_in` pin, a missing pin inventory,
an unlisted pin with no native electrical type, or typed pins that disagree
with the inventory produces a configurable `REVIEW`. A complete map is quiet.
This rule is opt-in and requires the same authored range map used by
`power.component_supply_voltage_outside_range`.

The rule does not find components omitted from the map, establish that a
symbol represents every physical package pin, validate the authored ranges,
or prove supply voltage, connectivity, or PCB copper continuity. Treat a
complete result as coverage of the named symbol metadata only. The synthetic
fault/control and exact-version native cases are recorded in the
[fixture README](../tests/fixtures/design_lint/component-supply-voltage-range/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_component_supply_range_pin_coverage.py \
  tests/test_component_supply_voltage_range_parity.py \
  -m 'design_lint and component_lint and power_lint and design_lint_rule(rule_id="power.component_supply_range_pin_coverage")'
```

## Review split power inputs on unlike connector peers

`connector.reviewed_peer_power_input_split` asks for review when a complete,
current connector map places two unlike connectors in the same peer group and
maps contacts to the same interface signal and voltage domain, but the
schematic assigns them to different nets. It covers generic native `power_in`
or `passive` contacts with no mapped supply role, plus mapped supply-role
contacts whose native power-function categories differ (for example, VBUS and
VDD). Same-category named power pins remain with the repeated-function check.
Same-symbol, PART_ID, and same-value/footprint peers remain with their existing
checks. This can help surface a connector power pin that may have been left on
its own net, but it does not require the rails to be joined: separate sources,
filtering, and isolation may be intentional. The heuristic needs a fully
reviewed connector inventory and source-matched pin maps, and it does not prove
actual voltage or PCB continuity. Project policy can keep `review`, set
`block` or `off`, or ignore an exact finding fingerprint. See the
[synthetic fixture record](../tests/fixtures/design_lint/reviewed-peer-power-input-split-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_reviewed_peer_power_input_split.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.reviewed_peer_power_input_split")'
```

## Review electrical-type differences on connector aliases

`connector.footprint_peer_pin_electrical_type_disagreement` asks for review
when fitted connector aliases have values and footprints that match after
trimming and case-folding, complete matching pin inventories and functions,
and either no `PART_ID` on any peer or the same nonempty `PART_ID` on every
peer. Only one pin may differ in native electrical type. That target pin must
be assigned to the same exact net across peers, and another pin must provide
a common function, type, and net anchor. This can surface a symbol
inconsistency that assignment-divergence checks do not report when the target
assignments are common.

This is a review clue, not a claim that the symbols are interchangeable or
that one native type is correct. Incomplete metadata, changed functions,
multiple type differences, split or open target assignments, and missing
anchors stay quiet. Different PART_ID values, or a mix of missing and
populated PART_ID values, do not form a peer group. The check does not inspect
PCB pad mapping or copper.
Project policy may promote, disable, or exactly ignore the finding. Synthetic
and exact-version native fixtures are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-type-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_pin_type_consistency.py \
  tests/test_connector_footprint_peer_pin_type_consistency_parity.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_electrical_type_disagreement")'
```

## Review connector peer pin-function differences

`connector.footprint_peer_pin_function_disagreement` adds a REVIEW cue when
fitted connector symbols with matching nonempty `PART_ID`, value, footprint,
and complete pin inventory disagree on exactly one meaningful native pin
function, while the target pin and at least one other matching pin share exact
net assignments. Electrical types must agree across the full inventory. This
can reveal inconsistent symbol variants that ERC and net-assignment checks
cannot distinguish, but the metadata match does not prove part equivalence or
which function is correct. Missing or generic functions, multiple function
mismatches, open or split target assignments, incomplete inventory, and
missing anchors stay quiet. Project policy controls whether the finding stays
at review, blocks, is off, or is ignored by exact fingerprint. The check does
not infer PCB copper continuity. Synthetic controls and repeated KiCad
10.0.0/10.0.5 Docker exports are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-function-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_pin_function_consistency.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_function.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_function_disagreement")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_function_consistency_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_function_disagreement")'
```

## Review generic connector peer pin-function metadata

`connector.footprint_peer_pin_function_metadata_incomplete` adds a separate
REVIEW cue when fitted connector symbols with the same nonempty `PART_ID`,
value, footprint, and complete pin inventory assign one common net to exactly
one target pin, and one or more peers either omit that pin's function name or
use a generic name while another peer gives it a meaningful function.
Electrical types must match across the full inventory. A different
meaningful-function pin must provide a common-net anchor. Missing function
metadata elsewhere, a mixture of missing and generic target names, or multiple
function mismatches stay quiet. This can surface incomplete symbol metadata
even where the function-difference rule stays quiet.

The signal is heuristic: `PART_ID` and matching assignments do not prove
approved part identity or pinout intent. It does not choose the correct
function, require the pin to connect, or establish PCB copper continuity.
Incomplete identity or electrical-type metadata, identical native symbols,
DNP peers, missing functions outside the target, mixed missing and generic
target names, multiple mismatches, split/open assignments,
electrical-type disagreement, and missing anchors stay quiet.
Project policy may promote, disable, or exactly ignore the finding. Synthetic
and exact-version native fixtures are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-function-metadata-native/README.md).

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_function_metadata.py \
  tests/test_design_lint_mcp_parity_connector_peer_pin_function_metadata.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_function_metadata_incomplete")'

.venv/bin/python -I -m pytest \
  tests/test_design_lint_determinism_connector_peer_pin_function_metadata.py \
  -m 'design_lint and slow and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_function_metadata_incomplete")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_function_metadata_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_function_metadata_incomplete")'
```

## Review connector peer pin-inventory differences

`connector.footprint_peer_pin_inventory_disagreement` adds a REVIEW prompt
when fitted connector peers with the same exact nonempty `PART_ID`, value, and
footprint have one named native pin in exactly one peer's complete symbol
inventory. Every common pin must have matching native function and electrical
type metadata, and at least one common pin must share one exact net assignment
across all peers. The extra pin must also have one exact assigned net. This can
surface inconsistent symbol definitions that pin-assignment checks cannot
compare because one symbol has no corresponding pin. It does not decide
whether the symbol pin is missing or intentionally omitted, require its net to
be common with peers, or establish physical part identity. Different or
missing `PART_ID`, multiple differing pins, generic extra-pin functions,
unassigned or ambiguous extra pins, incomplete metadata, and missing common-net
anchors stay quiet.
Project policy may promote, disable, or exactly ignore the finding. The check
does not inspect PCB copper. Synthetic controls and repeated KiCad 10.0.0/10.0.5
Docker exports are recorded in the
[fixture README](../tests/fixtures/design_lint/connector-peer-pin-function-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_pin_inventory_consistency.py \
  tests/test_design_lint_mcp_parity_connector_peer_inventory.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_inventory_disagreement")'

.venv/bin/python -I -m pytest tests/test_design_lint_determinism_connector_peer_pin_inventory.py \
  -m 'design_lint and slow and connector_lint and interface_lint and design_lint_rule(rule_id="connector.footprint_peer_pin_inventory_disagreement")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_pin_inventory_consistency_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_inventory_disagreement")'
```

## Review split power outputs on unlike connector peers

`connector.reviewed_peer_power_output_split` asks for review when unlike,
source-reviewed connector peers map named supply outputs to the same interface
signal and exact voltage domain but assign them to different nets. It requires
complete current pin maps, one explicit peer group, distinct native symbols
and value/footprint identity, mapped `supply` roles with authored `output`
direction, native `power_out` pins, and different recognized power-function
categories such as VBUS and VDD_OUT. Same-category outputs and common-net
controls stay quiet. Independent sources, protection, current limits, and
isolation can make split outputs intentional; the prompt does not require a
tie or establish PCB continuity. The rule defaults to `review` and can be set
to `block` or `off`, or ignored by exact fingerprint. See the
[synthetic fault/control fixtures](../tests/fixtures/design_lint/reviewed-peer-power-output-split-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_reviewed_peer_power_output_split.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.reviewed_peer_power_output_split")'
```

## Review an open named power output beside a connector peer

`connector.reviewed_peer_power_output_open` asks for review when one connector
in a fully source-matched peer group has an open named `power_out` contact and
an unlike peer assigns the same authored output signal and exact voltage domain
to one net. Both contacts must have `supply` roles, `output` directions, and
different recognized power-function categories. The open pin must have no
authored unconnected reason. Common nets are not a condition for this prompt;
the peer map provides review context and does not require a connection or name
the peer's net as a target. Documented opens, both-open cases, stale or
ambiguous maps, same-category functions, and other roles or directions stay
quiet. This is a configurable REVIEW heuristic and does not establish PCB
continuity. See the
[synthetic fixture record](../tests/fixtures/design_lint/reviewed-peer-power-output-open-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_reviewed_peer_power_output_open.py \
  tests/test_connector_reviewed_peer_power_output_open_parity.py \
  tests/test_connector_reviewed_peer_power_output_open_native.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.reviewed_peer_power_output_open")'
```

## Review an open passive power contact across unlike connector peers

`connector.reviewed_peer_passive_power_input_open` asks for review when one current,
source-matched connector map leaves a passive contact without a net, while an unlike connector in
the same explicitly reviewed peer group assigns the same interface signal and voltage domain to
exactly one net. It covers generic contacts with no mapped role, plus mapped supply-role contacts
whose native power-function categories differ, such as VBUS and VDD_IN. Same-category named power
contacts remain with the repeated-function check; native `power_in` opens remain with the existing
unconnected-power check. The peer relationship does not require the contacts to share a net, select
a target net, or establish PCB continuity; intentional opens can be documented in the connector map
or handled with an exact finding ignore. The rule defaults to `review` and can be set to `block` or
`off`. See the
[synthetic fixture record](../tests/fixtures/design_lint/reviewed-peer-power-input-split-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_reviewed_peer_power_input_split.py tests/test_connector_reviewed_peer_named_power_open.py -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.reviewed_peer_passive_power_input_open")'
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

`bus.serial_signal_on_named_rail` reviews a fitted U/IC or bounded connector
UART/USART TX/TXD, RX/RXD, CTS, RTS, DTR, DSR, DCD, or RI pin when its single
native net assignment has a recognized supply-like or return-like label. It
requires an exact supported function, complete native pin inventory, fitted
state, and one assignment.
Connector identity is a candidate clue, not an approved pinout. The default is
`review`; intentional rail straps can be ignored exactly or configured per
project.

Pin function and net label are clues, not an authored connection requirement
or proof of an electrical defect or potential. CTS/RTS may be intentionally
strapped when hardware flow control is unused. Some UART bridges expose modem
control pins that are enabled only when requested; this rule does not infer
host configuration, project use, required connections, or modem-signal
polarity. The rule skips unrecognized connectors, DNP parts, open and
ambiguous assignments, incomplete inventories, and unsupported vendor-specific
functions. It does not assess PCB copper or physical continuity. The synthetic
CTS/RTS and DTR/DSR/DCD/RI connector faults and neutral controls, along with the
existing TX/RX cases, export repeatedly on digest-pinned KiCad 10.0.0 and
10.0.5 images. The CP2102N data sheet documents optional modem-control signals
enabled when requested, as well as CTS/RTS hardware handshaking, on one example
UART bridge
([Silicon Labs CP2102N data sheet][cp2102n-data-sheet]).
See the [connector fixture note][serial-connector-rail-fixture] and the
[IC fixture note](../tests/fixtures/design_lint/serial-tx-rx-label-mismatch/README.md).

[cp2102n-data-sheet]: https://www.silabs.com/documents/public/data-sheets/cp2102n-datasheet.pdf

```sh
.venv/bin/python -I -m pytest tests/test_serial_signal_named_rail.py \
  tests/test_serial_connector_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_signal_on_named_rail")'

KICAD_RUN_NATIVE_SERIAL_TX_RX_LABEL_MISMATCH_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_serial_connector_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.serial_signal_on_named_rail")'
```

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
The catalog currently contains 455 active rules.

`schematic.reserved_dnp_property_collision` reviews a direct lowercase `dnp`
property on placed symbols because KiCad exports that field using the same
property name as its native Do Not Populate marker. The source-bound lint and
the netlist parser's collision handling are supported only on measured KiCad
10.0.0, 10.0.5, and 10.0.8 versions. There, parsing uses the empty native
marker when a colliding custom field is present, so the field's value does not
change fitted-part population evidence. A custom field does not determine the
intended assembly population; the finding remains REVIEW.

For KiCad 10.0.8, `pcb.drc_unresolved_netclass_assignment` recognizes both
legacy scalar assignments and the current array of class names. It reports
each assigned class absent from the complete project class list, preserving
the full array in evidence. A mixed array can still have a valid declared
class applied, so an unresolved entry prompts review without claiming that
the whole assignment falls back to `Default`. Malformed value shapes are
reviewed separately by `pcb.drc_malformed_netclass_assignment`.

For KiCad 10.0.8, `pcb.drc_netclass_pattern_unmatched` compares each explicit
non-Default class pattern with the exact named-net inventory in the current
source-hashed board. A pattern that matches no net can silently leave those
nets at Default constraints, so the rule prompts for review. Matching uses
case-sensitive KiCad-style wildcards and regular expressions. A pattern
reserved for a future board variant is an expected review case and can be
ignored through project policy. This check requires both the current
`.kicad_pro` and `.kicad_pcb`
source hashes; it skips ambiguous inputs and does not inspect copper.

For PCB and PCB-only projects on KiCad 10.0.0 or 10.0.5,
`pcb.drc_exact_net_scope_unmatched` reviews exact literal `A.NetName == '…'`
selectors in supported named custom DRC constraints when the selector has no
case-insensitive match in the current source-bound PCB net table. A renamed or
removed net can leave a custom constraint scoped to nothing. Digest-pinned
native fixtures confirm that `N1` and `n1` select the same net and that an
absent `GHOST` selector does not apply the custom track-width constraint. The
finding preserves the selector, affected rule and constraint details, and
source and native receipt identities. Its default is `review`; project policy
can select `block`, `off`, or an exact-fingerprint ignore.

This is a stale-scope prompt, not a requirement that a named net exist. A
selector may be reserved for another assembly variant. The check recognizes
only one exact literal selector on a supported constraint, skips ambiguous
case-fold-colliding board net names, and does not infer schematic intent,
inspect copper, or evaluate the electrical suitability of the constraint.
Malformed or unsupported source evidence remains governed by the existing
source-bound DRC checks.
The tooling-owned inputs are documented in the
[exact-net scope fixture record](../tests/fixtures/design_lint/pcb-drc-exact-net-scope/README.md).

For PCB and PCB-only projects on KiCad 10.0.0 or 10.0.5,
`pcb.drc_exact_netclass_scope_unmatched` reviews supported exact literal
`A.NetClass == '…'` selectors when no case-insensitive match occurs among the
class definitions, netclass assignments, or netclass pattern targets in the
current source-bound project settings. Native fixtures confirm that absent
selectors do not apply the custom track-width constraint. They also confirm
that assignment and pattern references still match even when no class
definition exists, so those references remain valid controls rather than
false positives. The finding preserves selector spellings, affected rule and
constraint details, and project, board, rule, DRC, and summary identities.
Its default is `review`; project policy can select `block`, `off`, or an
exact-fingerprint ignore.

This is a stale-scope prompt, not a requirement that a named class be declared.
A selector may be reserved for another assembly variant. The check recognizes
only a single exact ASCII class literal, skips composite, wildcard,
function-based, variable-backed, malformed, or ambiguous inputs, and does not
inspect copper, determine whether a class has assigned nets, or judge the
constraint's electrical suitability. The tooling-owned inputs are documented
in the
[exact-netclass scope fixture record](../tests/fixtures/design_lint/pcb-drc-exact-netclass-scope/README.md).

For PCB and PCB-only projects on KiCad 10.0.5,
`pcb.drc_exact_reference_scope_unmatched` reviews exact literal
`A.Reference == '…'` selectors in supported custom DRC constraints when no
case-insensitive match exists in the complete, unique footprint-reference
inventory from the current source-bound PCB. A footprint can be renamed or
removed while a saved custom rule still selects its old reference. The finding
preserves selector spellings, rule and constraint details, the board reference
inventory, and project, board, rule, DRC, and summary identities. Its default
is `review`; project policy can select `block`, `off`, or an exact-fingerprint
ignore.

Digest-pinned native fixtures show that `J1` and lowercase `j1` select the
same footprint and apply the custom edge-clearance constraint in KiCad 10.0.5.
KiCad 10.0.0 does not apply that selector in this fixture, so the lint is not
enabled there. This is a stale-scope prompt: a reference may be reserved for
another board variant. The check skips malformed or case-insensitive duplicate
footprint references, wildcard, variable, function, compound, ignored,
excluded, malformed, and unsupported rules. It does not infer schematic
intent, connector-pin similarity, electrical relationships, or copper
continuity. The tooling-owned inputs are documented in the
[exact-reference scope fixture record](../tests/fixtures/design_lint/pcb-drc-exact-reference-scope/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_drc_exact_reference_scope.py \
  tests/test_design_lint_mcp_parity_pcb_drc_exact_reference_scope.py \
  tests/test_design_lint_architecture_pcb_drc_exact_reference_scope.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.drc_exact_reference_scope_unmatched")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_drc_exact_reference_scope_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.drc_exact_reference_scope_unmatched")'
```

For PCB and PCB-only projects on KiCad 10.0.5,
`pcb.drc_exact_reference_pad_scope_unmatched` reviews exact literal
`A.Reference == '…' && A.Pad_Number == '…'` custom DRC scopes when the
footprint exists but has no pad with that number. Reference and pad-number
matching are case-insensitive, and the two conditions may appear in either
order. The complete source-bound pad inventory, rule details, and project,
board, rules, native DRC, and summary identities accompany each default
`review` finding. Project policy can select `block`, `off`, or an
exact-fingerprint ignore.

Digest-pinned native fixtures confirm that KiCad 10.0.5 applies the selector
for existing `J1` pad `1` and does not apply it for absent pad `9`; KiCad
10.0.0 does not apply these selectors in this fixture, so the lint is limited
to 10.0.5. Missing footprint references remain covered by
`pcb.drc_exact_reference_scope_unmatched`. A pad number can be reserved for
another board variant, so this check prompts for review and does not declare a
missing-pin electrical defect. It does not compare schematic intent, infer
connector-pin similarity, or establish copper continuity. Tooling-owned cases
are in the
[exact-reference pad-scope fixture record](../tests/fixtures/design_lint/pcb-drc-exact-reference-pad-scope/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_drc_exact_reference_pad_scope.py \
  tests/test_design_lint_mcp_parity_pcb_drc_exact_reference_pad_scope.py \
  tests/test_design_lint_architecture_pcb_drc_exact_reference_pad_scope.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.drc_exact_reference_pad_scope_unmatched")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_drc_exact_reference_pad_scope_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.drc_exact_reference_pad_scope_unmatched")'
```

```sh
.venv/bin/python -I -m pytest tests/test_pcb_drc_exact_netclass_scope.py \
  tests/test_design_lint_mcp_parity_pcb_drc_exact_netclass_scope.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.drc_exact_netclass_scope_unmatched")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_drc_exact_netclass_scope_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.drc_exact_netclass_scope_unmatched")'
```

```sh
.venv/bin/python -I -m pytest tests/test_pcb_drc_exact_net_scope.py \
  tests/test_design_lint_mcp_parity_pcb_drc_exact_net_scope.py \
  tests/test_design_lint_architecture_pcb_drc_exact_net_scope.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.drc_exact_net_scope_unmatched")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_drc_exact_net_scope_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.drc_exact_net_scope_unmatched")'
```

### Placed schematic symbol has no embedded definition

`schematic.missing_embedded_symbol_definition` compares each placed symbol's
exact `lib_id` with the direct symbol identities in that source file's embedded
`lib_symbols` section. A missing match produces a source-hashed review with the
schematic path, line, reference, UUID, and library ID. It does not check the
definition's pins against a datasheet or establish that the symbol is wired
correctly. The rule is default-review and can be configured to `block`, `off`,
or an exact-fingerprint ignore.

The digest-pinned KiCad 10.0.5 fixture confirms the practical failure mode:
netlist export succeeds but omits the placed connector when its definition is
missing. That native behavior is measured only on this synthetic fixture and
KiCad image.

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_missing_embedded_symbol_definition.py \
  tests/test_design_lint_mcp_parity_schematic_missing_embedded_symbol_definition.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.missing_embedded_symbol_definition")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_missing_embedded_symbol_definition_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.missing_embedded_symbol_definition")'
```

### Placed schematic library ID has duplicate embedded definitions

`schematic.duplicate_embedded_symbol_definition` reviews a direct placed
symbol whose exact `lib_id` appears more than once in that schematic's direct
embedded `lib_symbols` section. The finding includes the source path and hash,
each duplicate definition line, and placed references. It does not choose the
intended definition; even identical duplicates need review because a later
edit can make them diverge. Unused duplicate IDs are ignored.

The digest-pinned KiCad 10.0.5 fixture accepts a conflicting duplicate
definition and exports J1's `USB_GND` pin as 9 instead of the intended pin 4.
That result is specific to the synthetic fixture and pinned image. A unique
definition still needs independent review against the intended connector and
datasheet. This rule defaults to REVIEW and supports project review, block, off,
and exact-fingerprint ignore decisions.

The tooling-owned fault and control sources are described in the
[duplicate-symbol fixture README](../tests/fixtures/design_lint/duplicate-embedded-symbol-definition/README.md).

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_duplicate_embedded_symbol_definition.py \
  tests/test_design_lint_mcp_parity_schematic_duplicate_embedded_symbol_definition.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.duplicate_embedded_symbol_definition")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_duplicate_embedded_symbol_definition_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.duplicate_embedded_symbol_definition")'
```

### Conflicting Value properties on a placed schematic symbol

`schematic.conflicting_placed_value_properties` reviews a direct placed
symbol that contains multiple `Value` properties with different exact values.
The finding retains the reference, UUID, source path and SHA-256, every value,
and the source line for each property. Identical repeated values are quiet, as
are duplicate `Value` properties inside an embedded library definition when
the placed instance has a single value. This check covers KiCad 10.0.8 only;
other patches are outside the measured behavior.

The digest-pinned KiCad 10.0.8 export accepts a placed-symbol duplicate and
uses its last `Value` in the exported netlist. The same test repeats unique,
identical-value, and embedded-library duplicate controls. The result is a
source ambiguity prompt, not a decision about the intended part, BOM, or
electrical behavior. The default is REVIEW, with project review, block, off,
and exact-fingerprint ignore options.

KiCad documents that placed symbol fields can be edited separately from their
library symbols in the
[Eeschema symbol properties guide](https://docs.kicad.org/10.0/en/eeschema/eeschema.html).
This lint limits itself to duplicate direct `Value` fields on placed symbols.
The tooling-owned sources are described in the
[fixture README](../tests/fixtures/design_lint/conflicting-placed-value/README.md).

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_value.py \
  tests/test_design_lint_mcp_parity_schematic_conflicting_placed_value.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.conflicting_placed_value_properties")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_value_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.conflicting_placed_value_properties")'
```

### Conflicting Footprint properties on a placed schematic symbol

`schematic.conflicting_placed_footprint_properties` reviews a direct placed
symbol that contains multiple `Footprint` properties with different exact
values. The finding retains the reference, UUID, source path and SHA-256, every
footprint value, and the source line for each property. Identical repeated
values are quiet, as are duplicate `Footprint` properties inside an embedded
library definition when the placed instance has one direct value. This check
covers KiCad 10.0.8 only; other patches are outside the measured behavior.

The digest-pinned KiCad 10.0.8 export accepts a conflicting placed-symbol
duplicate and emits its last `Footprint` value in the exported netlist. The same
test repeats unique, identical-value, and embedded-library duplicate controls.
The result is a source ambiguity prompt, not a decision about the intended
footprint, library correctness, pad mapping, or PCB placement. The default is
REVIEW, with project review, block, off, and exact-fingerprint ignore options.

The tooling-owned sources are described in the
[fixture README](../tests/fixtures/design_lint/conflicting-placed-footprint/README.md).
Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_footprint.py \
  tests/test_design_lint_mcp_parity_schematic_conflicting_placed_footprint.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.conflicting_placed_footprint_properties")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_footprint_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.conflicting_placed_footprint_properties")'
```

### Conflicting Reference properties on a placed schematic symbol

`schematic.conflicting_placed_reference_properties` reviews a direct placed
symbol that contains multiple `Reference` properties with different exact
values. It retains both values and source lines with the symbol UUID, source
path, and source SHA-256. Identical repeated values and conflicts confined to
embedded library definitions are quiet. The measured boundary is KiCad 10.0.0,
10.0.5, and 10.0.8.

Digest-pinned native exports accept the conflicting fields, identify the
component from its instance path, and omit the conflicting placed values from
the exported component properties. This is a source-inconsistency prompt; it
does not determine the intended annotation or verify repeated-sheet reference
mapping. The default is REVIEW, with project review, block, off, and
exact-fingerprint ignore options.

The tooling-owned sources are described in the
[fixture README](../tests/fixtures/design_lint/conflicting-placed-reference/README.md).
Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_reference.py \
  tests/test_design_lint_mcp_parity_schematic_conflicting_placed_reference.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.conflicting_placed_reference_properties")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_reference_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.conflicting_placed_reference_properties")'
```

### Conflicting Datasheet properties on a placed schematic symbol

`schematic.conflicting_placed_datasheet_properties` reviews a direct placed
symbol that contains multiple `Datasheet` properties with different exact
values. It retains the values and source lines with the symbol UUID, source
path, and source SHA-256. Identical repeated values and conflicts confined to
embedded library definitions are quiet. The measured boundary is KiCad 10.0.0,
10.0.5, and 10.0.8.

Digest-pinned native netlist exports accept the conflicting fields and retain
only the later direct value in the component's exported `Datasheet` field.
This is a source-inconsistency prompt; it does not select the correct URL,
verify that a datasheet is reachable or accurate, or establish BOM, electrical,
or manufacturing correctness. The default is REVIEW, with project review,
block, off, and exact-fingerprint ignore options.

The tooling-owned sources are described in the
[fixture README](../tests/fixtures/design_lint/conflicting-placed-datasheet/README.md).
Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_datasheet.py \
  tests/test_design_lint_mcp_parity_schematic_conflicting_placed_datasheet.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.conflicting_placed_datasheet_properties")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_datasheet_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.conflicting_placed_datasheet_properties")'
```

### Conflicting custom fields on a placed schematic symbol

`schematic.conflicting_placed_custom_properties` reviews a placed symbol with
two or more direct user-defined fields that have the same exact name and
different values. The finding retains each value and source line with the
placed reference, UUID, source path, and SHA-256. Identical duplicates, fields
with distinct names (including case-distinct names), standard fields, DNP,
KiCad-reserved `ki_` fields, and conflicts only in embedded library symbols are
quiet. This review is bounded to the digest-pinned KiCad 10.0.0, 10.0.5, and
10.0.8 profiles.

Native exports accept the synthetic duplicate `MFR_PN` values and retain one
field: KiCad 10.0.0 and 10.0.5 keep the second value, while 10.0.8 keeps the
first. This prompts review of the intended metadata; it does not select a
manufacturer part number or establish BOM, electrical, or manufacturing
correctness. KiCad documents the five default fields, arbitrary additional
field names, and the reserved `ki_` prefix in the
[Eeschema symbol fields guide](https://docs.kicad.org/10.0/en/eeschema/eeschema.html).
The tooling-owned cases and their hashes are in the
[fixture README](../tests/fixtures/design_lint/conflicting-placed-custom-properties/README.md).
The default is REVIEW, with project review, block, off, and exact-fingerprint
ignore options.

Run source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_custom_properties.py \
  tests/test_design_lint_mcp_parity_schematic_conflicting_placed_custom_properties.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.conflicting_placed_custom_properties")'
```

Run the digest-pinned native regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_conflicting_placed_custom_properties_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.conflicting_placed_custom_properties")'
```

### Schematic object UUID repeats across source files

`schematic.duplicate_object_uuid` reviews a UUID value that appears in
multiple direct object UUID fields across the unique source files in one
verified schematic tree. The finding includes source paths and hashes, the
UUID, source lines, and object kinds for each occurrence. KiCad uses UUIDs as
unique identifiers when maintaining schematic to PCB symbol links (see the
[KiCad Eeschema documentation] for details). This check reports a source
identity collision for human review; it does not claim that every duplicate
changes exported connectivity or PCB behavior.

The scan reads each unique file once, so a hierarchical sheet reused at
multiple paths is not compared with itself. Tooling-owned fault/control pairs
cover a placed connector pin repeated within one file and a wire UUID repeated
across two different sheet files. KiCad 10.0.5 accepts each source and exports
the same netlist as its control; these observations cover those object types
and fixture structures only. The rule is default-review and can be set to
`block`, `off`, or an exact-fingerprint ignore by project policy. The
fault/control sources and native commands are recorded in the
[within-file UUID fixture README][duplicate-object-uuid-fixture] and the
[cross-file UUID fixture README][duplicate-object-uuid-cross-file-fixture].

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_duplicate_object_uuid.py \
  tests/test_design_lint_mcp_parity_schematic_duplicate_object_uuid.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.duplicate_object_uuid")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_duplicate_object_uuid_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.duplicate_object_uuid")'
```

[KiCad Eeschema documentation]: https://docs.kicad.org/10.0/en/eeschema/eeschema.html
[duplicate-object-uuid-fixture]:
  ../tests/fixtures/design_lint/schematic-duplicate-object-uuid/README.md
[duplicate-object-uuid-cross-file-fixture]:
  ../tests/fixtures/design_lint/schematic-duplicate-object-uuid-across-files/README.md

### PCB object UUID repeats within one board source

`pcb.duplicate_object_uuid` reviews a canonical UUID assigned to multiple
direct `(uuid ...)` or legacy `(tstamp ...)` identity fields in the exact
source-hashed board. KiCad 10.0.0 and 10.0.5 map these spellings to the same
zone identity field ([10.0.0 parser][kicad-pcb-parser-100],
[10.0.5 parser][kicad-pcb-parser-105]).
The rule applies to PCB and PCB-only projects configured for either version.
Evidence names the UUID, each occurrence line, object type, field spelling,
and the board's repository path and SHA-256. Unsupported patch versions,
malformed board roots, and noncanonical UUID text are outside the predicate.

This is a source identity review prompt. In tooling-owned synthetic fixtures,
KiCad 10.0.0 and 10.0.5 accepted two disconnected tracks with the same UUID
and reported both under that identifier in dangling and unconnected DRC
diagnostics. A separate zone/track fault changes only a zone `tstamp` to match
a track `uuid`; the dangling-track diagnostic then resolves to the zone in both
versions, while the distinct-identity control resolves to the track. Another
fault gives a footprint the UUID of a track; both versions resolve the
dangling-track record to `Footprint J1`, while the control resolves to the
track. These measurements support reviewing repeated board identities; they
do not imply an electrical or layout fault. The rule defaults to REVIEW and
supports project review, block, off, and exact-fingerprint ignore decisions. See the
[PCB UUID fixture README](../tests/fixtures/design_lint/pcb-duplicate-object-uuid/README.md) for
source hashes and pinned native details.

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_duplicate_object_uuid.py \
  tests/test_design_lint_mcp_parity_pcb_duplicate_object_uuid.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.duplicate_object_uuid")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_pcb_duplicate_object_uuid_native.py \
  -m 'design_lint and pcb_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="pcb.duplicate_object_uuid")'
```

### Placed and embedded symbol pin numbers differ

`schematic.embedded_symbol_pin_number_mismatch` compares a placed symbol's pin
instance records with the pin numbers in its unique embedded definition. It
reports a default-review finding when the definition has exactly one
pin-bearing unit/convert group matching the placed symbol and the sorted
pin-number multisets differ. For nonzero units, the comparison also includes
the matching unit-0 shared pins for the same convert. Other units and converts
do not contribute pins. Evidence includes both lists and their unmatched values.
heuristic cannot decide which representation matches design intent; a reviewer
should check the approved symbol source, datasheet, and connector requirement.

Groups with unsupported unit/convert suffixes, malformed pin records,
ambiguous library IDs, duplicate selected groups, or multiple matching unit-0
groups are skipped. A unit-0 placed symbol is compared only with its own
matching group.
Matching lists do not establish electrical connectivity or PCB copper return
continuity. The digest-pinned KiCad 10.0.5 single-unit fixture exports
`USB_GND` on J1.4 in the control and J1.9 after the embedded number changes.
The multi-unit fixture selects unit 2 while unit 1 contains separate pins;
KiCad exports `USB_GND` on J1.5 in the control and J1.9 after only unit 2's
embedded pin number changes. With a unit-0 pin added, both exports keep
`USB_SHARED` on J1.8 while the same selected pin change moves `USB_GND` from
J1.5 to J1.9. These results are limited to the tooling-owned fixtures and
pinned KiCad image. See the
[fixture record](../tests/fixtures/design_lint/embedded-symbol-pin-number-mismatch/README.md).

Run the source and CLI/MCP regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_schematic_embedded_symbol_pin_number_mismatch.py \
  tests/test_design_lint_mcp_parity_schematic_embedded_symbol_pin_number_mismatch.py \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.embedded_symbol_pin_number_mismatch")'
```

Run the exact native fault/control regression with:

```sh
KICAD_RUN_NATIVE_SCHEMATIC_SYMBOL_INTEGRITY_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_schematic_embedded_symbol_pin_number_mismatch_native.py \
  -m 'design_lint and schematic_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="schematic.embedded_symbol_pin_number_mismatch")'
```

### Numeric-only generic contacts open across connector peers

`connector.generic_peer_pin_open_outlier` asks for review when a fitted
connector peer has a numeric-only contact open while comparable peers assign
that pin to one common net, and another contact provides a shared-net anchor.
Peers may use one exact symbol or distinct symbol aliases with the same native
`PART_ID`; alias comparisons also require matching nonempty value and
footprint. Both forms require complete matching native pin inventories and
function/electrical-type metadata. Source-matched pin maps,
not-applicable connector decisions, DNP parts, separate reviewed peer groups,
and groups without a shared anchor stay quiet. KiCad's native netlist represents
an explicit no-connect and an ordinary open identically, so either can prompt;
use a source-matched connector map or an exact reviewed ignore to record an
intentional open. The evidence does not identify the contact's role or require
it to connect. Projects can set the rule to `review`, `block`, or `off`.

Select the synthetic and architecture regressions with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_numeric_peer_open_outlier.py \
  tests/test_design_lint_architecture_numeric_peer_open_outliers.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.generic_peer_pin_open_outlier")'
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

### Project-authored per-net track-angle DRC coverage

`pcb.track_angle_rule_coverage` reviews each explicitly mapped PCB net against
the source-bound native `.kicad_dru`. It requires a uniquely named
`track_angle` constraint with the exact `A.NetName` condition and matching
unitless integer degree bounds. It also checks that the rule is blocking, the
global track-angle check is not downgraded, no check or exclusion suppresses
it, and no later possibly overlapping track-angle rule can take precedence.
This rule defaults to REVIEW and only runs when a project authors a
`pcb_track_angle_map`:

```json
{
  "design_lint": {
    "pcb_track_angle_map": {
      "schema_version": "1",
      "basis": "Reviewed interface routing requirement, revision 2",
      "requirements": [
        {
          "id": "clock-output-angle",
          "basis": "Keep the routed clock output within the approved angle range",
          "net": "CLOCK_OUT",
          "rule_name": "clock-output-angle",
          "minimum_degrees": 150,
          "maximum_degrees": 180
        }
      ]
    }
  }
}
```

The named rule in the project `.kicad_dru` must match that declaration:

```scheme
(version 1)
(rule "clock-output-angle"
  (condition "A.NetName == 'CLOCK_OUT'")
  (severity error)
  (constraint track_angle (min 150) (max 180)))
```

The map records the decision; it does not discover which nets require an angle
limit or choose universal limits. Native KiCad DRC evaluates the actual track
geometry. The coverage audit has native fault/control evidence only for the
digest-pinned KiCad 10.0.0 and 10.0.5 images; another version remains
unconfirmed. No rule-coverage match proves manufacturing quality or
design-specific routing suitability.

Run the focused synthetic, CLI/MCP, selector, and architecture regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_rule_coverage.py \
  tests/test_design_lint_mcp_parity_pcb_track_angle.py \
  tests/test_design_lint_architecture_pcb_track_angle.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_angle_rule_coverage")'
```

The native lane uses tooling-owned fixture boards and the pinned images:

```sh
KICAD_RUN_NATIVE_TRACK_ANGLE_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.track_angle_rule_coverage")'
```

See [LINT-448][lint448-track-angle] and the
[synthetic fixture note][track-angle-fixture].

### Native track-angle rules omitted from geometry review

`pcb.track_angle_unmapped_native_rule` prompts when an exact per-net native
`track_angle` rule targets a net absent from `pcb_track_angle_map` while
`pcb.track_angle_geometry_review` is enabled. It uses the same source-bound
native DRC evidence as the coverage check above. The prompt asks whether the
net should be included in geometry review; it does not say the native rule is
wrong or choose an angle limit. Wildcard, combined, and variable-backed
conditions are skipped because their single-net scope is not certain. This
rule defaults to REVIEW when applicable and can be set to `off` independently.

Run its focused synthetic and architecture regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_unmapped_rules.py \
  tests/test_design_lint_mcp_parity_pcb_track_angle.py \
  tests/test_design_lint_architecture_pcb_track_angle.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_angle_unmapped_native_rule")'
```

### Opt-in track-angle geometry cross-check

`pcb.track_angle_geometry_review` independently measures configured route
angles and reports a mapped corner with its net, board coordinate, track UUIDs,
and measured value. It is **off by default**. To enable it, add this project
override beside the same `pcb_track_angle_map` shown above:

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "pcb.track_angle_geometry_review",
        "mode": "review",
        "reason": "Cross-check approved track-angle requirements against native geometry"
      }
    ]
  }
}
```

The checker measures only reciprocal endpoint contacts between two straight
segments on the same net and layer, with no pad or via at the shared vertex.
It skips arcs, branches, pads, vias, ambiguous contact records, and contacts at
a segment's mid-span. A skipped vertex produces no angle conclusion. The
project still owns the nets and integer-degree bounds; this check does not set
a universal corner policy. Use `mode: "block"` to promote findings or
`mode: "off"` to disable the check for that project. Existing exact-fingerprint
ignores can record reviewed exceptions.

This check adds an independent measurement and useful PCB coordinates beside
the native DRC result. It does not claim unique detection when KiCad's authored
`track_angle` rule already catches the same mapped corner. Native fault/control
snapshots are validated only on digest-pinned KiCad 10.0.0 and 10.0.5.

Run the focused unit, selector, and architecture regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_geometry.py \
  tests/test_design_lint_architecture_pcb_track_angle_geometry.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_angle_geometry_review")'
```

The native snapshot lane uses the synthetic fault and collinear control in the
digest-pinned containers:

```sh
KICAD_RUN_NATIVE_TRACK_ANGLE_GEOMETRY_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_geometry_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.track_angle_geometry_review")'
```

See [LINT-449](DESIGN_LINT_BACKLOG.md) and the
[cohort source screen](DESIGN_LINT_COHORT_TRIALS.md).

### Opt-in short track-width island review

`pcb.track_width_island_review` flags a short, narrow run between wider routed
segments as a review prompt. It is off by default and requires a
project-authored maximum island length. This is a geometric consistency cue;
it does not decide whether the width is electrically adequate or the change is
intentional.

Configure the threshold and enable the rule in `project.json`:

```json
{
  "design_lint": {
    "pcb_track_width_consistency_map": {
      "schema_version": "1",
      "basis": "Reviewed board-level width-island triage threshold",
      "max_island_length_um": 3000
    },
    "rules": [
      {
        "rule_id": "pcb.track_width_island_review",
        "mode": "review",
        "reason": "Review short width changes on routed nets"
      }
    ]
  }
}
```

For a finding, the lint reports the net, copper layer, narrow and adjacent
widths, measured length, and exact track UUIDs from the source-bound native
PCB snapshot. It groups adjacent segments at the same width. A candidate is
emitted only when the full interior run is no longer than the authored
threshold and is narrower than both adjacent runs. Use `mode: "block"` only
when that review prompt is part of the project's accepted gate; existing
exact-fingerprint ignores can record reviewed exceptions. A project can set
the rule to `off` independently.

The analyzer traverses simple reciprocal straight-segment chains on one net
and copper layer. It skips arcs, branches, pads, vias, ambiguous contacts,
incomplete endpoints, mid-span contacts, and zone-only copper. The threshold
applies board-wide; this setting does not author expected widths for individual
nets. The rule does not calculate ampacity, impedance, clearance justification,
pad neck-down behavior, or manufacturer capability, and it does not replace
native DRC or the project's explicit width requirements. Unsupported KiCad
versions and unavailable snapshots produce incomplete evidence instead of a
clean result. Native fixtures currently validate KiCad 10.0.0 and 10.0.5.

Run the host, CLI/MCP parity, and architecture slices:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_width_islands.py \
  tests/test_design_lint_mcp_parity_pcb_track_width_island.py \
  tests/test_design_lint_architecture_pcb_track_width_island.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_width_island_review")'
```

The Docker lane repeats synthetic fault and control boards on exact KiCad
versions and confirms the default native DRC reports stay clear for those
cases:

```sh
KICAD_RUN_NATIVE_TRACK_WIDTH_ISLAND_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_track_width_islands_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.track_width_island_review")'
```

The tooling-owned boards and their limited comparison scope are documented in
the [synthetic fixture README](../tests/fixtures/design_lint/pcb-track-width-islands/README.md).

See [LINT-666](DESIGN_LINT_BACKLOG.md#lint-666--review-short-pcb-track-width-islands) and the
[cohort source screen](DESIGN_LINT_COHORT_TRIALS.md#source-screen-kicad-tools-width-consistency-heuristic).

### Solder-mask minimum-web decision and setting coverage

`pcb.solder_mask_web_requirement_coverage` compares a project's authored
minimum web width with the native PCB setup setting. It is off by default.
`pcb.solder_mask_web_requirement_unconfigured` prompts by default when the
project has no authored minimum-web decision. Neither rule supplies a universal
threshold. A project can record a specific minimum from its reviewed
fabrication basis or set `minimum_web_um` to `0` to record that no specific
minimum is specified.

```json
{
  "design_lint": {
    "pcb_solder_mask_web_map": {
      "schema_version": "1",
      "basis": "Approved fabricator solder-mask web minimum",
      "minimum_web_um": 100
    },
    "rules": [
      {
        "rule_id": "pcb.solder_mask_web_requirement_coverage",
        "mode": "review",
        "reason": "Keep the native board setting aligned with the approved fabrication requirement"
      }
    ]
  }
}
```

The source-bound comparison reports a missing or weaker `solder_mask_min_width`
setting and the exact integer-nanometer comparison. A zero requirement accepts
KiCad's documented zero default and is useful only as an explicit project
decision; it does not assert a fabrication capability. The comparison supports
KiCad 10.0.0 and 10.0.5; other versions produce incomplete evidence while the
rule is enabled. Projects can select REVIEW, BLOCK, or OFF and use the existing
fingerprint ignore lifecycle.

The unconfigured-decision prompt uses the current PCB source hash and KiCad
version. Add `pcb_solder_mask_web_map` with either a reviewed positive minimum
or an explicit zero decision to clear it. Projects can also disable the prompt
with a reason when the decision does not apply. Missing source hashes and
unvalidated KiCad versions stay incomplete; the prompt does not claim a
geometry violation or select a threshold.

This closes configuration coverage only. Native DRC remains responsible for
checking aperture geometry. The check does not prove native DRC severity is
enabled, account for every footprint bridge exception, establish a
manufacturer's capability, or approve the fabrication output. KiCad describes
this global value as a minimum distance between openings and advises using the
fabricator's recommendations; see the [KiCad 10 Board Setup documentation][kicad-10-board-setup].

Run the host, CLI/MCP parity, and architecture slices:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_solder_mask_web_coverage.py \
  tests/test_pcb_solder_mask_web_unconfigured.py \
  tests/test_design_lint_mcp_parity_pcb_solder_mask_web.py \
  tests/test_design_lint_architecture_pcb_solder_mask_web.py \
  -m 'design_lint and pcb_lint and (design_lint_rule(rule_id="pcb.solder_mask_web_requirement_coverage") or design_lint_rule(rule_id="pcb.solder_mask_web_requirement_unconfigured"))'
```

The Docker lane verifies both rules against source-hash-matched boards on exact
KiCad versions. For the setting mismatch and matching control, native DRC stays
clean while the authored comparison catches the mismatch. A missing decision
prompts until the project records a positive minimum or an explicit zero.

```sh
KICAD_RUN_NATIVE_SOLDER_MASK_WEB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_solder_mask_web_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and (design_lint_rule(rule_id="pcb.solder_mask_web_requirement_coverage") or design_lint_rule(rule_id="pcb.solder_mask_web_requirement_unconfigured"))'
```

See [LINT-667][lint-667-web].
The missing-decision prompt is tracked in [LINT-668][lint-668-unconfigured].

### Unmapped acute track-corner review

`pcb.unmapped_acute_track_corner_review` is an opt-in REVIEW cue for a measured
interior corner below 89.000 degrees when its net is not present in the
project's `pcb_track_angle_map`. If no map exists, each eligible corner is
unmapped. This prompt is silent for a net present in the map; mapped geometry
is checked only when `pcb.track_angle_geometry_review` is enabled separately.

Enable the cue with a project rule override:

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "pcb.unmapped_acute_track_corner_review",
        "mode": "review",
        "reason": "Review sharp route corners that lack authored angle scope"
      }
    ]
  }
}
```

The measurement uses source-bound native KiCad endpoint contacts and integer
nanometer coordinates. It only considers reciprocal contacts between two
straight segments on the same net and layer. Arcs, pads, vias, branches,
ambiguous contacts, mid-span connections, and zone-only copper are skipped.
The 89-degree threshold is a review prompt adapted from cohort documentation,
not a universal design limit. The cue checks map coverage; it does not inspect
saved native DRC rules or determine whether another rule governs that net. The
synthetic no-angle-rule fixture shows a case where native DRC emits no
`track_angle` diagnostic while the cue asks for review. This does not prove an
electrical defect or approve a quiet result. The rule defaults to `off` and
supports the usual project `review`, `block`, `off`, and exact-fingerprint
ignore controls.

Run its synthetic, CLI/MCP, and architecture regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_unmapped_acute.py \
  tests/test_pcb_track_angle_geometry_mcp_parity.py \
  tests/test_design_lint_architecture_pcb_track_angle_unmapped_acute.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.unmapped_acute_track_corner_review")'
```

The native source snapshot and default-DRC comparison use only the synthetic
acute and 135-degree control boards, with digest-pinned KiCad 10.0.0 and
10.0.5:

```sh
KICAD_RUN_NATIVE_TRACK_ANGLE_GEOMETRY_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_geometry_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.unmapped_acute_track_corner_review")'
```

### Unmapped near-right-angle track-corner review

`pcb.unmapped_right_angle_track_corner_review` is an opt-in, default-OFF cue
for measured interior corners from 89.000 through 91.000 degrees, inclusive,
when their net is absent from the project's `pcb_track_angle_map`. It asks
whether the project wants to record a routing convention; it does not treat
90-degree routing as a universal electrical or manufacturing defect. Nets
already present in the map are not prompted by this coverage cue. Geometry is
source-bound to native PCB snapshots, with exact evidence limited to digest-
pinned KiCad 10.0.0 and 10.0.5.

This narrow category is adapted from the public
[`kicad-corner-lint` source](https://github.com/94xhn/kicad-corner-lint/blob/main/kicad_corner_lint/core.py);
no implementation code is imported. The checker only considers reciprocal
endpoint contacts between two straight segments on one net and layer. It skips
arcs, pads, vias, branches, ambiguous and mid-span contacts, and zone-only
copper. It checks map coverage but not native DRC rules, so an unmapped net may
still have a separate DRC constraint. A finding asks for project review; it
does not prove a defect, and a quiet report does not approve all routing.

Select the focused regression slice with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_unmapped_right.py \
  tests/test_pcb_track_angle_geometry_mcp_parity.py \
  tests/test_design_lint_architecture_pcb_track_angle_unmapped_acute.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.unmapped_right_angle_track_corner_review")'
```

The native source capture and DRC comparison use synthetic right-angle and
135-degree control boards on the pinned KiCad images:

```sh
KICAD_RUN_NATIVE_TRACK_ANGLE_GEOMETRY_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_track_angle_geometry_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.unmapped_right_angle_track_corner_review")'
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

`connector.mapped_same_domain_supply_split_nets` prompts when two or more
fitted contacts on one connector are mapped as supplies in the same exact
`voltage_domain`, but the current native netlist assigns them to different
nets. It requires complete, source-matched connector coverage and a catalog
digest. A shared domain label does not mean the pins must share one net; a
filter, switch, protection device, separate source, or another intentional
topology may explain the split. The default is `review`, with the normal
project rule-mode and exact-fingerprint ignore controls.

Select the synthetic, parity, and pinned native regression slice with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_same_domain_supply_split.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_same_domain_supply_split_nets")'
```

Run exact KiCad 10.0.0 and 10.0.5 Docker exports with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`. The fault and valid control reuse
tooling-owned connector schematics whose native exports respectively assign
the two mapped supplies to separate nets and to one shared net. This confirms
native evidence handling; it does not establish that separate nets are wrong.

`connector.mapped_same_domain_return_split_nets` applies the same bounded
review to mapped return contacts. It prompts when fitted return contacts on
one connector share the same exact authored `voltage_domain` but are assigned
to separate native nets. A common domain label does not require common nets;
star returns, filters, protection, or isolation may make the split intentional.
Incomplete, stale, digestless, open, ambiguous, and DNP evidence is excluded.

Select its synthetic, parity, and pinned native regression slice with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_same_domain_return_split.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_same_domain_return_split_nets")'
```

Run exact KiCad 10.0.0 and 10.0.5 Docker exports with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`. The shared-node source is this rule's
valid control; the separate-net source faults this rule. Those same sources
play the opposite roles for the supply/return-sharing rule.

### Named mapped peer returns in a shared domain with split nets

`connector.mapped_named_peer_return_split_nets` prompts when fitted return
contacts on at least two connector references have the same exact authored
`voltage_domain` and the same current, reviewed `return_comparison_group`, but
use separate exact native nets. It addresses named native pin functions that
the normal repeated-return comparison cannot identify as return peers. If that
existing comparison already covers any assignment, its finding remains the
only prompt for the group.

This check requires complete source-matched connector maps, a catalog digest,
one current return-comparison group for every mapped return participant in the
domain, meaningful native pin labels that are neither generic nor already
recognized as returns, and exactly one net per pin. A group and a shared domain
set comparison scope; they do not require a common net or prove an electrical
fault, an external connection, or PCB continuity. A split may be intentional.

Select the synthetic, CLI/MCP parity, and pinned native tests with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_return_split.py \
  tests/test_design_lint_mcp_parity_mapped_peer_return_split.py \
  tests/test_connector_mapped_named_peer_return_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_named_peer_return_split_nets")'
```

Set `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` to export the tooling-owned fault
and common-net control twice with exact KiCad 10.0.0 and 10.0.5 Docker images.

### Named mapped peer signals in one domain with split nets

`connector.mapped_named_peer_signal_split_nets` prompts when fitted signal
contacts on unlike connector symbols have the same exact mapped
`interface_signal`, `voltage_domain`, and current `peer_assignment_group`, but
use separate exact native nets. It requires current complete source-matched
maps, one unambiguous net per participant, and a meaningful native pin
function. Existing repeated-pin peer checks retain cases they already cover.

These map fields set review scope only. They do not say the contacts must be
common or that separate assignments are defects. DNP, open, ambiguous, stale,
incomplete, digestless, unscoped, generic, return-like, recognized power, and
same-symbol cases are excluded or remain with existing checks. Separate routes,
switches, filters, protection, and isolation may be intentional. The rule does
not establish PCB copper continuity.

Select its synthetic, CLI/MCP parity, and pinned native cases with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_signal_split.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_split.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_named_peer_signal_split_nets")'
```

Set `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` to export the synthetic split-net
fault and common-net control twice with exact KiCad 10.0.0 and 10.0.5 Docker
images. The source hashes and ownership are recorded in:
[fixture README](../tests/fixtures/design_lint/mapped-named-peer-signal-native/README.md).

### Named mapped peer supplies in a shared domain with split nets

`connector.mapped_named_peer_supply_split_nets` prompts when fitted supply
contacts on at least two connector references have the same exact authored
`voltage_domain` and current, reviewed `supply_comparison_group`, but use
separate exact native nets. It addresses meaningful native pin functions that
the generic repeated-pin and recognized power-category checks cannot classify
as supply peers.

The check requires complete source-matched connector maps, a catalog digest,
one current supply-comparison group for every mapped supply participant in the
domain, meaningful native pin labels that are neither generic, return-like, nor
already handled as known power categories, and exactly one net per pin. A group
and shared domain set review scope; they do not require a common net or prove an
electrical fault, an external connection, or PCB continuity. Separate sources,
filters, protection, switches, and isolation may be intentional.

Select the synthetic, CLI/MCP parity, and pinned native tests with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_supply_split.py \
  tests/test_design_lint_mcp_parity_mapped_peer_supply_split.py \
  tests/test_connector_mapped_named_peer_supply_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and power_lint and design_lint_rule(rule_id="connector.mapped_named_peer_supply_split_nets")'
```

Set `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` to export the tooling-owned fault
and common-net control twice with exact KiCad 10.0.0 and 10.0.5 Docker images.

### Distinct mapped connector return domains sharing a net

`connector.mapped_return_domains_share_net` prompts when complete,
source-matched connector entries classify fitted pins as returns in distinct
authored `voltage_domain` groups, including pins on different connector
instances, but the native schematic assigns those pins to one exact net. It
gives reviewers the exact pins, net, domain labels, and interface-catalog
digest. A domain-name difference does not prove that a bond
is unintended, that the domains differ electrically, or that the PCB return
path is continuous. Stale, incomplete, digestless, open, ambiguous, and DNP
evidence is skipped. Projects can promote, disable, or ignore the finding
through the normal design-lint policy.

Select its synthetic, CLI/MCP parity, architecture, catalog, and native tests
with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_share_net.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_return_domains_share_net")'
```

Run the native lane with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` on pinned KiCad 10.0.0 and 10.0.5.
It reuses the tooling-owned two-contact fixture: the common-net source prompts
for two distinct mapped return domains, while the separate-net source stays
quiet. This tests schematic evidence handling only.

### Mapped connector return/supply scopes with isolated peers

`connector.return_supply_scope_singleton` reviews a source-matched generic
return or same-domain generic supply comparison scope when one connector
reference has no peer inside that scope. It reports that the scoped peer checks
cannot compare those contacts with the other mapped connectors. A singleton
scope can be intentional for a separate or isolated interface; the finding does
not require common nets or prove isolation. Stale or incomplete scope evidence
keeps the existing broad comparison and does not create this finding.

Select the synthetic regression slice with:

```sh
python -I -m pytest tests/test_connector_peer_comparison_scope_singleton.py \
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

### USB 2.0 D+/D- resistive bridge review

`bus.usb_dp_dm_resistive_bridge` reviews a fitted U/IC with one bounded USB
2.0 D+ and D- role in the same optional port group when each pin has one
distinct native net assignment and a fitted two-terminal resistor with known
value directly joins those nets. Zero-ohm parts are included. DNP resistors,
non-resistor passives, series resistors, multi-part paths, incomplete or
ambiguous pin assignments, and duplicate or mismatched USB roles stay quiet.
This is a heuristic only: differential termination and other shunts can be
intentional, so the rule defaults to `review` and supports project overrides
and exact ignores. It does not infer USB use or PCB/off-board connectivity.
Its synthetic native fault and control schematics are recorded in the
[fixture record](../tests/fixtures/design_lint/usb-dp-dm-resistive-bridge/README.md)
and use digest-pinned KiCad 10.0.0 and 10.0.5.

```sh
.venv/bin/python -I -m pytest tests/test_usb_data_pair_resistive_bridge.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_dp_dm_resistive_bridge")'

KICAD_RUN_NATIVE_USB_DP_DM_RESISTIVE_BRIDGE_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_data_pair_resistive_bridge_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_dp_dm_resistive_bridge")'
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

### Ethernet management clock/data same-net review

`bus.ethernet_management_same_net` reviews a fitted U/IC with one exact native
MDC function and one exact MDIO function when both pins have one unambiguous
assignment to the same schematic net. A complete, unique native pin inventory
is required; DNP, open, multiply assigned, duplicate-role, non-IC, and
incomplete-inventory cases remain unclassified. Pins both typed as outputs are
left for the source-bound ERC result. This is a default `review` clue, not a
required connection or defect verdict. It uses pin-function role clues and
does not prove the IC is a PHY, identify the intended endpoint, or validate
PCB copper or physical continuity. The synthetic fault uses a neutral shared
net name, so the existing label mismatch check stays quiet while this check
localizes the two exact pins. The
[fixture notes](../tests/fixtures/design_lint/ethernet-management-same-net-native/README.md)
record source hashes and exact-version evidence.

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_same_net")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_same_net")'
```

### Ethernet PHY receive-data outputs sharing one net

`bus.ethernet_rx_outputs_share_net` prompts when receive-data pins from two
fitted, explicitly identified Ethernet PHY components share one exact
schematic net and their native pin types are output-capable. It recognizes
bounded `RXD`/`RXDATA` functions with bit indices 0–7 and optional MII, RMII,
GMII, or RGMII prefixes. Identity must include explicit Ethernet/ETH PHY or
transceiver wording, or one of the reviewed LAN87xx, DP83xx, RTL82xx, or
KSZ80xx value families. The rule requires complete unique native pin
inventories and one exact assignment for each counted pin. It suppresses
ambiguous groups, leaves two native `output` pins to ERC, and skips
return-like nets.

This default-`review` heuristic does not assert a defect or required topology.
A muxed or selected PHY path can be intentional. Pin labels and symbol text do
not prove the component behavior, interface mode, firmware selection, routed
copper, or off-board wiring. Project policy can keep review, promote to block,
turn the rule off, or ignore an exact fingerprint. The tooling-owned
[fault/control fixture record](../tests/fixtures/design_lint/ethernet-rx-output-sharing/README.md)
documents the exact native inputs and limits.

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_rx_output_sharing.py \
  tests/test_design_lint_ethernet_rx_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_rx_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_rx_outputs_share_net")'
```

### Ethernet PHY receive-clock outputs sharing one net

`bus.ethernet_rx_clock_outputs_share_net` prompts when fitted, explicitly
identified Ethernet PHY components expose `RXC` or `RXCLK` pins on one exact
schematic net and their native pin types are output-capable. It recognizes
those functions with optional MII, GMII, or RGMII prefixes. It requires a
complete unique native pin inventory and one exact assignment for every
counted pin, suppresses incomplete or ambiguous groups, and leaves two native
`output` pins to ERC. The predicate deliberately does not recognize `REF_CLK`:
that name alone does not identify a receive-clock role or interface mode.

This default-`review` heuristic does not assert a defect or required topology.
A selected PHY, clock mux, or another board-level arrangement can be
intentional. RXC naming does not prove that a device is configured for MII or
actively drives the net; the check does not establish PHY mode, firmware
selection, routed copper, or off-board wiring. For one documented device
example, Microchip's KSZ8081MNX checklist maps RXC to the MII MAC RX_CLK signal
([source](https://ww1.microchip.com/downloads/en/DeviceDoc/00002763A.pdf));
the heuristic uses that as a review cue, not as a universal topology rule. The
same native lane checks synthetic shared RXD and RXC fault/control cases.

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_rx_clock_output_sharing.py \
  tests/test_design_lint_ethernet_rx_clock_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_rx_clock_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_rx_clock_outputs_share_net")'
```

### Ethernet PHY receive-status/control outputs sharing one net

`bus.ethernet_rx_status_outputs_share_net` prompts when fitted, explicitly
identified Ethernet PHY components expose receive-status pins named `RXDV` or
`RXER`, or receive-control pins named `RX_CTRL`, on one exact schematic net;
their native pin types must be output-capable. It recognizes RXDV/RXER with
optional MII or GMII prefixes and RX_CTRL with an optional RGMII prefix. TI
documents RX_CTRL as the PHY-to-MAC
receive-control signal in RGMII mode
([DP83867 datasheet](https://www.ti.com/lit/ds/symlink/dp83867e.pdf)). It
requires complete unique native pin inventories and one exact assignment for
every counted pin, suppresses incomplete or ambiguous groups, and leaves two
native `output` pins to ERC. It excludes `RX_CTL`; a broad control label does not establish a
recognized receive role.

This default-`review` heuristic uses pin naming as a clue. A PHY's negotiated
or configured mode, pin mux, endpoint selection, and any board-level selection
logic can change whether sharing is meaningful. The check does not establish
PHY mode, firmware state, routed copper, or off-board wiring. Microchip's
KSZ8081 checklist maps RXDV and RXER to MII MAC status inputs
([source](https://ww1.microchip.com/downloads/en/DeviceDoc/00002763A.pdf));
that device-specific example motivates review, not a universal connection
requirement. The digest-pinned native lane checks shared-RXDV and shared-RX_CTRL
faults with isolated controls alongside the existing RXD and RXC cases.

Select `tests/test_ethernet_rx_status_output_sharing.py`,
`tests/test_design_lint_ethernet_rx_status_output_sharing_architecture.py`,
and the receive-status case in
`tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py` with
`design_lint_rule(rule_id="bus.ethernet_rx_status_outputs_share_net")`.
Run the same rule marker on
`tests/test_ethernet_rx_output_sharing_native_fixture_lane.py` with
`KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1` for native exports.

### Ethernet PHY CRS_DV outputs sharing one net

`bus.ethernet_crs_dv_outputs_share_net` prompts when fitted, explicitly
identified Ethernet PHY components expose `CRS_DV`/`CRSDV` pins on one exact
schematic net and their native pin types are output-capable. It accepts the
exact function names with an optional `RMII` prefix, requires complete unique
pin inventories and one exact assignment for each counted pin, suppresses
incomplete or ambiguous groups, and leaves two native `output` pins to ERC.

This is a configurable default-`review` heuristic. A Microchip KSZ8081
datasheet identifies `CRS_DV` as the carrier-sense/receive-data-valid signal,
with the PHY as output and MAC as input
([primary source](https://ww1.microchip.com/downloads/en/DeviceDoc/KSZ8081RNA-RND-10BASE-T-100-BASE-TX-PHY-with-RMII-Support-DS00002199E.pdf)).
That device-specific reference motivates review; it does not prove that a
project uses RMII mode, that a pin is actively driving, or that endpoints
should be joined. A selected path may be intentional. The check does not
establish firmware mode, PCB copper continuity, or off-board wiring.

Select `tests/test_ethernet_crs_dv_output_sharing.py`,
`tests/test_design_lint_ethernet_crs_dv_output_sharing_architecture.py`,
and the CRS_DV case in
`tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py` with
`design_lint_rule(rule_id="bus.ethernet_crs_dv_outputs_share_net")`.
Run the same rule marker on
`tests/test_ethernet_rx_output_sharing_native_fixture_lane.py` with
`KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1` for native exports.

### Ethernet PHY MII carrier-sense outputs sharing one net

`bus.ethernet_crs_outputs_share_net` prompts when fitted, explicitly identified
Ethernet PHY components expose exact `CRS` or `MII_CRS` pins on one exact
schematic net and their native pin types are output-capable. It requires
complete unique pin inventories and one exact assignment for each counted pin,
suppresses incomplete or ambiguous groups, and leaves two native `output` pins
to ERC.

This configurable default-`review` heuristic uses a pin name as a clue. Texas
Instruments documents the DP83848 MII `CRS` signal as carrier sense, and its
pin can have mode-dependent CRS/CRS_DV behavior
([primary source](https://www.ti.com/lit/ds/symlink/dp83848i.pdf)). The exact
CRS predicate deliberately excludes compound CRS/CRS_DV or CRS/strap labels;
even exact CRS text does not prove the selected PHY mode, active output
behavior, or intended endpoint selection. The check does not establish
firmware state, PCB copper continuity, or off-board wiring.

Select `tests/test_ethernet_crs_output_sharing.py`,
`tests/test_design_lint_ethernet_crs_output_sharing_architecture.py`, and the
CRS case in `tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py`
with `design_lint_rule(rule_id="bus.ethernet_crs_outputs_share_net")`. Run
the same marker on `tests/test_ethernet_rx_output_sharing_native_fixture_lane.py`
with `KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1` for native
exports.

### Ethernet PHY MII transmit-clock outputs sharing one net

`bus.ethernet_tx_clock_outputs_share_net` prompts when fitted, explicitly
identified Ethernet PHY components expose exact `TX_CLK` or `MII_TX_CLK` pins
on one exact schematic net and their native pin types are output-capable. It
requires complete unique pin inventories and one exact assignment for each
counted pin, suppresses incomplete or ambiguous groups, and leaves two native
`output` pins to ERC. `GTX_CLK`, `GMII_TX_CLK`, and compound mode/strap labels
are not recognized.

This configurable default-`review` heuristic treats exact pin names as a cue.
The TI DP83848x data sheet identifies `TX_CLK` as an output on its MII/RMII
interface block ([primary source](https://www.ti.com/lit/ds/symlink/dp83848m.pdf));
that device-specific example motivates review but does not establish the
selected mode, active output behavior, or endpoint selection. The rule does
not prove PCB copper continuity or off-board wiring.

Select `tests/test_ethernet_tx_clock_output_sharing.py`,
`tests/test_design_lint_ethernet_tx_clock_output_sharing_architecture.py`, and
the TX-clock case in
`tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py` with
`design_lint_rule(rule_id="bus.ethernet_tx_clock_outputs_share_net")`. Run
the same marker on
`tests/test_ethernet_rx_output_sharing_native_fixture_lane.py` with
`KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1` for digest-pinned
KiCad 10.0.0 and 10.0.5 exports.

### Ethernet PHY MII collision outputs sharing one net

`bus.ethernet_mii_collision_outputs_share_net` prompts when fitted,
explicitly identified Ethernet PHY components expose exact `COL` or `MII_COL`
pins on one exact schematic net and their native pin types are output-capable.
It requires complete unique pin inventories and one exact assignment per
counted pin, suppresses incomplete or ambiguous groups, and leaves two native
`output` pins to ERC. Compound labels such as `COL/PHYAD0` are not classified.

This configurable default-`review` heuristic treats exact function labels as a
cue. The TI DP83848x data sheet identifies `COL` as an MII collision-detect
output that is active for collision detection in half-duplex operation
([primary source](https://www.ti.com/lit/ds/symlink/dp83848m.pdf)). That
device-specific example does not establish the selected MII or duplex mode,
active output behavior, or endpoint selection on another project. A selected
or multiplexed path may be intentional. The rule does not prove PCB copper
continuity or off-board wiring.

Select `tests/test_ethernet_mii_collision_output_sharing.py`,
`tests/test_design_lint_ethernet_mii_collision_output_sharing_architecture.py`,
and the MII collision case in
`tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py` with
`design_lint_rule(rule_id="bus.ethernet_mii_collision_outputs_share_net")`.
Run the same marker on
`tests/test_ethernet_rx_output_sharing_native_fixture_lane.py` with
`KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1` for digest-pinned
KiCad 10.0.0 and 10.0.5 exports.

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

### Ethernet pins assigned directly to named rails

`bus.ethernet_signal_on_named_rail` reviews a fitted IC or recognized connector
pin with a bounded Ethernet TX/RX data-pair function when it has one assignment
to a supply-like or return-like net label. Connector identity alone does not
produce a finding; the native pin function must match a supported Ethernet data
alias. This defaults to `review`: a direct rail connection can be an intentional
strap or mode selection. Pin functions and labels do not establish electrical
potential, signal integrity, endpoint topology, routed copper, or physical
continuity. The digest-pinned fault and control schematics are Tooling-authored;
their source hashes and native-lane limits are in the
[fixture record](../tests/fixtures/design_lint/ethernet-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_signal_on_named_rail")'

KICAD_RUN_NATIVE_ETHERNET_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_signal_on_named_rail")'
```

### Ethernet MDC/MDIO pins assigned directly to named rails

`bus.ethernet_management_signal_on_named_rail` reviews fitted IC or recognized
connector-candidate pins with exact MDC or MDIO functions when their complete
native inventory includes the pin and each pin has one unambiguous net
assignment. A supply-like or return-like label prompts review. The default is
`review`: an unused management pin or intentional strap may be valid. The
heuristic does not establish pinout intent, electrical potential, routing, or
physical continuity. Its synthetic fault/control schematics are listed in the
[fixture record](../tests/fixtures/design_lint/ethernet-management-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_management_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_signal_on_named_rail")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_management_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_signal_on_named_rail")'
```

### RS-485 data pins assigned directly to named rails

`bus.rs485_signal_on_named_rail` reviews fitted ICs and recognized connectors
with bounded D/DI driver-input or R/RO receiver-output functions when an
explicit RS-485 marker appears in the native symbol library ID or component
value and the pin has one assignment to a recognized supply-like or
return-like net label. A connector must itself carry the explicit identity;
generic D/R pins and the SN65HVD23x CAN identity do not qualify. This defaults
to `review`: a direct rail assignment can be an intentional transceiver mode
choice. The finding does not prove electrical potential, a defect, routed
copper, or physical continuity. Source hashes and scope are in the
[synthetic fixture record](../tests/fixtures/design_lint/rs485-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.rs485_signal_on_named_rail")'

KICAD_RUN_NATIVE_RS485_SIGNAL_NAMED_RAIL_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_rs485_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.rs485_signal_on_named_rail")'
```

### RS-485 A/B bus-line pins assigned directly to named rails

`bus.rs485_line_on_named_rail` reviews a fitted IC or connector candidate only
when its native symbol ID or value identifies RS-485 and its complete native
pin inventory contains one exact A and one exact B function. Connectors must
carry that explicit identity themselves; generic connectors with A/B pins are
quiet. The rule prompts when either line pin has one direct assignment to a
supply-like or return-like net label. Generic A/B pins, ambiguous pairs, CAN
identities, DNP parts, and incomplete assignments remain quiet. This defaults
to `review`: label and function names are clues, and the prompt does not
establish electrical potential, intended bus topology, a defect, routed copper,
or physical continuity. The project can set an exact mode or record a reasoned
ignore. Source hashes and scope are in the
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

### Multiple CAN receiver outputs sharing one net

`bus.can_rx_outputs_share_net` reviews an exact net shared by fitted U/IC
references with explicit CAN/FDCAN module or transceiver identity and one
bounded RX/RXD function per reference. It requires unique complete pin
inventories, one assignment per pin, and supported output-capable native types;
two explicit native output pins remain with ERC. Return-like nets, DNP parts,
connectors, and incomplete or ambiguous groups are skipped. The default is
`review`: function names, component identity text, and passive pin types do not
prove output behavior or required topology, and a shared path may be
intentional. The source-hashed synthetic shared-net fault and unlike-role
control repeat with clean ERC on digest-pinned KiCad 10.0.0 and 10.0.5. See the
[fixture record](../tests/fixtures/design_lint/can-rx-output-sharing/README.md)
for hashes and limits.

```sh
.venv/bin/python -I -m pytest tests/test_can_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_rx_outputs_share_net")'

KICAD_RUN_NATIVE_CAN_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_rx_outputs_share_net")'
```

### CAN/FDCAN signal pins assigned directly to named rails

`bus.can_signal_on_named_rail` reviews fitted U/IC or bounded connector pins
with a recognized CAN/FDCAN TX or RX function and one native assignment to a
label recognized as supply-like or return-like. It requires the pin number in
the native inventory and skips DNP parts, open or ambiguous assignments, pins
absent from the inventory, generic TX/RX functions, and unsupported aliases.
The default is `review`: pin-function and net-label names are clues, and a
direct strap can be an intentional transceiver or operating-mode choice. This
check does not establish CAN participation, transceiver behavior, electrical
potential, required topology, PCB copper, or off-board wiring. Tooling-authored
IC and connector fault/control exports repeat with clean ERC on digest-pinned
KiCad 10.0.0 and 10.0.5; see the
[fixture record](../tests/fixtures/design_lint/can-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'

KICAD_RUN_NATIVE_CAN_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_can_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_signal_on_named_rail")'
```

### CAN bus-line pins assigned directly to named rails

`bus.can_line_on_named_rail` reviews fitted U/IC pins and bounded connector
candidates (J/P/X/CN references or standard Connector library symbols) when
the native function inventory contains exactly one `CANH`/`CAN_HIGH` and one
`CANL`/`CAN_LOW` role, both line pins appear in the component pin inventory,
and the examined pin has one assignment to a supply-like or return-like label.
A unique pair helps distinguish transceiver bus pins from controller TX/RX
signals. The default is `review`; project policy may promote the clue to
`block`, turn it `off`, or ignore an exact finding. Net labels and pin
functions do not prove electrical potential, required CAN topology, a defect,
PCB copper, or off-board continuity. DNP, generic H/L, duplicate line roles,
open or ambiguous examined pins, and incomplete inventory cases are skipped.
The synthetic IC and connector fault/control exports repeat with clean ERC on
digest-pinned KiCad 10.0.0 and 10.0.5; see the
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

`bus.spi_signal_on_named_rail` reviews fitted U/IC or bounded connector pins
with a recognized SPI clock, chip-select, or data-role function when the pin
has one native assignment to a net whose label resembles a supply or return.
It requires the pin number in the native inventory and skips DNP parts, open or
ambiguous assignments, pins absent from the inventory, and unrecognized
function aliases. Direct rail straps can be intentional, including a chip-select
held inactive, so the rule defaults to `review` and supports project `block`,
`off`, and exact-fingerprint ignore decisions. Pin functions and names are
clues; this check does not establish required SPI connectivity, electrical
potential, PCB copper, or physical continuity. The tooling-authored IC and
connector fault and control export twice with clean ERC on digest-pinned KiCad
10.0.0 and 10.0.5 images; see the
[fixture note](../tests/fixtures/design_lint/spi-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_spi_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'

KICAD_RUN_NATIVE_SPI_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_spi_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_signal_on_named_rail")'
```

### USB data pins assigned directly to named rails

`bus.usb_signal_on_named_rail` reviews a fitted IC or recognized connector pin
with a bounded USB 2.0 D+/D- or SuperSpeed TX/RX function when its single
assigned net label looks like a supply or return. Numbered USB 2.0 port aliases
retain their channel. Connector identity alone does not produce a finding;
the native pin function must match a supported USB data alias. The default is
`review`: intentional straps remain possible, and names do not establish USB
topology, electrical potential, signal integrity, PCB copper, or physical
continuity. DNP, open, multiply assigned, and incomplete-inventory pins are
skipped. The synthetic suite covers IC and connector USB2 polarities, numbered
ports, SuperSpeed directions and sides, policy overrides, ambiguous evidence,
ordering, and repair. Digest-pinned native KiCad 10.0.0 and 10.0.5 fault/control
exports exercise USB2 D+/D- on both a connector and an IC.
The shared named-rail classifier recognizes bounded `AVSS` and `DVSS` label
tokens as return-like clues for every rule that consumes it; this extends
text-based review only and does not assert that those nets are board ground or
electrically common. Signal-like labels such as `V24.RX`,
`V1_CLK1`, `V2OUT`, `SDIO_CMD/3V3`, and `EN_VCC`, plus `COM`, `VGND`, and
`BKGND`, remain controls for non-applicable names.
The classifier also recognizes exact `V+`, `V-`, and `VMOT` final path segments
as supply-like clues. Compound names such as `VMOT_EN` remain unclassified.
The synthetic source hashes and fixture limits are recorded in the
[fixture notes](../tests/fixtures/design_lint/usb-signal-named-rail/README.md).

For USB data pins only, the exact net name `COM` is also a return-name clue
when a hash-verified schematic tree contains a placed global power symbol
whose exact `Value` is `COM`. The context is bound to the current native
netlist digest. Bare `COM`, case variants, and near names stay quiet. This
remains default `review`; a power-symbol name does not establish a grounding
requirement or electrical continuity. If required schematic context cannot be
verified, project inspection is blocked instead of reporting a clean result.
Fault/control fixture hashes and native
version boundaries are recorded in the
[COM fixture note](../tests/fixtures/design_lint/usb-com-global-power-label/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_signal_on_named_rail")'

KICAD_RUN_NATIVE_USB_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_signal_on_named_rail")'

KICAD_RUN_NATIVE_USB_COM_GLOBAL_POWER_SYMBOL_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_com_global_power_symbol_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_signal_on_named_rail")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest \
  tests/test_design_lint_mcp_parity_usb_signal_named_rail.py::test_usb_com_global_power_symbol_cli_mcp_parity \
  -m 'design_lint and interface_lint and parity_lint'
```

### USB-C CC pins assigned directly to named rails

`bus.usb_c_cc_signal_on_named_rail` reviews a fitted U/IC or recognized
connector candidate whose complete inventory contains exactly one CC1 and one
CC2 function when both pins have one unambiguous assignment and either
assignment has a supply-like or return-like net label. Generic CC names,
duplicate roles, DNP parts, open or ambiguous pair assignments, and incomplete
inventories are skipped. The default is `review`;
source/sink role, Rp/Rd behavior, and direct straps remain project decisions.
The finding does not trace passive paths or prove electrical potential, PCB
copper, or physical continuity. Synthetic fault/control, alias, policy,
boundary, ordering, repair, and hash-seed cases are paired with digest-pinned
KiCad 10.0.0 and 10.0.5 fault/control exports. See the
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

`bus.usb_c_sbu_signal_on_named_rail` reviews a fitted IC or recognized connector
candidate's unique SBU1/SBU2 function pair when an assigned pair pin's net
label is supply-like or return-like. It requires both pins in the complete
native inventory and skips generic SBU names, unsupported references, duplicate
roles, DNP parts, open or ambiguous assignments, and incomplete inventories.
The default is `review`; direct rail assignments remain project decisions. A
function and label do not establish controller identity, alternate-mode use,
electrical potential, or a defect. The check does not trace passive paths or
establish PCB or physical continuity. Synthetic fault/control, alias, policy,
boundary, ordering, repair, and hash-seed tests are paired with digest-pinned
KiCad 10.0.0 and 10.0.5 native fault/control exports. See the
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

### Unassigned USB-C CC pin

`bus.usb_c_unconnected_cc_pin` reviews a pin with the exact `CC1` or `CC2`
function when that pin is absent from every native net assignment. An open CC
pin can be intentional for a particular connector or controller, so the
default is `review`; project policy can promote it to `block`, turn it off, or
ignore an exact fingerprint. The check establishes only schematic assignment:
it does not infer USB-C port role, required Rp/Rd circuitry, off-board wiring,
PCB copper, or physical continuity. Synthetic fault/control checks and
digest-pinned KiCad 10.0.0 and 10.0.5 native exports cover an open U1.1/CC1
fault and fully assigned control. See the
[fixture notes](../tests/fixtures/design_lint/usb-c-cc-unconnected-pin/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_c_cc_unconnected_pin.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_unconnected_cc_pin")'

KICAD_RUN_NATIVE_USB_C_CC_UNCONNECTED_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_c_cc_unconnected_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_unconnected_cc_pin")'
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

`bus.i3c_signal_on_named_rail` reviews an assigned pin on a fitted U/IC or a
recognized connector candidate when its complete native inventory contains
one explicitly named I3C SDA/SCL pair with the same optional channel. A
supply-like or return-like net label prompts review of the assignment. Function
text and the net name are clues; they do not prove I3C use, required bus
membership, electrical potential, or a defect. Generic or I2C-only names,
mismatched or repeated roles, unrecognized connector references, DNP parts,
open or ambiguous examined pins, and incomplete inventories are skipped.
Projects can use the normal `review`, `block`, or `off` policy and exact
fingerprint ignores. The check does not trace passive paths or establish PCB
or physical continuity. Synthetic fault/control, policy, boundary, ordering,
repair, and hash-seed tests accompany digest-pinned KiCad 10.0.0 and 10.0.5
native exports for both connector and IC pins. See the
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

`bus.i2c_signal_on_named_rail` separately reviews a fitted IC or candidate
connector pin with an explicit SDA or SCL function when its one assigned net
has a recognized supply-like or return-like label. It uses the same bounded
native I2C role aliases and requires the pin number in the component's exported
inventory. Connector identity is a candidate clue, not an approved pinout.
Intentional rail straps remain possible, so the rule reports a configurable
review clue; it does not claim a fault or require a connection. Indexed/vendor
aliases, DNP pins, open or multiply assigned pins, and incomplete inventories
remain outside the predicate.

The connector signal fault/control source hashes and native-fixture boundary are recorded in the
[I2C connector named-rail fixture notes](../tests/fixtures/design_lint/i2c-connector-signal-named-rail-native/README.md).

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

### I2C SDA/SCL resistor bridge review

`bus.i2c_sda_scl_resistive_bridge` prompts when one fitted U/IC, or a bounded
connector with complete pin metadata, has exactly one bounded SDA pin and one
SCL pin assigned to distinct nets, and a fitted two-terminal resistor with a
known value directly joins those nets. Zero-ohm resistors are included.
Connector functions and identity remain review clues, not an approved pinout.
The rule emits one connector finding per distinct net pair; when a U/IC
identifies the same pair, its finding supplies the review location and the
connector finding is suppressed. A resistor network can be intentional, so
the default is `review` with project
overrides and exact fingerprint ignores. This rule does not traverse
multi-part paths, infer firmware configuration, prove I2C use, or establish
PCB or off-board connectivity. NXP's [UM10204 specification][i2c-spec] treats
SDA and SCL as distinct bus lines with their own pull-up behavior; this
heuristic does not claim that every resistor bridge is prohibited. The
[controller fixtures](../tests/fixtures/design_lint/i2c-sda-scl-resistive-bridge/README.md)
and [connector-only fixtures][i2c-connector-bridge-fixture] exercise repeated
digest-pinned KiCad 10.0.0 and 10.0.5 fault/control exports.

```sh
.venv/bin/python -I -m pytest tests/test_i2c_sda_scl_resistive_bridge.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_sda_scl_resistive_bridge")'

KICAD_RUN_NATIVE_I2C_SDA_SCL_RESISTIVE_BRIDGE_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_sda_scl_resistive_bridge_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_sda_scl_resistive_bridge")'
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

Project verification preserves these outcomes at its gate boundary. A project
with open design-lint `REVIEW` findings reports `REVIEW` and still exits
nonzero until review is resolved or dispositioned. A project-authored blocking
rule or invalid evidence remains `FAIL`; the gate does not label an unadjudicated
heuristic as a confirmed electrical defect. Native-scope, MCP native-scope, and
project-verification reports use schema version 2 for their explicit review
states and continue to read version 1 receipts. A per-project native summary
retains aggregate `FAIL` while its `design_lint` check is `REVIEW`; native-scope
and project-verification summaries expose the review-only gate hold. Diagnostic
reports already carry per-finding `REVIEW` severity, so their report shape
remains at schema version 1.

PCB coverage sections in one report must agree with the report's native netlist
SHA-256 when they carry one, and agree with each other on available board
SHA-256, exact KiCad version, and native image. A mismatch means the report
combines evidence from different source revisions or toolchains and is rejected;
an incomplete section may omit values it could not establish. Matching hashes
make the evidence internally consistent, but do not establish board approval
or manufacturing readiness.

The `net.numbered_returns` review groups indexed return labels such as
`GND1`/`GND2`, `0V_PWM_1`/`0V_PWM_2`, and identifier-prefix forms including
`USB1_GND`/`USB2_GND`, `CPU_1_GND`/`CPU_2_GND`, and the mixed base/index form
`CPU_GND`/`CPU1_GND`, alongside `CAN1_GND`/`CAN2_GND`,
`I2C1_0V`/`I2C2_0V`, and `SPI1_RET`/`SPI2_RET`. A prefix must be an ASCII
letter/digit identifier and cannot itself be a recognized return token. It
does not treat the exact protocol identifiers `RS232`, `RS422`, and `RS485`
immediately before a return token as numbered interface indexes. It
asks whether each family’s domains should be common, bonded, or intentionally
isolated; it does not infer that every port or processor domain must share
ground. The recognizer also accepts one letter after `GND` or `VSS` (for
example, `GNDA1`/`GNDA2` or `VSSA1`/`VSSA2`). Longer suffixes such as `VSSIO`
stay outside that pattern. Typed-netlist tests cover valid compact and
delimited identifiers, malformed-prefix controls, common-net controls, and
rule policy. A source-hashed native fixture exercises split `RS232_GND` and
`RS485_GND` labels beside a common `RET` control on the exact supported KiCad
versions. The mixed USB/serial native fault also verifies
that the `USB1_GND` evidence includes the USB and serial connector pins, while
the separate `USB2_GND` pin produces one REVIEW candidate; the common-return
control is quiet.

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
In the shipped catalog, `pcb.required_fitted_reference` and
`pcb.required_board_only_reference` default to `block` because each requires an
explicit project-authored identity contract and compares it with source-bound
native evidence. Heuristic rules default to `review` or `off`; a project may
promote a reviewed heuristic to `block` under its own policy.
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

This check proves connectivity only in KiCad's current board model. It does
not prove manufactured continuity, electrical capacity, bond impedance,
fabrication readiness, or first-article acceptance. A separate review and
physical continuity test remain necessary for those claims. For a declared net
tie, the check verifies the native pad group, footprint identity, and DNP state;
it does not prove that the footprint contains conductive copper joining those
pads. Review that footprint geometry and verify continuity on a first article.

### Cover every mapped connector return in the PCB contract

When `pcb_return_paths` is required, electrical analysis also compares the
source-matched connector interface map with the PCB return-path endpoints. A
complete connector inventory is required. Each mapped pin with role `return`
and one current net assignment must appear as the exact `reference.pad` and net
in one declared return domain. A mapped return pin with an explicit
`unconnected_pin_reasons` entry is an authored open-contact disposition and
does not need a copper endpoint. A return pin without a unique net or an
explicit open-contact reason leaves coverage incomplete.

Missing mapped endpoints, net disagreement between the interface map and the
PCB contract, incomplete connector inventory, or stale pin evidence appears as
a `NOT_CONFIGURED` coverage result. Missing or mismatched source-bound catalog
evidence appears as `NOT_RUN`. These outcomes mean the requirements cannot be
checked completely; they do not claim a circuit defect. The interface catalog
is part of the electrical input hash and the saved evidence replay recomputes
this comparison from the retained source-bound netlist.

This coverage check preserves each pin's authored net and domain. Separate
connector returns can remain separate when the project declares them that way;
the check never infers a common-ground requirement. Native PCB connectivity is
still checked separately against the declared domains. The contract coverage
check does not prove that a connector map is complete beyond its reviewed
inventory, nor does it establish fabricated continuity or electrical adequacy.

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

For an opt-in protector capacitance screen, each device can also declare its
exact native `Value` property as `expected_value`. Each required channel then
provides `maximum_channel_capacitance_pf` and a `capacitance_basis`, and its
interface entry provides `maximum_signal_capacitance_pf` plus a
`capacitance_limit_basis`. Every required protection entry on the same signal
net must use the same review decision and limit. When the protection mapping is
complete and native component values match, the tooling sums the unique mapped
protector signal channels and emits
`protection.channel_capacitance_budget_exceeded` when that sum is above the
project limit. It defaults to `review`; project policy can set it to `block` or
`off`, or ignore an exact finding fingerprint.

This contract verifies the authored symbol-level mapping against KiCad's
source-bound native netlist. It does not validate datasheet pinout truth,
clamp voltage, pulse rating, package suitability, placement, return-via
geometry, copper continuity, or protection effectiveness. The capacitance
screen trusts authored values and source bases, and checks only mapped
protector channels against the project budget. It excludes receiver, connector,
cable, and PCB parasitics; passing does not establish total interface
capacitance or signal integrity. An intentionally isolated or
integrated-protection design needs a clear `not_required` basis. These checks
use synthetic fixtures and no private board source.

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

For generic `Pin_N` connector symbols, `bus.usb_superspeed_generic_connector_pair_review`
prompts when both contacts of a recognized direct SuperSpeed TX or RX PHY pair
share the exact pair nets. A source-matched `superspeed_interfaces` entry can
state the generic connector pin roles; the existing data-path mismatch check
then verifies those exact pins and nets against the native netlist. Without a
map, this stays a configurable `REVIEW` prompt. It does not identify the
connector as USB, classify lane-indexed USB-C wiring, or decide any reference,
power, return, or shield connections.

```sh
.venv/bin/python -I -m pytest tests/test_usb_superspeed_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_superspeed_generic_connector_pair_review")'

KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_usb_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_superspeed_generic_connector_pair_review")'
```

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
continuity. A direct path, one mapped series resistor per data line, or one
exact inline-component path can include separately mapped protection shunts on
the connector-side or PHY-side data nets. Each shunt still requires its complete
native pin inventory and exact net or no-connect assignments. Multiple inline
devices and other multi-hop paths remain unsupported.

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

`bus.usb_unmapped_multi_pin_topology` also asks for a project-authored path map
when one fully inventoried multi-pin component has uniquely assigned pins on
all observed data-side nets, including the mixed case where D+ or D− is shared
directly while the other line has separate connector-side and PHY-side nets.
This is a coverage clue only: the shared net may be a direct bypass, and the
native assignments do not prove that the component passes data. DNP,
single-line, incomplete, ambiguous, and identity-incomplete cases remain
outside its predicate. See the [mixed-topology synthetic fixture record] for
the exact native version boundary and fault/control sources.

`bus.usb_endpoint_path_coverage_incomplete` adds a separate coverage prompt
when the USB analyzer recognizes an active connector group but cannot include
one or more recognized groups in a supported connector-to-PHY path, an exact
authored map, or a more specific unsupported multi-pin topology review. The
finding lists the unassessed groups and any supported paths. It asks the
reviewer to confirm applicability, add the relevant map, or document why the
path is outside this analyzer. It does not claim a missing electrical
connection or require common reference. The default is non-blocking REVIEW;
project policy can turn it off, promote it after review, or ignore an exact
finding with a reason. DNP-only connectors and projects with no recognized
USB connector groups remain quiet.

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
[mixed-topology synthetic fixture record]: ../tests/fixtures/design_lint/usb-mixed-multi-pin-topology-native/README.md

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

## Review a mapped SPI connector without an identified return role

`connector.spi_triad_without_return_review` prompts when a current,
source-matched connector map accounts for every contact and maps generic
connector contacts to the exact clock and both data roles of one native SPI
endpoint, but no native function or mapped role identifies a return contact.
A mapped return role suppresses the prompt. Net names remain evidence only;
this review does not require board ground or infer that similar return names
should be connected. An interface may be intentionally isolated or reference
may be supplied elsewhere. Project policy can set the rule to `block` or
`off`, or ignore one exact finding.

Synthetic tests cover the mapped no-return prompt, an explicit return control,
stale maps, policy overrides, stable evidence, and a tooling-owned schematic
exported twice with digest-pinned KiCad 10.0.0 and 10.0.5 images.

```sh
.venv/bin/python -I -m pytest tests/test_spi_connector_return_review.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.spi_triad_without_return_review")'

KICAD_RUN_NATIVE_SPI_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_spi_generic_connector_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.spi_triad_without_return_review")'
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
apply. The finding also lists every other inventoried connector contact with
its native pin function and assigned-net state. Those extra contacts are
review context only; an open or ground-like contact is not treated as a
required return. Project policy can set it to `block` or `off`, or ignore one
exact finding.

Synthetic neutral-label fault, named-role control, source-matched map,
not-applicable disposition, incomplete evidence, open extra contact, changed
extra-contact assignment, override, ignore, and mapping-order cases are
covered, with CLI/MCP parity. Tooling-owned KiCad schematics are exported
twice using digest-pinned KiCad 10.0.0 and 10.0.5 images; the native finding
asserts its extra-contact evidence. See the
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

## Review a two-pin UART connector with no identified return

`connector.serial_pair_without_return_review` prompts when a complete,
two-contact generic connector maps to the exact native TX/RX nets of a fitted
UART endpoint, but neither native pin functions nor a current source-matched
connector map identifies a return contact. Named TXD/RXD contacts, a reviewed
pin map covering the pair, and an explicit `NOT_APPLICABLE` disposition stay
quiet. Connectors with more pins remain with the existing multiconductor and
pin-role rules. This is a review question: an interface may be intentionally
isolated or use a reference provided elsewhere. The rule does not require a
local board-ground contact or prove off-board or PCB connectivity. Project
policy can set it to `block` or `off`, or ignore one exact finding.

Synthetic tests cover a two-pin fault, recognized connected and open return
roles, named and source-mapped contacts, larger-connector scope, unsupported
or ambiguous evidence, policy overrides, deterministic ordering, and CLI/MCP
parity. Tooling-owned schematics export twice with digest-pinned KiCad 10.0.0
and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/serial-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_serial_connector_return_review.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.serial_pair_without_return_review")'

KICAD_RUN_NATIVE_SERIAL_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_serial_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.serial_pair_without_return_review")'
```

## Review a two-pin I2C connector with no identified return

`connector.i2c_pair_without_return_review` prompts when a complete,
two-contact generic connector carries the exact native SDA/SCL nets of a fitted
U/IC endpoint, but neither connector function nor current source-matched role
map identifies a return contact. A reviewed map covering both I2C contacts or
an explicit `NOT_APPLICABLE` disposition stays quiet. Named contacts and
connectors with additional native contacts stay with the existing pinout and
multiconductor return checks. This is a review question: reference may be
provided elsewhere or the interface may be intentionally isolated. It does
not require a local board-ground contact or prove off-board or PCB
connectivity. Project policy can set it to `block` or `off`, or ignore one
exact finding.

Synthetic tests cover the two-pin fault, named-contact control, current and
stale maps, a return role on a signal contact, additional return-pin scope,
incomplete or ambiguous evidence, policy overrides, deterministic ordering,
and CLI/MCP parity. Tooling-owned schematics export twice with digest-pinned
KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/i2c-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i2c_connector_return_review.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.i2c_pair_without_return_review")'

KICAD_RUN_NATIVE_I2C_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_i2c_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.i2c_pair_without_return_review")'
```

## Review generic connector contacts on an I3C pair

`bus.i3c_generic_connector_pair_review` requests pinout review when a fitted
U/IC exposes one unique, completely inventoried native I3C SDA/SCL pair on
distinct nets and a completely inventoried connector has generic `Pin_N`
contacts assigned to both exact nets. A current source-matched connector map
that assigns those contacts to SDA and SCL suppresses the prompt. Named
connector roles, DNP parts, ambiguous or incomplete inventories, and one-sided
connector assignments stay quiet. Two-contact connectors remain with the
existing `connector.i3c_pair_without_return_review` rule.

The finding is a deterministic association clue, not proof the connector is
part of that I3C interface. It does not infer that GND, power, shield, or any
other contacts must be present or common, and it does not establish PCB copper
or off-board wiring. It defaults to `review`; project policy can change it to
`block` or `off`, or ignore one exact finding.

Synthetic coverage checks exact net matching, map suppression, named-role and
two-contact controls, DNP and ambiguity boundaries, deterministic ordering,
other-contact evidence, policy, and CLI/MCP parity. Tooling-owned fault and
named-role control schematics export repeatedly with digest-pinned KiCad
10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/i3c-generic-connector-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i3c_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'

KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest \
  tests/test_design_lint_mcp_parity_i3c_generic_connector.py \
  -m 'parity_lint and design_lint and interface_lint and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'

KICAD_RUN_NATIVE_I3C_GENERIC_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i3c_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")'
```

## Review a two-pin I3C connector with no identified return

`connector.i3c_pair_without_return_review` prompts when a complete,
two-contact generic connector carries the exact SDA/SCL nets of a fitted IC
with a unique native I3C SDA/SCL function pair on matching channel identifiers,
but neither connector functions nor a current source-matched pin map identifies
a return. A reviewed map covering both I3C contacts or an explicit
`NOT_APPLICABLE` disposition stays quiet. Named connector contacts and
connectors with additional pins stay with the existing pinout and
multiconductor return checks. The prompt asks whether reference is provided
elsewhere, the interface is intentionally isolated, or the pinout needs a
return contact. It does not require board ground or establish external wiring,
PCB copper, or physical continuity. Project policy can set it to `block` or
`off`, or ignore one exact finding.

Synthetic controls cover named contacts, current and stale maps, an explicit
return role, larger connectors, DNP, incomplete and ambiguous inventories,
channel matching, deterministic ordering, policy overrides, and CLI/MCP
parity. Tooling-owned schematics export twice with digest-pinned KiCad 10.0.0
and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/i3c-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_i3c_connector_return_review.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.i3c_pair_without_return_review")'

KICAD_RUN_NATIVE_I3C_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_i3c_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.i3c_pair_without_return_review")'
```

## Review a two-pin CAN connector with no identified return

`connector.can_pair_without_return_review` prompts when a complete, two-contact
generic connector carries the exact native CANH/CANL nets of a fitted U/IC
endpoint, but neither connector functions nor a current source-matched pin map
identifies a return contact. A reviewed map covering both exact CAN contacts or
an explicit `NOT_APPLICABLE` disposition stays quiet. Named contact roles and
connectors with additional native contacts stay with the existing pinout and
multiconductor return checks. This is a review question: the reference may be
provided elsewhere or the interface may be intentionally isolated. It does not
require a board-ground contact or establish connector purpose, termination,
off-board wiring, or PCB continuity. Project policy can set it to `block` or
`off`, or ignore one exact finding.

Synthetic tests cover generic and named contacts, current and stale maps, an
additional native return contact, incomplete and ambiguous evidence, DNP,
policy overrides, deterministic ordering, and CLI/MCP parity. The native lane
reuses a tooling-owned three-contact CAN control and exports both sources twice
with digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/can-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_can_connector_return_review.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.can_pair_without_return_review")'

KICAD_RUN_NATIVE_CAN_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_can_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.can_pair_without_return_review")'
```

## Review a two-pin RS-485 connector with no identified return

`connector.rs485_pair_without_return_review` prompts when a complete,
two-contact generic connector carries the exact native A/B nets of a fitted
RS-485 endpoint, but neither connector functions nor a current source-matched
pin map identifies a return contact. A reviewed map covering both exact A/B
contacts or an explicit `NOT_APPLICABLE` disposition stays quiet. Named
contact roles and connectors with additional native contacts stay with the
existing pinout and multiconductor return checks. This is a review question:
the reference may be provided elsewhere or the interface may be intentionally
isolated. It does not require a board-ground contact or establish termination,
bias, off-board wiring, or PCB continuity. Project policy can set it to
`block` or `off`, or ignore one exact finding.

Synthetic tests cover generic and named contacts, current and stale maps, an
additional native return contact, incomplete and ambiguous evidence, DNP,
policy overrides, deterministic ordering, and CLI/MCP parity. Tooling-owned
schematics export twice with digest-pinned KiCad 10.0.0 and 10.0.5 images; see
the [fixture record](../tests/fixtures/design_lint/rs485-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_rs485_connector_return_review.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.rs485_pair_without_return_review")'

KICAD_RUN_NATIVE_RS485_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_rs485_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.rs485_pair_without_return_review")'
```

## Review a two-pin USB 2.0 connector pair with no identified return

`connector.usb2_pair_without_return_review` prompts when a complete connector
with exactly two native pins is assigned one pin per exact D+/D- net of a
recognized USB 2.0 PHY pair, and no native pin function or current
source-matched connector role identifies a reference return. The predicate
accepts generic or named data contact functions. An explicit
`NOT_APPLICABLE` disposition or current source-matched return role suppresses
the prompt. A USB data-path map alone does not declare the interface reference
policy, so mapping D+ and D- does not suppress it. Connectors with additional
contacts stay with the existing pinout and multiconductor return checks.

This is a review question. The reference may be supplied by an approved cable,
chassis, another connector, or an intentionally isolated interface. It does
not require board ground or infer connector purpose, external wiring, USB
compliance, PCB copper, or physical continuity. Project policy can set it to
`block` or `off`, or ignore one exact finding.

Synthetic tests cover generic and named data contacts, current data-only and
return-role maps, stale maps, `NOT_APPLICABLE`, DNP, incomplete and ambiguous
assignments, the exact two-contact scope, policy overrides, deterministic
ordering, and CLI/MCP parity. Tooling-owned fault and GND-contact control
schematics export twice with digest-pinned KiCad 10.0.0 and 10.0.5 images; see
the [fixture record](../tests/fixtures/design_lint/usb2-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb2_connector_return_review.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.usb2_pair_without_return_review")'

KICAD_RUN_NATIVE_USB_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_usb2_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.usb2_pair_without_return_review")'
```

## Review a two-pin USB SuperSpeed connector pair with no identified return

`connector.usb_superspeed_pair_without_return_review` prompts when a complete
connector with exactly two native pins is assigned one pin per exact P/N net
of one recognized USB SuperSpeed PHY TX or RX pair, and no native pin function
or current source-matched connector role identifies a reference return. Generic
or named data contacts qualify. An explicit `NOT_APPLICABLE` disposition or
current source-matched return role suppresses the prompt. A USB data-pair map
alone does not state external reference policy. Connectors with additional
contacts remain covered by existing pinout and multiconductor return checks.

This is a review question. The reference may be supplied by an approved cable,
chassis, another connector, or an intentionally isolated interface. It does
not require board ground or infer connector purpose, external wiring, USB
compliance, PCB copper, or physical continuity. Project policy can set it to
`block` or `off`, or ignore one exact finding.

Synthetic tests cover TX and RX pairs, named data contacts, current data-only
and return-role maps, `NOT_APPLICABLE`, DNP, incomplete and ambiguous
assignments, exact two-contact scope, policy overrides, deterministic ordering,
and CLI/MCP parity. Tooling-owned fault and three-pin GND control schematics
export twice with digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/usb-superspeed-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_usb_superspeed_connector_return_review.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.usb_superspeed_pair_without_return_review")'

KICAD_RUN_NATIVE_USB_SUPERSPEED_CONNECTOR_RETURN_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest tests/test_usb_superspeed_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.usb_superspeed_pair_without_return_review")'
```

## Review generic connector contacts on Ethernet PHY data pairs

`bus.ethernet_generic_connector_pair_review` asks for pinout review when a
complete connector has generic `Pin_N` contacts on both exact TX or RX nets of
a fitted, completely inventoried U/IC endpoint with recognized Ethernet PHY
pin functions. Either direction can prompt independently. A source-matched
connector map that covers the exact roles and current nets, or an explicit
`NOT_APPLICABLE` disposition, suppresses the prompt. Named connector roles,
DNP endpoints, incomplete inventories, duplicate or ambiguous pair members,
same-net pairs, and one-sided matches stay quiet. The heuristic does not infer
connector identity, Ethernet port purpose, magnetics or termination, power or
return requirements, shield policy, PCB copper, or off-board wiring. Project
policy can set it to `block` or `off`, or ignore one exact finding.

Synthetic TX and RX faults, named-role and source-map controls, incomplete and
ambiguous evidence, overrides, ignores, and ordering stability are covered.
CLI/MCP output is compared. Tooling-owned schematics are exported twice with
digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/ethernet-generic-connector-native/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_ethernet_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_generic_connector_pair_review")'

KICAD_RUN_NATIVE_ETHERNET_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest -q tests/test_ethernet_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_generic_connector_pair_review")'
```

## Review generic connector contacts on Ethernet management nets

`bus.ethernet_management_generic_connector_pair_review` asks for connector
association and pinout review when a complete, fitted U/IC has one explicit
MDC and one explicit MDIO function on distinct nets, and a complete generic
connector has contacts on both exact nets. A source-matched pin map covering
the exact MDC/MDIO roles and current nets, or a reviewed `NOT_APPLICABLE`
disposition, suppresses the prompt. Named contacts, DNP parts, incomplete
inventories, duplicate roles, open or ambiguous assignments, same-net endpoint
pins, and one-sided connector matches stay quiet. The heuristic does not infer
connector purpose, port topology, routed path, PCB copper, or power, return,
shield, or off-board requirements. Project policy can set it to `block` or
`off`, or ignore one exact finding.

Synthetic fault/control schematics, authored pin map controls, incomplete and
ambiguous evidence, overrides, ignores, and report ordering are covered.
CLI/MCP output is compared. Tooling-owned schematics are exported twice with
digest-pinned KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/ethernet-management-generic-connector-native/README.md).
Field applicability and reviewer value remain unmeasured.

```sh
.venv/bin/python -I -m pytest -q tests/test_ethernet_management_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_management_generic_connector_pair_review")'

KICAD_RUN_NATIVE_ETHERNET_MANAGEMENT_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest -q tests/test_ethernet_management_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_management_generic_connector_pair_review")'
```

## Review generic connector contacts on SWD nets

`bus.swd_generic_connector_pair_review` asks whether a fully inventoried
generic connector belongs to an SWD debug interface when it has generic
contacts on both exact nets of a fitted U/IC endpoint's native SWDIO and
SWCLK/SWDCLK functions. It recognizes composite native function names such as
`SYS_JTMS-SWDIO` and `SYS_JTCK-SWCLK`; JTMS or JTCK alone do not qualify. The
legacy `SWDCLK` alias is accepted alongside `SWCLK`. A current source-matched
connector map covering both roles and nets, or a reviewed `NOT_APPLICABLE`
disposition, suppresses the prompt. The heuristic does not identify connector
purpose, set debug-access policy, decide power or return requirements, or
prove PCB copper continuity. Project policy can set it to `block` or `off`, or
ignore one exact finding.

Synthetic fault/control schematics, role aliases, source-map status, incomplete
and ambiguous evidence, overrides, ignores, and report ordering are covered.
CLI/MCP output is compared. Tooling-owned schematics are exported twice with
digest-pinned KiCad 10.0.0 and 10.0.5 images. The role-token aliases are based
on the [official KiCad STM32WB symbol library][stm32wb-swd-symbol] and its
[SWDCLK to SWCLK rename report][swdclk-rename].
These are name-recognition examples, not proof that a connector is used for
debug access or that SWD is required on a given board. See the synthetic
[fault/control fixture record](../tests/fixtures/design_lint/swd-generic-connector-native/README.md)
for source hashes and the native export boundary.

[stm32wb-swd-symbol]: https://gitlab.com/kicad/libraries/kicad-symbols/-/blob/master/MCU_ST_STM32WB.kicad_symdir/STM32WB15CCUx.kicad_sym
[swdclk-rename]: https://gitlab.com/kicad/libraries/kicad-symbols/-/merge_requests/3929/reports

```sh
.venv/bin/python -I -m pytest -q tests/test_swd_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.swd_generic_connector_pair_review")'

KICAD_RUN_NATIVE_SWD_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest -q tests/test_swd_generic_connector_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.swd_generic_connector_pair_review")'
```

## Review native SWDIO and SWCLK pins assigned to one net

`bus.swdio_swclk_same_net` emits a `review` finding when a fitted U/IC has a
complete unique native pin inventory, exactly one SWDIO role, exactly one
SWCLK/SWDCLK role, and both pins have one assignment to the same schematic
net. The finding names the component, role pins, native functions, electrical
types, and shared net. Pin-function names are clues: the connection may be
intentional because of multiplexing or project-specific use. This rule does
not infer that SWD is enabled or that a debug connector exists. Projects can
promote it to `block`, turn it off, or ignore one exact fingerprint. Two
native output pins on the shared net remain for ERC to report.

Duplicate roles, DNP parts, open or multiply assigned role pins, and
incomplete or inconsistent pin metadata remain quiet. The check covers
schematic net assignments only and does not prove PCB copper continuity or
off-board wiring. Synthetic controls cover distinct nets, historical
`SWDCLK`, ambiguous and incomplete inventories, DNP, output pin types,
policy/ignore behavior, mapping-order stability, and three-process
hash-seed-stable fault/control reports. CLI and MCP results are compared. The
tooling-owned native fault/control schematics export twice with digest-pinned
KiCad 10.0.0 and 10.0.5 images; see the
[fixture record](../tests/fixtures/design_lint/swd-signal-same-net/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_swd_signal_same_net.py \
  tests/test_design_lint_mcp_parity_swd_signal_same_net.py \
  tests/test_design_lint_determinism_swd_signal_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.swdio_swclk_same_net")'

KICAD_RUN_NATIVE_SWD_SIGNAL_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_swd_signal_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.swdio_swclk_same_net")'
```

## Review native I2S bit clock and word select pins assigned to one net

`bus.i2s_clock_frame_same_net` emits a default `review` finding when a fitted
U/IC has a complete unique native pin inventory, exactly one bounded bit-clock
role and one bounded word-select/frame-clock role, and both pins have one
assignment to the same schematic net. The bounded native-function tokens are
`BCLK`, `BCK`, `BITCLK`, `BITCLOCK`, and `SCK` for bit clock, and `LRCK`,
`LRCLK`, `WCLK`, `WORDCLOCK`, `WORDSEL`, `WORDSELECT`, and `WS` for
word select. The finding names the exact component, pins, native functions,
electrical types, and shared net.

These function names are clues only. A device may multiplex pins or use a
nonstandard mode, so the check does not establish that I2S is enabled or that
the project requires separate clock pins. Duplicate, ambiguous, DNP, open,
multiply assigned, or incomplete endpoints stay quiet. Two native output pins
on one net remain with ERC. Project policy can promote the prompt to `block`,
set it `off`, or ignore one exact fingerprint. The check covers schematic net
assignments; it does not prove PCB copper continuity or external wiring.

The regression set covers shared-net fault and distinct-net control, bounded
aliases, DNP/duplicate/ambiguous/open/incomplete endpoints, output pin types,
policy and ignore behavior, stable evidence under mapping reordering, CLI/MCP
parity, three-process hash-seed report stability, catalog reachability, and
selector ownership. Tooling-owned synthetic fault/control schematics are
repeated with digest-pinned KiCad 10.0.0 and
10.0.5 Docker images; see the
[fixture record](../tests/fixtures/design_lint/i2s-clock-frame-same-net/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_i2s_clock_frame_same_net.py \
  tests/test_design_lint_mcp_parity_i2s_clock_frame_same_net.py \
  tests/test_design_lint_determinism_i2s_clock_frame.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2s_clock_frame_same_net")'

KICAD_RUN_NATIVE_I2S_CLOCK_FRAME_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_i2s_clock_frame_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2s_clock_frame_same_net")'
```

## Review native I2S bit clock and serial data pins assigned to one net

`bus.i2s_clock_data_same_net` emits a default `review` finding when a fitted
U/IC has a complete unique native pin inventory, exactly one bounded bit-clock
role, and a serial-data role on the same exact schematic net. Explicit
`BCLK`, `BCK`, `BITCLK`, or `BITCLOCK` roles provide I2S context. `SCK` is
accepted only with an `I2S` token; data roles are bounded to I2S-qualified
`DATA`, `DIN`, `DOUT`, `SDI`, or `SDO` names, and `SD`, `SDATA`, `SDIN`, or
`SDOUT` tokens beside that I2S clock context. Generic `SCK` and `SDO` alone
are not treated as an I2S pair.

The finding is a review cue because native function names do not establish
that the project uses I2S or requires separate nets. Duplicate or ambiguous
clock roles, DNP components, open or multiply assigned pins, incomplete
inventories, and two output pins stay quiet. Project policy can promote the
prompt to `block`, set it `off`, or ignore one exact fingerprint. The check
covers schematic net assignments; it does not prove PCB copper continuity or
external wiring.

The regression set covers a shared-net fault, distinct-net control, bounded
aliases and unrelated SPI-name controls, DNP/duplicate/ambiguous/open/incomplete
endpoints, output pin types, policy and ignore behavior, stable evidence under
mapping reordering, three-process hash-seed report stability, CLI/MCP parity,
catalog reachability, and selector ownership. Digest-pinned KiCad 10.0.0 and
10.0.5 Docker images repeat the tooling-owned synthetic fault/control
schematics; see the
[fixture record](../tests/fixtures/design_lint/i2s-clock-data-same-net/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_i2s_clock_data_same_net.py \
  tests/test_design_lint_mcp_parity_i2s_clock_data_same_net.py \
  tests/test_design_lint_determinism_i2s_clock_data.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2s_clock_data_same_net")'

KICAD_RUN_NATIVE_I2S_CLOCK_DATA_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_i2s_clock_data_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2s_clock_data_same_net")'
```

## Review I2S data outputs sharing one net

`bus.i2s_data_outputs_share_net` is an off-by-default review heuristic for
complete fitted U/IC inventories with one assigned I2S bit-clock context and
bounded `SDO`, `SDOUT`, `DOUT`, or `DATA_OUT` output functions. It reports when
outputs on two or more devices share one exact non-return net, while leaving
two native `output` pins to ERC. It does not infer that shared outputs are
wrong: tri-state and time-division audio topologies may intentionally share a
data net. Projects can enable the rule as `review` or `block`, or ignore an
exact finding fingerprint. The synthetic native fault and separate-output
control repeat on digest-pinned KiCad 10.0.0 and 10.0.5 with clean ERC. See the
[fixture record](../tests/fixtures/design_lint/i2s-data-output-sharing/README.md)
for hashes and limits.

```sh
.venv/bin/python -I -m pytest tests/test_i2s_data_output_sharing.py \
  tests/test_design_lint_mcp_parity_i2s_clock_data_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2s_data_outputs_share_net")'

KICAD_RUN_NATIVE_I2S_DATA_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2s_data_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2s_data_outputs_share_net")'
```

## Review I2S signal pins assigned to named rails

`bus.i2s_signal_on_named_rail` emits a default `review` finding when a fitted
IC or connector has a complete, unique native pin inventory and an identified
I2S clock, word-select, data, or master-clock pin is assigned to a net whose
label matches the existing supply-like or return-like clue vocabulary. A
bounded `I2S` token in pin-function metadata identifies the interface
directly. Generic aliases require the same complete endpoint to have exactly
one assigned strong bit-clock (`BCLK`, `BCK`, `BITCLK`, or `BITCLOCK`) and one
assigned word-select (`LRCK`, `LRCLK`, `WCLK`, `WORDCLOCK`, `WORDSEL`,
`WORDSELECT`, or `WS`) pin. `SCK` alone does not establish this generic
context. The review identifies the pin, native function, role, endpoint
identity basis, net assignment, and rail-label clue.

This is an identity and label heuristic. It does not establish that the
interface is active, the label is the electrical potential, the assignment is
wrong, or I2S signals must use separate nets. A deliberate strap or unusual
pin mux can be valid. Duplicate, ambiguous, open, multiply assigned, DNP, or
incomplete endpoints stay quiet. Project policy can promote the cue to
`block`, turn it `off`, or ignore one exact fingerprint. The check covers
schematic net assignments; it does not prove PCB copper continuity or
external wiring.

Synthetic regressions cover explicit I2S roles on supply-like and return-like
labels, contextual generic connector aliases, a distinct-net control, generic
SPI and unpaired-clock controls, incomplete and ambiguous evidence, policy,
repair, stable ordering, CLI/MCP parity, and three-process hash-seed report
stability. The tooling-owned fault/control schematics are exported twice and
checked with digest-pinned KiCad 10.0.0 and 10.0.5 Docker images; see the
[fixture record](../tests/fixtures/design_lint/i2s-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_i2s_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_i2s_signal_named_rail.py \
  tests/test_design_lint_determinism_i2s_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2s_signal_on_named_rail")'

KICAD_RUN_NATIVE_I2S_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_i2s_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2s_signal_on_named_rail")'
```

## Review JTAG signal pins assigned to named rails

`bus.jtag_signal_on_named_rail` emits a default `review` finding when a fitted
IC or connector has a complete, unique native pin inventory and an identified
JTAG TCK, TMS, TDI, TDO, TRST, or RTCK pin is assigned to a net whose label
matches the existing supply-like or return-like clue vocabulary. A bounded
`JTAG` token in a pin-function identifies the endpoint directly. Generic
`TCK` and `TMS` aliases require exactly one uniquely assigned pin of each role
on that same endpoint. `JTCK` and `JTMS` alone remain excluded because those
names can describe SWD signals. ARM documents the signal roles and its optional
RTCK extension in the [Debug Interface v5 specification][arm-jtag-signals].

This is an endpoint-identity and label heuristic. It does not establish that
JTAG is active, that the label is the electrical potential, that the pin
assignment is wrong, or that the signals must be isolated from rails. A
deliberate strap or unusual pin mux can be valid. Duplicate or ambiguous role
functions, open or multiply assigned examined pins, DNP endpoints, and
incomplete inventories stay quiet. Project policy can promote the cue to
`block`, turn it `off`, or ignore one exact fingerprint. The check covers
schematic net assignments; it does not prove PCB copper continuity or external
wiring.

Synthetic regressions cover explicit JTAG roles, contextual generic connector
aliases, SWD and SPI controls, DNP/incomplete/ambiguous/open cases, policy,
repair, stable ordering, CLI/MCP parity, and three-process hash-seed report
stability. The tooling-owned fault/control schematics are exported twice and
checked with digest-pinned KiCad 10.0.0 and 10.0.5 Docker images; see the
[fixture record](../tests/fixtures/design_lint/jtag-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_jtag_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_jtag_signal_named_rail.py \
  tests/test_design_lint_determinism_jtag_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_signal_on_named_rail")'

KICAD_RUN_NATIVE_JTAG_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_jtag_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_signal_on_named_rail")'
```

## Review fitted JTAG TDO outputs sharing one net

`bus.jtag_tdo_outputs_share_net` emits a default `review` finding when at least
two fitted U/IC devices each contribute one uniquely identified JTAG TDO pin to
the same exact non-return schematic net. It requires complete unique pin
inventory, native pin-function and electrical-type evidence, and one net
assignment per pin. Exact TDO aliases are bounded; compound names such as
`TDO/SWO` are excluded. Nets with two or more native `output` pins remain with
ERC.

This is a review clue, not a claim that the schematic is wrong. A mux or
selected TAP topology can make shared TDO intentional. Project policy can
promote the rule to `block`, set it to `off`, or ignore one exact finding
fingerprint. The finding does not establish active driver behavior, JTAG
selection, PCB copper continuity, or external wiring. The source-bound native
fault/control fixtures are tooling-authored, ERC-clean, and checked repeatedly
with digest-pinned KiCad 10.0.0 and 10.0.5 images; fixture hashes and limits are
in the [fixture record](../tests/fixtures/design_lint/jtag-tdo-output-sharing/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_jtag_tdo_output_sharing.py \
  tests/test_design_lint_mcp_parity_jtag_tdo_output_sharing.py \
  tests/test_design_lint_jtag_tdo_output_sharing_architecture.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_tdo_outputs_share_net")'

KICAD_RUN_NATIVE_JTAG_TDO_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_jtag_tdo_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_tdo_outputs_share_net")'
```

## Review JTAG TDI and TDO sharing one IC pin net

`bus.jtag_tdi_tdo_same_net` emits a default `review` finding when one fitted
U/IC has exactly one uniquely identified TDI pin and one TDO pin on the same
non-return schematic net. JTAG role identity requires a complete, unique native
pin inventory and either explicit JTAG function metadata or a uniquely
assigned TCK/TMS pair. Both data pins must have one net assignment. DNP parts,
non-IC references, incomplete or ambiguous roles, open or multiply assigned
pins, and pairs of native `output` pins stay with existing checks.

The prompt asks whether this is an intentional loopback. TDI/TDO function
labels and a shared net do not prove that the device uses JTAG or that the
assignment is faulty. The rule does not infer scan-chain topology, PCB copper,
or off-board wiring. Project policy can promote, disable, or exactly ignore the
finding. Tooling-authored KiCad 10.0.0 and 10.0.5 native fault/control schematics
are repeated and checked for exact assignments, ERC errors, and normalized
netlist stability; see the
[fixture record](../tests/fixtures/design_lint/jtag-data-same-net/README.md).

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest tests/test_jtag_data_same_net.py \
  tests/test_design_lint_mcp_parity_jtag_data_same_net.py \
  tests/test_design_lint_architecture_jtag_data_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_tdi_tdo_same_net")'

KICAD_RUN_NATIVE_JTAG_DATA_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_jtag_data_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_tdi_tdo_same_net")'
```

## Review JTAG TCK and TMS sharing one IC pin net

`bus.jtag_tck_tms_same_net` emits a default `review` finding when one fitted
U/IC has uniquely identified TCK and TMS pins assigned to the same exact
non-return schematic net. Role recognition uses complete native pin inventory
and either explicit JTAG function metadata or one uniquely assigned TCK/TMS
pair. The finding asks whether the clock and mode-control connection is
intentional; it does not establish active JTAG, device configuration, or PCB
copper continuity. Two native `output` pins remain with ERC. Project policy
can promote, disable, or exactly ignore the finding. The synthetic fault and
control repeat through digest-pinned KiCad 10.0.0 and 10.0.5 exports; see the
[fixture record](../tests/fixtures/design_lint/jtag-clock-mode-same-net/README.md).
Arm's [ADIv5 JTAG signal table][arm-jtag-signals] identifies TCK as Test Clock
and TMS as Test Mode Select, which motivates this review cue without proving
the assignment is invalid.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest \
  tests/test_jtag_clock_mode_same_net.py \
  tests/test_design_lint_mcp_parity_jtag_clock_mode_same_net.py \
  tests/test_design_lint_architecture_jtag_clock_mode_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_tck_tms_same_net")'

KICAD_RUN_NATIVE_JTAG_CLOCK_MODE_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_jtag_clock_mode_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_tck_tms_same_net")'
```

## Review SWD signal pins assigned to named rails

`bus.swd_signal_on_named_rail` emits a default `review` finding when a fitted
IC or recognized connector has a complete, unique native pin inventory and
exactly one SWDIO plus one SWCLK/SWDCLK pin on separate assigned nets. Either
pin is reported when its net label matches the existing supply-like or
return-like clue vocabulary. Composite function names such as
`SYS_JTMS-SWDIO` and `SYS_JTCK-SWCLK` are supported. `JTMS` and `JTCK` alone do
not identify SWD. When the complete pair is present, one additional uniquely
assigned `SWO` pin or reset pin on a third net is also reviewed if its own
assigned net has a supply-like or return-like label. A function that explicitly
names `SWO`, including a combined `JTDO-SWO` label, is recognized; `JTDO` alone
is not. Reset recognition is limited to bounded `RESET`, `RESETN`, `NRESET`,
`NRST`, or `NSRST` function tokens.

This is an endpoint-identity and label heuristic. It does not establish that
SWD is enabled, that the label is the electrical potential, or that an
assignment is wrong. The predicate checks the signal pin's direct net
assignment; normal SWDIO pull-up and SWCLK pull-down resistor paths are outside
its scope. Duplicate or ambiguous roles, open or multiply assigned pair pins,
same-net pairs, DNP endpoints, and incomplete inventories stay quiet. SWO and
reset are optional and are never required by this check; duplicate, ambiguous,
open, multiply assigned, or pair-shared optional pins are ignored without
suppressing the required pair findings. This does not establish reset polarity,
state, or timing, or assess PCB copper and continuity.
Projects can promote the cue to `block`, turn it `off`, or ignore one exact
fingerprint.

The SWDIO/SWCLK role pair follows Arm's [Debug Interface v5 specification][arm-swd-signals];
the optional SWO trace output follows the [CoreSight Architecture Specification][arm-coresight-swo].
Arm's [Cortex Debug Connector][arm-cortex-debug-connector] defines an optional
`nRESET` contact, and its typical SWD circuit shows a reset connection and
pull-up. Synthetic regressions cover direct rail assignments on SWDIO, SWCLK,
SWO, and reset, a resistor-bias control, explicit connector functions,
JTMS/JTCK/TDO-only and incomplete-pair controls, optional/ambiguous/open reset
and SWO boundaries, policy, source-bound evidence, stable ordering, CLI/MCP
parity, and three-process hash-seed stability. The tooling-owned fault/control
schematics are exported twice with digest-pinned KiCad 10.0.0 and 10.0.5 Docker
images; see the
[fixture record](../tests/fixtures/design_lint/swd-signal-named-rail/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_swd_signal_named_rail.py \
  tests/test_design_lint_mcp_parity_swd_signal_named_rail.py \
  tests/test_design_lint_determinism_swd_signal_named_rail.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.swd_signal_on_named_rail")'

KICAD_RUN_NATIVE_SWD_SIGNAL_NAMED_RAIL_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_swd_signal_named_rail_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.swd_signal_on_named_rail")'
```

## Review an SWD connector without an identified return

`connector.swd_pair_without_return_review` asks for review when generic
connector contacts map to both exact native SWDIO and SWCLK/SWDCLK nets, but
no connector pin function or current source-matched map identifies a return
contact. The connector inventory must be complete. A named return contact, a
current map covering the SWD pair, or an explicit `NOT_APPLICABLE` disposition
suppresses the prompt. A `GND` net name without a return role does not identify
the connector contact as a return. The interface may be intentionally
isolated or receive its reference elsewhere; this rule does not require board
ground or prove external wiring or PCB continuity. Project policy can set it
to `block` or `off`, or ignore one exact finding.

Synthetic tests cover the missing-role fault, native and mapped return
controls, stale and not-applicable maps, policy overrides, stable ordering,
and CLI/MCP parity. The native source keeps the SWD assignments but changes
the contact function to generic `Pin_5` while retaining the `GND` net label;
the control has an explicit `GND` function. Both export twice with
digest-pinned KiCad 10.0.0 and 10.0.5 images. See the
[fixture record](../tests/fixtures/design_lint/swd-connector-return-native/README.md).

```sh
.venv/bin/python -I -m pytest -q tests/test_swd_connector_return_review.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and design_lint_rule(rule_id="connector.swd_pair_without_return_review")'

KICAD_RUN_NATIVE_SWD_GENERIC_CONNECTOR_FIXTURES=1 KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
  .venv/bin/python -I -m pytest -q tests/test_swd_connector_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.swd_pair_without_return_review")'
```

## Review generic connector contacts on JTAG nets

`bus.jtag_generic_connector_pair_review` asks whether a fully inventoried
generic connector belongs to a JTAG interface when it has generic contacts on
both exact nets of a fitted U/IC endpoint's native TCK and TMS functions. Only
explicit TCK/TMS tokens qualify; JTCK/JTMS alone are excluded because those
names can also describe SWD pins. A current source-matched connector map
covering both roles and nets, or a reviewed `NOT_APPLICABLE` disposition,
suppresses the prompt. The heuristic does not identify connector purpose,
require every JTAG signal or ground/power contact to be exposed, or prove PCB
copper continuity. Project policy can set it to `block` or `off`, or ignore one
exact finding.

Synthetic fault/control schematics, role-token boundaries, source-map status,
incomplete and ambiguous evidence, overrides, ignores, and report ordering are
covered. CLI/MCP output is compared. Tooling-owned schematics export twice
with digest-pinned KiCad 10.0.0 and 10.0.5 images. See the [synthetic fixture
record](../tests/fixtures/design_lint/jtag-generic-connector-native/README.md)
for source hashes and the native export boundary. Select the focused checks
with:

```sh
python -I -m pytest -q tests/test_jtag_generic_connector_pair_review.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_generic_connector_pair_review")'
```

## Review a mapped crystal load network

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
load capacitor for review. The formula uses nominal capacitor values; it does
not model component tolerances. This is not proof of oscillator startup,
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

This static check does not model resistor tolerance, FB bias current, loop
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

## Review an unconfigured native feedback-divider pattern

`power.regulator_feedback_map_coverage_missing` adds a default-`review`
coverage prompt when the current policy has no `regulator_feedback_map` and the
native netlist shows a narrow two-resistor feedback pattern. It requires one
fitted component with exactly one assigned `FB`, `FBK`, `VFB`, `ADJ`, or `VADJ`
input pin and one assigned `OUT`, `OUTPUT`, or `VOUT` output/power-output pin.
Exactly two fitted, recognized, numeric resistors must touch the feedback net:
one reaches the named output net and the other reaches a distinct reference
net. An additional resistor using a standard `R` reference or the exact
`Device:R` symbol suppresses the candidate if its direct path or value cannot
be resolved.

The finding is tied to the current native netlist digest and reports the pins,
nets, resistor references, and values that matched. A project-authored
`regulator_feedback_map` suppresses this coverage prompt; the mapped
`power.regulator_feedback_mismatch` rule then checks the exact requirement.
Project policy can promote the prompt to `block`, turn it `off`, or ignore the
exact fingerprint with a reason.

This pattern does not identify the component as a regulator or prove the pin
must be feedback. It does not establish the output target, reference voltage,
resistor suitability, analog performance, or PCB continuity. Alternate pin
aliases/types, arrays, indirect networks, DNP/unknown-value branches, and
ambiguous assignments are not classified. Resistor arrays and nonstandard
resistor symbol identities may coexist with a detected two-resistor pattern
and do not necessarily suppress this review. Additional non-resistor
components on the feedback net also do not suppress it, so the pattern remains
a prompt for independent project review.

Run the focused synthetic/parity slice with:

```sh
python -I -m pytest tests/test_regulator_feedback_coverage_review.py \
  tests/test_regulator_passive_map_coverage_parity.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.regulator_feedback_map_coverage_missing")'
```

The native cases reuse tooling-owned synthetic regulator sources and exact
KiCad 10.0.0/10.0.5 images; set
`KICAD_RUN_NATIVE_REGULATOR_FEEDBACK_FIXTURES=1` to include them. They do not
use external or private project sources.

## Review mapped regulator pin roles

`power.regulator_pin_role_mismatch` checks optional `expected_function` and
`expected_electrical_type` values on pin entries in the existing
`design_lint.regulator_passive_topology_map`. For example:

```json
{"pin": "U1.2", "net": "FB", "expected_function": "FB", "expected_electrical_type": "input"}
```

The rule compares only fields the project supplies, and only after the exact
mapped component identity and complete pin inventory match. A missing or
different native function/type produces a `REVIEW` finding. If neither field
is present, the pin-role rule is quiet and the existing component/net topology
check behaves as before. Project policy can promote this rule to `block`, turn
it `off`, or ignore one exact finding.

These fields describe the selected schematic symbol's native metadata. The
project owner must review their basis independently; the checker does not
verify them against a datasheet or the physical component. This check does not
infer an isolated converter, validate an optocoupler feedback loop, establish
galvanic isolation, or assess PCB copper or analog performance. The synthetic
fault/control source files are documented in the
[regulator topology fixture README](../tests/fixtures/design_lint/regulator-required-passive-native/README.md).

## Review mapped active regulator-support pin roles

`power.regulator_support_pin_role_mismatch` uses a separate
`design_lint.regulator_support_pin_role_map` for active parts such as an
optocoupler or a secondary reference. Each entry names the regulator context,
the independently reviewed basis, each component's exact value, symbol,
footprint identity, and complete pin inventory. Pin expectations may state the
selected symbol's native function, electrical type, or both:

```json
{
  "regulator_support_pin_role_map": {
    "schema_version": "1",
    "basis": "Reviewed synthetic feedback-support map",
    "requirements": [{
      "id": "main-feedback-support",
      "basis": "Approved project pin-role review",
      "regulator_reference": "U1",
      "components": [{
        "role": "feedback isolator",
        "reference": "U2",
        "value": "SYNTH-ISO",
        "symbol": "Synthetic:FeedbackIsolator",
        "footprint": "Synthetic:SOIC-4",
        "pins": [
          {"pin": "U2.1", "expected_function": "IN", "expected_electrical_type": "input"},
          {"pin": "U2.2", "expected_function": "OUT", "expected_electrical_type": "output"}
        ]
      }]
    }]
  }
}
```

The rule compares authored fields only. It reports an absent or differently
identified mapped component, DNP state, incomplete native pin inventory, and
missing or mismatched native role metadata. A match does not prove the map
against a datasheet, establish isolation or feedback connectivity, or validate
analog behavior. Unmapped devices are not guessed. Policy can set the rule to
`block` or `off`, or ignore one exact finding. Synthetic native cases are
documented in the
[support-role fixture README](../tests/fixtures/design_lint/regulator-support-pin-roles-native/README.md).

## Review mapped active regulator-support pin-to-net assignments

`power.regulator_support_pin_net_mismatch` uses the separate
`design_lint.regulator_support_pin_net_map`. Each entry names the reviewed
regulator context, exact active support-component identity, and every pin in
the native inventory. Each pin explicitly declares its expected net name, or
`null` when it is expected to remain unconnected:

```json
{
  "regulator_support_pin_net_map": {
    "schema_version": "1",
    "basis": "Reviewed synthetic feedback-support connectivity map",
    "requirements": [{
      "id": "main-feedback-support",
      "basis": "Approved project pin-to-net review",
      "regulator_reference": "U1",
      "components": [{
        "role": "feedback isolator",
        "reference": "U2",
        "value": "SYNTH-ISO",
        "symbol": "Synthetic:FeedbackIsolator",
        "footprint": "Synthetic:SOIC-4",
        "pins": [
          {"pin": "U2.1", "expected_net": "PRIMARY_FEEDBACK"},
          {"pin": "U2.2", "expected_net": "ISOLATOR_OUTPUT"}
        ]
      }]
    }]
  }
}
```

The rule reports exact identity, fit, inventory, and pin-to-net mismatches as
`REVIEW`. It compares only nets named in this project map. It does not infer
component roles or expected connectivity, validate the map against a
datasheet, or prove a physical bond, PCB copper continuity, component
conduction, isolation, feedback stability, or analog performance. The pin-role
metadata rule remains separate. Project policy can set this rule to `block` or
`off`, or ignore one exact finding. Synthetic exact-version cases are
documented in the
[support pin-net fixture README](../tests/fixtures/design_lint/regulator-support-pin-nets-native/README.md).

## Review missing active regulator-support pin-net map coverage

`power.regulator_support_pin_net_map_coverage_missing` compares the
source-matched active-component inventory in
`design_lint.regulator_support_pin_role_map` with the separate
`design_lint.regulator_support_pin_net_map`. It prompts when a role-mapped
component or one of its role-mapped pins is absent from the pin-net map. It
does not infer expected nets. No role map means no coverage claim, and a
complete pin-net map is a quiet control.

This is a default-`REVIEW` coverage prompt. Project policy can set it to
`block` or `off`, or ignore one exact finding. Matching map coverage does not
verify that either authored map is correct for the physical component, and a
native schematic comparison does not prove PCB copper continuity or device
behavior. Exact-version synthetic source-hashed cases are documented in the
[support pin-net fixture README](../tests/fixtures/design_lint/regulator-support-pin-nets-native/README.md).

## Review a mapped signal-input divider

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
the checker does not verify those sources. Without both resistor bounds, it
reports only the nominal interval. It does not model receiver leakage, source
impedance, protection leakage, transients, analog accuracy, or PCB copper
connectivity. An ERC-clean schematic export cannot verify the physical return
path. The tooling-owned synthetic fault/control cases do not represent a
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

## Review a mapped first-order RC filter

The `filter.rc_corner_mismatch` rule runs only when the project supplies
`design_lint.rc_filter_map`. The project names each resistor and capacitor,
their symbols, footprints, pins, input, filtered, and reference nets, acceptable
nominal values, target corner range, and review basis. Without the map, the
coverage report is `NOT_REQUESTED` and the linter does not infer a filter from
component references, values, or net names.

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

The synthetic value-mutation test changes C from `100nF` to `220nF` while all
pin-to-net assignments remain the same. Connectivity therefore remains
unchanged while this source-bound value comparison reports a nominal corner
outside the target. The comparison is separate from project-authored SPICE
decks; equivalent SPICE detection was not benchmarked. The estimate does not
model source or load impedance, multiple poles, active filters, component
tolerance, transient response, analog safety, or PCB copper. Extra-part
recognition is limited to supported two-pin passive reference patterns. These
synthetic checks use no private board fixtures.

## Review all-open generic contacts in connector peer groups

`connector.generic_peer_pin_all_open` is a default-off prompt for an unassigned
generic passive or signal contact on every comparable connector. Comparison
uses exact native-symbol peers, or cross-symbol peers with matching native
`PART_ID`, value, footprint, full pin inventory, pin functions, and electrical
types. The prompt normally requires a different pin to share one exact net
across the peers. A current source-matched `peer_assignment_group` can provide
the comparison scope when no such shared-net anchor exists. Without either
that anchor or a current reviewed group, the all-open contact remains quiet.

The group defines which connectors to compare; it does not say their contacts
should be common or that an open contact is a defect. Native generic pin
metadata does not identify signal, return, or power intent. Review the approved
pinout. Project policy can enable `review`, promote it to `block`, turn it off,
or ignore one exact finding. The schematic report does not establish PCB
copper continuity or off-board wiring.

The tooling-owned native schematic and its source digest are documented in the
[reviewed peer-group fixture README](../tests/fixtures/design_lint/generic-peer-reviewed-scope-all-open-native/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_connector_peer_pin_all_open.py \
  tests/test_connector_peer_reviewed_scope_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.generic_peer_pin_all_open")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_peer_reviewed_scope_all_open_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.generic_peer_pin_all_open")'
```

## Review generic power contacts open across connector peers

`connector.footprint_peer_generic_power_pin_all_open` is a default-`review`
prompt for a generic `Pin_N` or numeric-only contact with native electrical
type `power_in` or `power_out` when that same pin is open on every eligible
footprint-similar connector peer. It requires complete matching native pin
metadata and either another shared-net anchor or a current, source-matched
peer-assignment group. It does not infer that the contacts are power rails,
that they should be connected, or that they should share a net.

The individual connector checks already prompt on unassigned generic native
power pins. This peer rule adds the group pattern to the review evidence; it is
a review-context improvement rather than a new detection claim. The default
prompt is non-blocking, and project policy can choose `review`, `block`, or
`off`, and can ignore one exact fingerprint. A reviewed pinout remains the
authority for whether each contact should be used. The schematic report does
not establish PCB copper continuity or off-board wiring.

The fault and connected-control schematics are tooling-owned fixtures. Docker
exports them twice under KiCad 10.0.0 and 10.0.5:

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_peer_generic_power_all_open.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_all_open.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_all_open")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_unanchored_all_open_native.py \
  -m 'design_lint and connector_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_all_open")'
```

Fixture source digests and interpretation are recorded in the
[connector footprint-alias fixture README](../tests/fixtures/design_lint/connector-footprint-alias-native/README.md).

## Review partial-open generic power contacts across connector peers

`connector.footprint_peer_generic_power_pin_open_outlier` is a separate
default-`review` prompt for a generic `Pin_N` or numeric-only contact with native
type `power_in` or `power_out` when one fitted footprint-similar alias has an
exact net assignment and another is open. Assigned peers must use the same
exact net. The comparison needs a separate common-net anchor or a current
source-matched shared peer-assignment group. Anchorless prompts stay quiet
when every open pin has a current explicit intentional-open reason.

The individual power-pin rules already report the open contact. This rule adds
the peer pattern to that review evidence; it is a context gain, not a new
defect-detection claim. Similar symbols and peer grouping do not prove that the
contact must connect. Project policy can choose `review`, `block`, or `off`, or
ignore one exact fingerprint. The report does not establish PCB copper or
off-board continuity.

The synthetic fault, controls, and CLI/MCP parity cases are selected with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_generic_power_partial_open.py \
  tests/test_design_lint_mcp_parity_connector_generic_power_partial_open.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_open_outlier")'
```

The native source-hashed fault and connected control are exported twice in
digest-pinned Docker KiCad 10.0.0 and 10.0.5 images:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_peer_generic_power_partial_open_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_open_outlier")'
```

Fixture source digests and limits are recorded in the
[connector footprint-alias fixture README](../tests/fixtures/design_lint/connector-footprint-alias-native/README.md).

## Review unanchored generic power-pin splits across connector aliases

`connector.footprint_peer_generic_power_pin_unanchored_split` is a
default-review heuristic for a generic native `Pin_N` or numeric-only contact
whose KiCad electrical type is `power_in` or `power_out`. It compares fitted,
footprint-similar connector aliases with complete matching pin inventories and
metadata when each peer has one exact assignment, the nets differ, and no
other pin provides a common-net anchor. The rule names the power pin even when
the project has not authored a peer-assignment group.

This finding adds pin-level review context to the existing scope/coverage
prompt. Connector similarity and a native power type do not establish that
the ports share an interface or that separate supplies should be joined.
Current source-matched peer groups leave these assignments to the existing
scoped generic-pin rule; separate groups stay outside the comparison. Project
policy can set the rule to `block` or `off`, or ignore one exact finding.

Run the synthetic fault, controls, configuration, and determinism cases with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_footprint_generic_power_pin_split.py \
  -m 'design_lint and connector_lint and power_lint and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_unanchored_split")'
```

The source-hashed synthetic schematic and connected control run twice under
digest-pinned Docker KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_footprint_generic_power_pin_split_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_generic_power_pin_unanchored_split")'
```

Fixture hashes, expected output, and the heuristic boundary are recorded in the
[connector footprint-alias fixture README](../tests/fixtures/design_lint/connector-footprint-alias-native/README.md).

## Review assigned connector power-input pins omitted from the pinout

`connector.unreviewed_power_input_assignment` emits a default `REVIEW` finding
for a fitted connector pin when all of these facts hold: the project has
recorded a complete connector-inventory review, the individual pin remains
unaccounted for by that connector's interface or not-applicable disposition,
KiCad assigns the pin the native `power_in` electrical type, and the current
netlist assigns the pin to a net. The finding includes the exact pin, native
function, assigned net, connector-coverage status, and raw netlist digest.

This closes a narrower coverage gap than the existing unconnected-power-pin
and mapped-supply rules: a connected native power-input contact can be absent
from the reviewed pinout, so no project-authored role or power endpoint exists
to check. Review the approved pinout and add a current interface map or a
reasoned unlisted/not-applicable disposition. This prompt does not decide
whether the contact is a supply, return, or another role, require it to share
a net with another connector, or establish PCB continuity. The complete
connector-coverage lane remains `REVIEW` while a pinout gap exists, even if
this individual rule is turned off.

The check is bounded by the candidate inventory scan, requires an explicit
inventory-review basis, excludes DNP and explicitly accounted connectors, and
only compares evidence that matches the current exported pin type and net.
Incorrect symbol metadata, custom connectors outside the scan, and a complete
but incorrect project pinout are outside its detection.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_power_input.py \
  tests/test_design_lint_mcp_parity_unreviewed_power_input.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.unreviewed_power_input_assignment")'
```

The digest-pinned native case reuses the tooling-owned connector fixture and
checks its connected `power_in` pins against missing and explicit
not-applicable dispositions on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_unconnected_power_input_native_fixture_lane.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_power_input_assignment")'
```

## Review assigned connector power-output pins omitted from the pinout

`connector.unreviewed_power_output_assignment` emits a default `REVIEW`
finding for each fitted connector pin that remains unaccounted for after a
complete connector-inventory review, has native electrical type `power_out`,
and has a current net assignment. The pin type, exact net membership, and
coverage evidence must match the current native netlist; the finding carries
the raw netlist digest.

The existing `connector.unconnected_power_output` rule reviews open generic
power-output contacts. Mapped-supply checks require a project-authored role.
This check covers the assigned contact that remains outside the reviewed
pinout. It asks the project owner to record the contact's interface role or
why it is outside the interface. `power_out` does not establish that the
connector contact is a board power source or that a peer contact must share
its net. Schematic assignment does not establish PCB continuity. Connector
coverage remains `REVIEW` even when this specific prompt is turned off.

The check requires an inventory-review basis and excludes open pins, DNP
connectors, explicit interface or not-applicable dispositions, stale coverage
evidence, and connectors outside the candidate scan. Incorrect native symbol
metadata and complete but incorrect project pinouts remain outside its
detection.

Run synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_power_output.py \
  tests/test_design_lint_mcp_parity_unreviewed_power_output.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.unreviewed_power_output_assignment")'
```

The digest-pinned native case reuses the tooling-owned generic power-output
connector fixture, verifying that the assigned control prompts for coverage
while the open fault remains with the existing open-pin rule. It also checks
that explicit not-applicable dispositions suppress the prompt on KiCad 10.0.0
and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_unconnected_power_output.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_power_output_assignment")'
```

## Review passive named connector supplies omitted from the pinout

`connector.unreviewed_passive_supply_assignment` emits a default `REVIEW`
finding for an assigned, fitted, passive connector pin with an exact or
unambiguous compound supply function recognized by
`connector_power_function_key`, when the complete connector inventory has a
review basis but the current connector review leaves that pin unaccounted.
The native function, electrical type, pin number, and net membership must
match the current connector-coverage evidence; the finding carries the raw
netlist digest. `power_in` and `power_out` contacts remain with their specific
coverage rules.

This covers passive-typed connector contacts named `VBUS`, `VCC`, or another
bounded supply alias. Qualifiers such as `VBUS_SENSE` do not qualify. The
finding asks the project owner to record the pin's role or a reason it is
outside the interface. A supply-like function does not establish voltage,
direction, board role, required connection, or whether peers should share a
net. Schematic assignment does not establish PCB continuity. Turning this
prompt off does not complete connector coverage.

Open contacts, DNP connectors, stale function/type/net evidence, complete
interface or not-applicable dispositions, pins with another native electrical
type, and connector candidates outside the scan are excluded. A complete but
incorrect authored pinout remains outside this rule's detection.

Run synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_passive_supply.py \
  tests/test_design_lint_mcp_parity_unreviewed_passive_supply.py \
  -m 'design_lint and connector_lint and design_lint_rule(rule_id="connector.unreviewed_passive_supply_assignment")'
```

The digest-pinned native lane exports a passive `VBUS` fault and a qualified
`VBUS_SENSE` valid control twice on KiCad 10.0.0 and 10.0.5. The synthetic
source hashes and fixture intent are recorded in the
[fixture README](../tests/fixtures/design_lint/generic-connector-passive-supply/README.md):

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_passive_supply_native.py \
  -m 'design_lint and connector_lint and power_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_passive_supply_assignment")'
```

## Review passive connector returns omitted from the pinout

`connector.unreviewed_passive_return_assignment` emits a default `REVIEW`
finding for an assigned, fitted, passive connector pin whose native function
is recognized as return-like by `is_return_function`, when a complete
connector-inventory review exists but the current interface or
not-applicable decision leaves that pin unaccounted. The finding binds the
exact function, electrical type, pin number, net membership, connector
coverage basis, and raw netlist digest.

The prompt asks the project owner to record the connector pin's role or a
reason it is outside the interface. It does not identify the role as signal
ground versus chassis or shield, and it does not infer that different return
nets should be joined. A project-authored interface may explicitly keep return
domains separate. Native schematic assignment does not prove PCB continuity.
Shield, chassis, earth, shield-qualified return functions, open contacts,
DNP connectors, stale evidence, non-passive pins, and pins already covered by
an authored disposition stay outside this predicate. Turning the prompt off
does not complete connector coverage.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_passive_return.py \
  tests/test_design_lint_mcp_parity_unreviewed_passive_return.py \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.unreviewed_passive_return_assignment")'
```

The digest-pinned native case reuses the synthetic four-port DB9 PWM
fault/control schematics and KiCad 10.0.0/10.0.5 exports. The fault reports
the eight omitted passive return contacts; the authored pinout control is
quiet while retaining explicit per-port return domains:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_numbered_return_native_fixture_lane.py \
  -m 'design_lint and connector_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_passive_return_assignment")'
```

## Review other assigned passive connector contacts omitted from the pinout

`connector.unreviewed_passive_contact_assignment` emits a default `REVIEW`
finding for a fitted, assigned, unaccounted passive connector pin with a
meaningful non-generic native function, after the project has reviewed its
complete connector inventory. Exact and unambiguous compound supply functions
remain with the supply checks, and recognized return functions remain with
the return check. Qualified functions such as `VBUS_SENSE` can receive this
neutral contact prompt because they do not have an unambiguous supply category.
The current native function, electrical type, pin number, net membership,
inventory-review basis, and raw netlist digest must match.

The broader connector coverage report already lists every unaccounted pin and
keeps the project at `REVIEW`. This rule adds an individually named and
policy-addressable prompt, rather than claiming separate electrical defect
detection. It can help focus review on passive contacts such as `UART_TX`,
`SDA`, or `D+`. The symbol function is only a clue: the prompt does not classify
the contact's role, decide whether pins should share a net, establish
off-board wiring, or prove PCB continuity. Generic and numeric-only functions,
open contacts, DNP connectors, stale evidence, other electrical types, and
connectors outside the candidate scan are excluded. Turning this rule off does
not complete connector coverage.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_passive_contact.py \
  tests/test_design_lint_mcp_parity_unreviewed_passive_contact.py \
  -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.unreviewed_passive_contact_assignment")'
```

The native fault and control schematics are synthetic, digest-pinned fixtures;
their source record is in the
[fixture README](../tests/fixtures/design_lint/passive-connector-contact-native/README.md).

The digest-pinned native cases export one assigned `UART_TX` fault and one open
contact control twice on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_unreviewed_passive_contact_native.py \
  -m 'design_lint and connector_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_passive_contact_assignment")'
```

## Review other assigned active connector contacts omitted from the pinout

`connector.unreviewed_active_contact_assignment` emits a default `REVIEW`
finding for a fitted, assigned connector pin left outside the project-authored
pinout when its native electrical type is `input`, `output`, `bidirectional`,
`tri_state`, `open_collector`, or `open_emitter` and its function is meaningful
and non-generic. Recognized supply and return functions remain with their
specific checks. The current function, electrical type, pin number, assigned
net, inventory-review basis, and raw netlist digest must match.

Connector peer checks need comparable connector instances. This prompt also
helps review a single connector whose active contacts are absent from the
authored pinout. It is a review-aid increment: the broad connector coverage
report already lists unaccounted pins and keeps coverage at `REVIEW`. Symbol
function and electrical type do not establish protocol, direction at the board
boundary, required net relationships, off-board wiring, or PCB continuity.
Generic and numeric-only functions, passive or power pins, open contacts, DNP
connectors, stale evidence, unsupported electrical types, and connectors
outside the candidate scan are excluded. Turning this rule off does not
complete connector coverage.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest \\
  tests/test_connector_unreviewed_active_contact.py \\
  tests/test_design_lint_mcp_parity_unreviewed_active_contact.py \\
  -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.unreviewed_active_contact_assignment")'
```

The native fault and control schematics are synthetic, digest-pinned fixtures;
their source record is in the
[fixture README](../tests/fixtures/design_lint/active-connector-contact-native/README.md).
The exact-version cases export one assigned `UART_RX` fault and one open
contact control on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \\
  tests/test_connector_unreviewed_active_contact_native.py \\
  -m 'design_lint and connector_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_active_contact_assignment")'
```

## Review open active connector contacts omitted from the pinout

`connector.unreviewed_open_active_contact` emits a default `REVIEW` finding
for a fitted, open connector pin left outside the project-authored pinout when
its native electrical type is `input`, `output`, `bidirectional`,
`tri_state`, `open_collector`, or `open_emitter` and its function is meaningful
and non-generic. Recognized supply and return functions remain with their
specific checks. The current function, electrical type, pin inventory,
complete-inventory review basis, absence of a net assignment, and raw netlist
digest must match.

An open pin may be intentionally marked no-connect or may be missing a
connection; the native netlist does not distinguish those cases. This rule
adds an individually named, policy-addressable pinout question while broad
connector coverage already keeps the report at `REVIEW`. It does not establish
that the contact must be connected, infer its protocol or board-boundary
direction, or prove off-board wiring or PCB continuity. A complete authored
pinout with a reasoned intentional-open disposition suppresses the prompt.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_active_contact.py tests/test_design_lint_mcp_parity_unreviewed_open_active_contact.py -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.unreviewed_open_active_contact")'
```

The exact-version native lane reuses the synthetic assigned/open contact pair:
the open source is the fault for this rule, and the assigned source is its
control. Both export twice on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_active_contact_native.py -m 'design_lint and connector_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_open_active_contact")'
```

## Review open passive connector contacts omitted from the pinout

`connector.unreviewed_open_passive_contact` emits a default `REVIEW` finding
for a fitted, open connector pin left outside the project-authored pinout when
its native electrical type is `passive` and its function is meaningful and
non-generic. Recognized supply and return functions remain with their specific
checks. The current function, electrical type, pin inventory, complete-inventory
review basis, absence of a net assignment, and raw netlist digest must match.

Passive is a broad KiCad electrical type and does not identify a contact role.
An open pin may be an intentional no-connect or a forgotten assignment. This
rule adds an individually named, policy-addressable pinout question while broad
connector coverage already keeps the report at `REVIEW`. It does not establish
that the contact must connect to another pin, infer its protocol or boundary
direction, or prove off-board wiring or PCB continuity. A complete authored
pinout with a reasoned intentional-open disposition suppresses the prompt.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_passive_contact.py tests/test_design_lint_mcp_parity_unreviewed_open_passive_contact.py -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.unreviewed_open_passive_contact")'
```

The exact-version native lane reuses the tooling-owned passive-contact pair:
the open source is the fault for this rule, and the assigned source is its
control. Both export twice on KiCad 10.0.0 and 10.0.5:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_passive_contact_native.py -m 'design_lint and connector_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_open_passive_contact")'
```

## Review open untyped connector contacts omitted from the pinout

`connector.unreviewed_open_untyped_contact` emits a default `REVIEW` finding
for a fitted, open connector pin left outside the project-authored pinout when
its native electrical type is `free` or `unspecified` and its function is
meaningful and non-generic. Recognized supply and return functions remain with
their specific checks. Current native function, electrical type, pin inventory,
complete-inventory review basis, no-net assignment, and raw netlist digest must
match the connector coverage evidence.

The types `free` and `unspecified` do not establish a pin's role. An open pin
may be intentional or may need a pinout disposition. This individually named
prompt does not infer that the pin should connect to another contact, identify
its protocol, or prove off-board wiring or PCB continuity. A complete authored
pinout with a reasoned intentional-open disposition suppresses the prompt.
Broad connector coverage already keeps the report at `REVIEW`; this rule adds
policy-addressable pin-level review and is not independent electrical-defect
detection.

Run the synthetic and CLI/MCP cases with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_untyped_contact.py tests/test_design_lint_mcp_parity_unreviewed_open_untyped_contact.py -m 'design_lint and connector_lint and evidence_lint and design_lint_rule(rule_id="connector.unreviewed_open_untyped_contact")'
```

The exact-version native cases cover both native types, their open findings,
and assigned controls. The sources are exported twice on KiCad 10.0.0 and
10.0.5. See the [synthetic fixture record][untyped-contact-fixture] for details:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest tests/test_connector_unreviewed_open_untyped_contact_native.py -m 'design_lint and connector_lint and evidence_lint and native_kicad and design_lint_rule(rule_id="connector.unreviewed_open_untyped_contact")'
```

[untyped-contact-fixture]:
  ../tests/fixtures/design_lint/untyped-connector-contact-native/README.md

## Review connector return-contact distribution

`connector.return_distribution` runs only for an interface that has an
explicit project threshold in `design_lint.connector_return_distribution_map`.
The interface catalog may assign each pin a role: `signal`, `return`,
`supply`, `shield`, or `other`. This is an authored classification; the rule
does not infer roles from pin names, symbol functions, net names, or connector
type. When a threshold is configured, every mapped interface pin needs a
role. Supply, shield, and other contacts are reported but excluded from the
ratio. Without a configured threshold, coverage is `NOT_REQUESTED`.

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

## Review an unassigned mapped signal contact

`connector.mapped_interface_signal_unassigned` asks for review when a fitted
signal contact has no native net assignment and no `unconnected_pin_reasons`
entry in a complete, current connector interface map. Native pin-function
text may be generic or named; the source-matched map supplies the signal role.
Named signals can also receive protocol-specific prompts when their aliases
are recognized. For generic mapped signals, this finding can include
additional context when another current peer contact has the same mapped
signal, voltage-domain identifier, and reviewed peer group. The report names
each assigned peer pin and its exact native net so the reviewer can compare
the open contact with the mapped peers. Evidence retains the peer group and
basis, peer reference and pin, matched signal and voltage domain, and per-pin
native net assignment.

Peer grouping is review context. It does not say the contacts must share a net,
validate the selected net, prove schematic intent, or establish PCB copper or
off-board continuity. Different peer contacts may intentionally use separate
nets. DNP connectors, stale or incomplete maps, ambiguous peer assignments,
and pins with a documented intentional-open reason do not supply peer context;
the documented-open target itself stays quiet. Project policy can leave the
rule at `review`, set it to `block` or `off`, or ignore an exact finding
fingerprint.

Tooling-owned native fixtures cover a generic mapped signal beside an assigned
peer and a named `PWM_SYNC` contact that is open. The common controls are an
intentional-open reason and an assigned `PWM_SYNC` signal. Exports repeat on
exact KiCad 10.0.0 and 10.0.5 images. See the
[peer-context fixture note](../tests/fixtures/design_lint/mapped-interface-peer-context-native/README.md)
and the
[named-signal fixture note](../tests/fixtures/design_lint/mapped-named-signal-native/README.md).

Select the focused synthetic, CLI/MCP, and exact-native cases with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_signal_peer_context.py \
  tests/test_connector_mapped_interface_signal_unassigned.py \
  tests/test_design_lint_mcp_parity_mapped_interface_signal.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_domains.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_signal_unassigned")'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_signal_peer_context_native.py \
  tests/test_connector_mapped_named_signal_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.mapped_interface_signal_unassigned")'
```

## Review an unassigned mapped shield contact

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
source-matched interface map marks a fitted contact as `signal`, while its
only native schematic assignment has a recognized supply-like or return-like
label such as `+5V`, `VBUS`, `GND`, `0V`, or `RET`. The native pin function may
be generic, missing, or named; the source-matched map supplies the interface
role. This localizes a map/assignment combination for review; it does not
decide that the pin is misclassified. Intentional signal straps can be valid.

The check excludes DNP connectors, multiply assigned contacts, stale or
incomplete maps, missing catalog digests, and unrecognized labels. Recognized
protocol aliases may also receive protocol-specific prompts. A net label is a
review clue and does not prove voltage, electrical function, or required
connectivity. The rule does not prove PCB copper continuity or external
wiring. Project policy can keep it at `review`, set it to `block` or `off`, or
ignore a finding by exact fingerprint.

Synthetic fault/control cases cover both supply and return labels, ordinary
nets, other mapped roles, generic and named signal functions, DNP, stale and
incomplete evidence, policy, exact ignores, and input-order stability. The
existing generic native fault/control reuses the source-hashed tooling-owned
`ret-control` schematic. A separate named `PWM_SYNC` fixture assigns the
signal to `GND` as its fault and to an ordinary `PWM_SYNC` net as its control.
Both native lanes repeat exports with KiCad 10.0.0 and 10.0.5.

Run the focused synthetic slice with:

```sh
.venv/bin/python -I -m pytest tests/test_connector_mapped_interface_signal_on_named_rail.py \
  tests/test_design_lint_mcp_parity_mapped_interface_signal.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_interface_signal_on_named_rail")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_mapped_interface_signal_on_named_rail_native_fixture_lane.py \
  tests/test_connector_mapped_named_signal_rail_native.py \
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

## Review signal assignments across unlike reviewed connector peers

`connector.reviewed_peer_signal_assignment_split` compares generic signal
contacts on unlike connector symbols only when complete, current,
source-matched maps place them in the same reviewed `peer_assignment_group`
and give them the same nonempty interface signal and voltage domain. It prompts
when each connector contributes one assigned contact and the contacts span
different schematic nets. Repeated contacts within one connector and splits
between peers using the same native symbol remain with the existing connector
rules.

The prompt asks whether separate routes or isolation are intentional. A peer
group scopes the comparison; it does not require direct commoning. The check
does not infer external wiring, validate a map against a datasheet, or prove
PCB copper continuity. DNP contacts, named native functions, reasoned opens,
ambiguous assignments, stale or incomplete maps, missing group review, and
missing voltage domains are excluded. Project policy can promote the finding
to `block`, turn it `off`, or suppress an exact fingerprint.

The synthetic controls cover a common net, different mapped signals, different
voltage domains, separate groups, same-symbol peers, named functions, DNP,
non-signal roles, stale and incomplete evidence, policy, ignores, and mapping
order. The exact native fault/control pair uses a tooling-owned USB-like and
serial-like connector schematic; only the source-matched map changes between
same-signal fault and distinct-signal control. Both exports repeat on the
digest-pinned KiCad 10.0.0 and 10.0.5 images.
The native input is documented in the
[synthetic fixture README](../tests/fixtures/design_lint/reviewed-peer-signal-split/README.md).

Run the focused synthetic and CLI/MCP checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_signal_split.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_split.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.reviewed_peer_signal_assignment_split")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.reviewed_peer_signal_assignment_split")'
```

## Review a shared peer signal mapped to different voltage domains

`connector.reviewed_peer_signal_domain_shared_net` prompts when complete,
current, source-matched connector maps put generic or meaningfully named signal
contacts in one reviewed peer group, give them the same interface signal name,
declare different voltage-domain identifiers, and KiCad assigns them to one
exact net. Each participating connector must contribute exactly one
unambiguous fitted contact.

This is a review cue: domain identifiers do not reveal nominal voltages or
prove incompatibility, and the prompt does not declare that the contacts must
be isolated. Project policy can promote it to `block`, turn it `off`, or ignore
an exact fingerprint. The predicate excludes stale or incomplete maps,
non-signal roles, recognized power, return, and shield functions, DNP contacts,
reasoned opens, and ambiguous assignments. Named native function labels appear
in evidence to help reviewers identify the compared contacts. It does not
validate a map against a datasheet or prove PCB copper continuity.

The synthetic fault covers both generic and named connector signal functions.
Controls cover same-domain sharing, different signals or peer groups, separate
nets, power, return, shield, DNP, stale and incomplete maps, exact ignores, and
ordering stability. The exact native fixture is tooling-owned and repeated
with digest-pinned KiCad 10.0.0 and 10.0.5. See the
[synthetic fixture record](../tests/fixtures/design_lint/reviewed-peer-signal-domain-shared-net/README.md).

Run the focused synthetic and CLI/MCP checks with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_signal_domains.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_domains.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.reviewed_peer_signal_domain_shared_net")'
```

Run the exact-native lane with:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_signal_domains_native.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.reviewed_peer_signal_domain_shared_net")'
```

## Review distinct mapped peer signals sharing a net

`connector.reviewed_peer_distinct_signals_shared_net` prompts when two or more
current, source-matched connector maps in one authored peer group assign
different generic or meaningfully named signal contacts to the same exact
native net across separate connector references. The existing
`connector.mapped_signals_share_net` rule handles contacts on one connector.
Each contact must have one exact net, signal role, domain label, and complete
source-matched peer scope.

Different mapped signal names sharing a net are a review clue. Aliases,
loopback wiring, or another intentional cross-connection may be valid. The
check does not infer an electrical conflict, validate maps against datasheets,
or establish PCB continuity. Recognized power, return, and shield native
functions are excluded. Named native function labels appear in the evidence.
Policy can promote the cue to `block`, turn it `off`, or ignore an exact
fingerprint.

Synthetic tests cover generic and named signal contacts, same-signal peer
sharing, separate nets, separate peer groups, power, return, shield, DNP,
non-signal, stale and incomplete maps, policy overrides, and stable ordering.
The native lane reuses tooling-owned source-hashed schematics with named
contacts under two source-matched map interpretations and repeats exports on
digest-pinned KiCad 10.0.0 and 10.0.5. See the
[fixture record](../tests/fixtures/design_lint/reviewed-peer-signal-domain-shared-net/README.md).

Select its synthetic, CLI/MCP, and native regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_distinct_signals.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_domains.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.reviewed_peer_distinct_signals_shared_net")'
```

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_connector_reviewed_peer_distinct_signals_native.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and native_kicad and design_lint_rule(rule_id="connector.reviewed_peer_distinct_signals_shared_net")'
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
zone-only or unrouted. A single minimum applies across all copper layers for a
scope. This screen does not inspect zones or vias, establish track
connectivity, or calculate ampacity, temperature rise, pulse-current limits,
or electrical performance. It is not a replacement for native DRC or a
project-specific copper calculation.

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
midpoints and centerline lengths. Schema 16 extends access-probe aperture
observations to supported undrilled oval, rectangular, and rounded-rectangle
pads, recording their conservative centered circular-tip fit. Current
source-bound KiCad 10 geometry captures use schema 16. These additions retain
the earlier aperture and zone-contour evidence.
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

### Native track-width rules omitted from geometry review

`pcb.track_width_unmapped_native_rule` prompts when an exact per-net native
`track_width` rule targets a net absent from `pcb_track_width_map` while
`pcb.minimum_track_width` is enabled. An explicit board-wide `"*"` map covers
all exact native net scopes. The prompt asks whether the net should be included
in geometry review; it does not judge the native rule or derive a width from
current. Wildcard, combined, and variable-backed conditions are skipped. The
rule defaults to REVIEW when applicable and can be disabled independently.

Run its focused synthetic, CLI/MCP, selector, and architecture regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_track_width_unmapped_rules.py \
  tests/test_design_lint_mcp_parity_pcb_track_width_unmapped.py \
  tests/test_design_lint_architecture_pcb_track_width_unmapped.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.track_width_unmapped_native_rule")'
```

### Find power-pin nets missing track-width map coverage

`pcb.power_pin_net_track_width_map_coverage` is a default-off review prompt for
PCB and PCB-only projects. It uses the source-bound native schematic netlist
to find exact nets with uniquely assigned, fitted footprint pins whose native
electrical type is `power_in` or `power_out`. It prompts when such a net is
absent from `pcb_track_width_map`; an exact entry covers that net and a
single `"*"` entry covers all nets. A missing map leaves each eligible net
uncovered.

This is a map-coverage heuristic inspired by the cohort's documented power
rail width screens. It does not claim that every native power-type net needs
a width requirement. Native pin type and footprint presence are only review
cues; off-board loads, anticipated current, stackup, copper temperature,
zones, vias, routed connectivity, ampacity, and a suitable width remain
outside the predicate. Keep it off unless the project opts into reviewing
the observed candidate power nets, and author widths only from an
independently reviewed project requirement.

```json
{
  "rule_id": "pcb.power_pin_net_track_width_map_coverage",
  "mode": "review",
  "reason": "Review native power-pin nets for width-map coverage"
}
```

The synthetic source-bound netlist control covers the exact `INPUT` and
`RETURN` pin nets, partial and complete map scopes, whole-board scope, DNP,
footprint, inventory, assignment, ambiguous metadata, project-kind, policy,
ignore, and stable-order boundaries. A repeated native schematic netlist
export checks the observed `power_in` types on digest-pinned KiCad 10.0.0 and
10.0.5. Neither fixture claims a routed copper deficiency.

Run the focused slice with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_power_pin_track_width_map_coverage.py \
  tests/test_design_lint_mcp_parity_pcb_power_pin_track_width_map.py \
  tests/test_design_lint_architecture_pcb.py \
  -m 'design_lint and pcb_lint and power_lint and (design_lint_rule(rule_id="pcb.power_pin_net_track_width_map_coverage") or architecture)'
```

Run its exact-native lane with:

```sh
KICAD_RUN_NATIVE_POWER_PIN_WIDTH_MAP_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_pcb_power_pin_track_width_map_coverage_native.py \
  -m 'design_lint and pcb_lint and power_lint and native_kicad and design_lint_rule(rule_id="pcb.power_pin_net_track_width_map_coverage")'
```

### Find named supply nets missing track-width map coverage

`pcb.named_supply_net_track_width_map_coverage` is a separate default-off
prompt for PCB and PCB-only projects. It looks for exact net-name leaves that
the shared bounded rail classifier recognizes as supply-like, including a
hierarchical net whose final segment is a recognized rail label. This catches
coverage candidates such as a passive connector's `+5V` net even when the
native netlist contains no `power_in` or `power_out` pin type.

Enable it only when the project wants to review named-supply width scope:

```json
{
  "rule_id": "pcb.named_supply_net_track_width_map_coverage",
  "mode": "review",
  "reason": "Review exact named supply nets for width-map coverage"
}
```

An exact `pcb_track_width_map` entry covers that net; a board-wide `"*"`
entry covers all candidates. The prompt does not infer voltage, load current,
stackup, ampacity, a required width, routed copper, or physical connectivity.
Compound names such as `VBUS_SENSE`, `VMOT_EN`, and `5V_REF`, return labels,
ambiguous case-folded net names, and names without assigned pins stay quiet.

Run its focused host, CLI/MCP, and architecture slice with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_named_supply_track_width_map_coverage.py \
  tests/test_design_lint_mcp_parity_pcb_named_supply_width_map.py \
  tests/test_design_lint_architecture_pcb.py \
  -m 'design_lint and pcb_lint and (design_lint_rule(rule_id="pcb.named_supply_net_track_width_map_coverage") or architecture)'
```

Run exact native netlist exports on the pinned KiCad 10.0.0 and 10.0.5 Docker
images with:

```sh
KICAD_RUN_NATIVE_NAMED_SUPPLY_WIDTH_MAP_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_pcb_named_supply_track_width_map_coverage_native.py \
  -m 'design_lint and pcb_lint and power_lint and native_kicad and design_lint_rule(rule_id="pcb.named_supply_net_track_width_map_coverage")'
```

### Find named return nets missing track-width map coverage

`pcb.named_return_net_track_width_map_coverage` is a separate default-off
prompt for PCB and PCB-only projects. It looks for exact net-name leaves that
the shared bounded rail classifier recognizes as return-like, including a
hierarchical net whose final segment is a recognized return label. This can
identify named connector returns that have no native `power_in` or
`power_out` pin-type cue.

Enable it only when the project wants to review named-return width scope:

```json
{
  "rule_id": "pcb.named_return_net_track_width_map_coverage",
  "mode": "review",
  "reason": "Review exact named return nets for width-map coverage"
}
```

An exact `pcb_track_width_map` entry covers that net; a board-wide `"*"`
entry covers all candidates. The prompt does not determine whether return nets
should be connected to each other, whether they should share a ground domain,
or whether the board has electrical continuity. It also does not infer
current, a required width, routed copper, or physical connectivity. Ambiguous
bare `COM` labels, names without a recognized return token, case-fold-ambiguous names, and
nets without assigned pins stay quiet.

Run its focused host, CLI/MCP, and architecture slice with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_named_return_track_width_map_coverage.py \
  tests/test_design_lint_mcp_parity_pcb_named_supply_width_map.py \
  tests/test_design_lint_architecture_pcb.py \
  -m 'design_lint and pcb_lint and (design_lint_rule(rule_id="pcb.named_return_net_track_width_map_coverage") or architecture)'
```

The exact-native test reuses the tooling-owned passive connector schematic and
checks repeated KiCad 10.0.0 and 10.0.5 netlist exports inside the pinned Docker
images. Run it with:

```sh
KICAD_RUN_NATIVE_NAMED_RETURN_WIDTH_MAP_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_pcb_named_supply_track_width_map_coverage_native.py \
  -m 'design_lint and pcb_lint and power_lint and native_kicad and design_lint_rule(rule_id="pcb.named_return_net_track_width_map_coverage")'
```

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
          "review_excluded_short_tracks": true,
          "minimum_alternate_reference_length_um": 1500,
          "review_unanchored_islands": true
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

`minimum_alternate_reference_length_um` is optional. When present, the separate
`pcb.alternate_reference_plane_run` rule groups exact centerline coverage by
alternate filled-zone net and immediately adjacent copper layer. It sums each
mapped straight segment's length multiplied by its covered fraction and asks
for review when that total reaches the project-authored minimum. The total can
include separated intervals or multiple track items; it does not prove one
continuous run. This heuristic defaults to `review`, and projects can turn it
off or ignore an exact finding. Alternate planes and reference transitions may
be intentional, so the rule does not label them as defects or join their nets.
Current native measurements also retain each contiguous alternate-net interval
along its track and report the exact interval endpoint coordinates in
nanometres. Disjoint spans remain separate in the evidence. Older stored
coverage reports without endpoints or interval data keep their aggregate
finding, with the coordinate list empty.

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

`review_unanchored_islands` is an independent, opt-in review switch. When it is `true`, the separate
`pcb.reference_plane_unanchored_island` rule reports a filled island of the mapped reference net on
an immediately adjacent copper layer when the native snapshot finds no direct pad anchor and
includes its contour. A project can leave this switch unset for quiet behavior. This is a candidate
for inspection: tracks or vias may still connect an island, so the finding does not establish
electrical isolation, a missing ground bond, or a design defect. Review the source-bound geometry
and connectivity before changing the board. The synthetic fault/control boards and DRC comparison
are described in the
[fixture README](../tests/fixtures/design_lint/pcb-reference-zone-island/README.md).

Run the focused synthetic check with:

```sh
.venv/bin/python -I -m pytest tests/test_pcb_alternate_reference_plane_run.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.alternate_reference_plane_run")'
```

Select the unanchored-island rule with its synthetic and CLI/MCP regressions:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_reference_plane_unanchored_island.py \
  tests/test_design_lint_mcp_parity_pcb_reference_plane_island.py \
  -m 'design_lint and pcb_lint and return_path_lint and design_lint_rule(rule_id="pcb.reference_plane_unanchored_island")'
```

Run the exact-native fault/control lane on KiCad 10.0.0 and 10.0.5 with:

```sh
KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_reference_plane_native_fixture_lane.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.alternate_reference_plane_run")'
```

The exact source and boundaries of the tooling-owned native board are in the
[alternate-net fixture notes](../kicad_tooling/hwrepo/fixtures/pcb-reference-alternate-net-README.md).

## Find switching regulators missing loop-map coverage

`pcb.switching_regulator_loop_map_coverage` is a default-off review prompt for
PCB and PCB-only projects. It recognizes fitted components with a nonempty
footprint, an exact `Regulator_Switching` native symbol-library identity, a
complete native pin inventory and function/type metadata, and one unambiguous
net assignment for each exact `SW`, `SW1`…`SWn`, `LX`…`LXn`, or `PH`…`PHn`
pin function. It asks for review if any recognized pad is absent from all
`pcb_switching_loop_map.requirements[*].loop_pads` entries. A missing map leaves
all recognized pads uncovered.

The rule does not infer converter topology, a required return net or copper
path, loop geometry, an area limit, or a defect. It remains quiet for DNP parts,
incomplete metadata, open or multiply assigned switch-node pins, unsupported
symbol libraries or function aliases, and non-PCB project kinds. Enable it
through the normal per-project rule policy:

```json
{
  "rule_id": "pcb.switching_regulator_loop_map_coverage",
  "mode": "review",
  "reason": "Review every fitted switching converter's loop-map coverage"
}
```

The synthetic native fixture checks exported pin identities on digest-pinned
KiCad 10.0.0 and 10.0.5. Its source hash and synthetic-only scope are recorded
in the [fixture notes](../tests/fixtures/design_lint/switching-regulator-loop-map-native/README.md).
Run the focused suite with:

```sh
KICAD_RUN_NATIVE_SWITCHING_REGULATOR_LOOP_MAP_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_pcb_switching_regulator_loop_map_coverage.py \
  tests/test_design_lint_mcp_parity_switching_regulator_loop_map.py \
  tests/test_pcb_switching_regulator_loop_map_coverage_native.py \
  -m 'design_lint and pcb_lint and power_lint'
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

## Review differential pairs missing reference-plane map scope

When a PCB project already names a differential pair in
`pcb_differential_pair_rule_map`, `pcb.differential_pair_reference_plane_scope_missing`
asks whether each member also needs an independently authored entry in
`pcb_reference_plane_map`. It reports the exact omitted net or nets. A complete
map covering both pair nets is quiet.

This is a map-coverage heuristic, not a connectivity or return-path check. It
does not require a common ground or reference net, identify which layers should
be reviewed, choose thresholds, or infer that a reference-plane screen applies
to every pair. The pair map and plane map declare different engineering
decisions. The prompt defaults to `review` and can be disabled or exactly
ignored after review. It compares project maps and does not claim native PCB
geometry evidence.

## Review skew-bounded pairs without route-skew bundles

When `pcb_differential_pair_rule_map` gives an exact pair a skew bound, the
local routed-skew analyzer can measure it only when `pcb_signal_path_rule_map`
also contains exact paths for both nets in a bundle with an authored skew
bound. `pcb.differential_pair_route_skew_scope_missing` asks whether that
route-level review is needed when no such bundle exists. A map with both exact
paths and a qualifying bundle is quiet; separate path entries without a common
bundle remain a review prompt.

The check compares project maps only. It does not infer endpoint pads, require
the local geometry analyzer, choose or reconcile skew thresholds, assert that
the pair is routed, or claim a signal-integrity defect. Native DRC may already
be the project's complete skew check. The default mode is `review`, with the
standard project override and exact-ignore policy.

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

When the map is present and pair-rule coverage is enabled,
`pcb.differential_pair_unmapped_native_rule` also reviews supported native pair
constraints whose exact literal `A.inDiffPair('<selector>')` selector is absent
from the map. Repeated native rules are grouped by selector, with their names,
constraints, bounds, conditions, severities, source hash, and bound DRC receipt
shown as evidence. Wildcard, variable-backed, compound, malformed, and
unsupported-constraint rules are skipped. The finding asks whether the omitted
scope needs an independently reviewed map entry; it does not infer net identity,
pair intent, limits, layer scope, or board geometry. The rule defaults to
`review` and can be set to `block`, `off`, or an exact fingerprint ignore.
Disabling either this rule or `pcb.differential_pair_rule_coverage` avoids the
source read. The rule audits authored source coverage only; native DRC and
engineering review remain responsible for rule execution and interface limits.

Select this check with:

```sh
python -I -m pytest \
  tests/test_pcb_differential_pair_unmapped.py \
  tests/test_design_lint_mcp_parity_pcb_pairs.py \
  tests/test_design_lint_architecture_pcb_differential_pair_unmapped.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.differential_pair_unmapped_native_rule")'
```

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

## Review custom DRC layer references

`pcb.custom_drc_layer_reference` asks for review when a source-bound KiCad 10
`.kicad_dru` rule uses a known display alias, an unrecognized layer name, or a
recognized layer absent from the exact saved board layer inventory. It checks
direct `(layer "...")` clauses and literal layer names in supported
`A.Layer == "..."` and `A.existsOnLayer("...")` conditions. Evidence includes
the exact rule and board hashes, rule name and ordinal, referenced layers,
issue kind, and configured KiCad version. The default is `review`; project
policy can choose `block`, `off`, or an exact-fingerprint ignore.

The rule recommends stable file-format names such as `F.SilkS`; it does not
claim that a display alias always fails. In the tested default setup,
`F.Silkscreen` still loaded. A recognized inner copper layer absent from this
board may be intended for another stackup or variant. An unrecognized
`F.Unknown` layer suppressed the appended terminal-sentinel rule on the pinned
KiCad 10.0.8 synthetic probe while DRC returned code 5 for unrelated board
findings. This one result does not establish the same behavior for every
version or setup. Files containing `${...}` are deferred to the separate
text-variable review, and wildcard references are skipped. The finding does
not evaluate rule applicability, verify copper, or establish electrical or
manufacturing approval.

Tooling-owned fixtures cover direct and condition references, board-specific
display aliases, unknown and stackup-absent names, canonical controls, exact
source binding, policy, fingerprints, CLI/MCP parity, and repeated pinned
native fault/control probes. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-layer-reference/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_layer_reference.py \
  tests/test_design_lint_mcp_parity_pcb_dru_layer_reference.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_layer_reference")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_layer_reference_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_layer_reference")'
```

## Review contradictory custom DRC constraint bounds

`pcb.custom_drc_contradictory_constraint_bounds` asks for review when a
source-bound KiCad 10 `.kicad_dru` constraint has explicit positive minimum
and maximum values with the minimum greater than the maximum. The finding
retains the exact source hash, configured KiCad version, rule and constraint
names, and both values in nanometers. Its default is `review`; project policy
can choose `block`, `off`, or an exact-fingerprint ignore.

A project may intentionally use an impossible interval to prohibit every
matching object, so the finding does not decide whether the rule is intended.
In the pinned KiCad 10.0.8 synthetic probe, a `track_width` rule with minimum
0.3 mm and maximum 0.1 mm was accepted and reported two width violations on
0.2 mm tracks, describing the 0.1 mm maximum as the minimum. Ordered and equal
bound controls produced no width findings. This result is limited to that
constraint, geometry, version, and image. The check does not evaluate rule
conditions, prove board applicability, or establish a design defect. Rules
with unresolved text variables, repeated or malformed bounds, or unsupported
expressions are left to existing source diagnostics.

Tooling-owned fixtures cover contradictory, ordered, equal, one-sided,
repeated, and variable-bound cases, source freshness, review policy,
CLI/MCP parity, and repeated pinned native DRC results. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-contradictory-bounds/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_contradictory_bounds.py \
  tests/test_design_lint_mcp_parity_pcb_dru_contradictory_bounds.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_contradictory_constraint_bounds")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_contradictory_bounds_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_contradictory_constraint_bounds")'
```

## Review malformed custom DRC constraint bounds

`pcb.custom_drc_malformed_constraint_bounds` asks for review when a recognized
constraint in a source-bound KiCad 10 version-1 `.kicad_dru` has a bound that
the shared parser cannot verify. Cases include repeated `min` or `max`
clauses, invalid length literals, unsupported bound expressions, and a
constraint with no explicit bound. The finding preserves the exact source
hash, configured KiCad version, rule name and ordinal, constraint name, and
parser diagnostic. It defaults to `review`; policy can choose `block`, `off`,
or an exact-fingerprint ignore.

This is a parser-coverage prompt, not a claim that KiCad rejects or ignores the
rule, that the declaration was unintended, or that the board is defective.
Layer-only parser issues and unresolved `${...}` substitutions are excluded;
the latter remain with the text-variable review. The pinned KiCad 10.0.8 probe
completed DRC with both a repeated-minimum source and a valid-range control,
and their synthetic-board reports were identical (two unrelated
`track_dangling` warnings). It does not establish how KiCad interprets
duplicate bounds or whether those constraints matched the board. Other
malformed forms and configurations remain unmeasured. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-malformed-bounds/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_malformed_bounds.py \
  tests/test_design_lint_mcp_parity_pcb_dru_malformed_bounds.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_malformed_constraint_bounds")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_malformed_bounds_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_malformed_constraint_bounds")'
```

## Review malformed custom DRC condition clauses

`pcb.custom_drc_malformed_condition_clause` asks for review when a named, source-bound KiCad 10
version-1 rule has exactly one direct `(condition ...)` clause whose arguments are not exactly one
expression value. KiCad documents the condition as optional and specifies an expression when it is
present in the [KiCad 10 PCB Editor reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html).
The rule preserves the exact `.kicad_dru` hash, configured KiCad version, rule name and ordinal, and
parser's shape issue. It defaults to `review`; project policy can choose `block`, `off`, or an
exact-fingerprint ignore.

No condition clause is valid and means unconditional. Multiple direct
condition clauses are outside this predicate. An empty quoted value is one
expression value; it compiled and produced the authored findings in the
measured native fixture. Files containing `${...}` are left to
the existing text-variable review. This check does not parse or evaluate the
condition language, establish rule applicability, or claim a board defect.

On the digest-pinned KiCad 10.0.8 image, a missing expression and extra direct
condition atom each prevented the terminal sentinel and suppressed the authored
track-width findings on the synthetic two-track board. Single, repeated-
identical, and empty-quoted condition controls compiled and reported the
authored width findings. These observations apply only to the tested source
forms, fixture, and image. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-malformed-conditions/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_malformed_conditions.py \
  tests/test_design_lint_mcp_parity_pcb_dru_malformed_condition.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_malformed_condition_clause")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_malformed_conditions_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_malformed_condition_clause")'
```

## Review unknown custom DRC constraint types

`pcb.custom_drc_unknown_constraint_type` asks for review when a named, source-bound KiCad 10.0.x
version-1 `.kicad_dru` rule uses a direct constraint type outside the KiCad 10.0 vocabulary. The
recognized names follow the
[KiCad 10 PCB Editor constraint reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#custom-rule-syntax),
including accepted legacy aliases. The finding records the exact source hash, configured version,
rule identity, direct constraint ordinal, and token. The registry is limited to KiCad 10.0.x; newer
minor versions require a separately audited vocabulary.

On the digest-pinned KiCad 10.0.8 image, `(constraint track_wdith ...)` completed DRC but produced
only two unrelated `track_dangling` warnings on the synthetic two-track board. The correctly spelled
`track_width` control produced those warnings and two authored `track_width` errors. This result is
limited to that typo, source, board, and native image. The same probe confirms that the legacy
`mechanical_clearance` alias produces the same clearance violation type as canonical
`physical_clearance` for the synthetic tracks. The lint does not validate constraint arguments,
evaluate conditions, prove applicability, or claim a board defect. It defaults to `review`; project
policy can promote, disable, or exactly ignore the finding. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-unknown-constraint/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_unknown_constraint.py \
  tests/test_design_lint_mcp_parity_pcb_dru_unknown_constraint.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_unknown_constraint_type")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_unknown_constraint_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_unknown_constraint_type")'
```

## Review unknown custom DRC disallow object types

`pcb.custom_drc_unknown_disallowed_object_type` asks for review when a
source-bound KiCad 10.0.x version-1 custom-rule file contains a literal object
type outside the documented `disallow` vocabulary. The registry includes
`track`, the via variants, `pad`, `zone`, `text`, `graphic`, `hole`, and
`footprint`; the finding records the source hash, configured version, rule and
constraint ordinals, operand ordinal, and exact token. The scope is release
specific; newer minor versions remain unclassified until their vocabulary is
audited.

The lint reports a possible ineffective rule and defaults to `review`. It does
not evaluate the rule condition, prove that a matching object exists, inspect
other constraint arguments, or establish a board defect. Files containing
text-variable substitutions remain with the existing substitution review.
In the repeated digest-pinned KiCad 10.0.8 Docker test, `trak` completed DRC
with only two unrelated `track_dangling` warnings; the `track` control added
two `items_not_allowed` errors for the authored rule. This evidence is limited
to the synthetic board, the two rule files, and that exact image.
See the [fixture note](../tests/fixtures/design_lint/pcb-dru-unknown-disallow-object/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_unknown_disallow_object.py \
  tests/test_design_lint_mcp_parity_pcb_dru_unknown_disallow_object.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_unknown_disallowed_object_type")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_unknown_disallow_object_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_unknown_disallowed_object_type")'
```

## Review empty custom DRC disallow clauses

`pcb.custom_drc_empty_disallow_clause` asks for review when a source-bound
KiCad 10.0.x version-1 rule contains a direct `(constraint disallow)` with no
object types. The KiCad reference specifies one or more object types, and a
digest-pinned KiCad 10.0.8 Docker probe showed that the empty form completed
DRC without `items_not_allowed` findings, while one-object and multi-object
controls reported the synthetic tracks. The evidence records the source hash,
configured version, rule ordinal, and constraint ordinal.

The finding defaults to `review`. It does not interpret rule conditions,
establish applicability, or prove a board defect. KiCad versions outside
10.0.x and files with `${...}` text-variable substitutions remain out of
scope. See the [fixture note](../tests/fixtures/design_lint/pcb-dru-empty-disallow/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_empty_disallow.py \
  tests/test_design_lint_mcp_parity_pcb_dru_empty_disallow.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_empty_disallow_clause")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_empty_disallow_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_empty_disallow_clause")'
```

## Review deprecated custom DRC condition functions

`pcb.custom_drc_deprecated_condition_function` asks for review when a named,
source-bound KiCad 10 `.kicad_dru` rule calls one of five functions that the
[KiCad 10 custom-rule reference](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
marks deprecated: `insideArea`, `insideCourtyard`,
`insideFrontCourtyard`, `insideBackCourtyard`, or `memberOf`. The finding
identifies the source hash, rule name and ordinal, function spelling,
documented replacement, and position in the condition. Project policy can
choose `block`, `off`, or an exact-fingerprint ignore.

This is a maintenance prompt. It does not claim the old form is rejected or
creates an electrical defect. Review whether KiCad's documented replacement
preserves the intended match before editing the rule. Conditions are not
evaluated, and files containing `${...}` are deferred to the existing
text-variable review. The pinned Docker test confirms only that the deprecated
and replacement syntax reach a terminal sentinel on KiCad 10.0.8.

Tooling-owned fixtures cover all five spellings, replacements, quoted strings,
comments, source binding, policy, fingerprints, CLI/MCP parity, and the
repeated native sentinel case. See the
[fixture note](../tests/fixtures/design_lint/pcb-dru-deprecated-condition-functions/README.md).

```sh
.venv/bin/python -I -m pytest tests/test_pcb_dru_deprecated_condition_functions.py \
  tests/test_design_lint_mcp_parity_pcb_dru_deprecated_condition_functions.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_deprecated_condition_function")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_dru_deprecated_condition_functions_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.custom_drc_deprecated_condition_function")'
```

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

KiCad treats `exclusion` as a distinct severity from `ignore`: excluded
violations remain available in the DRC results when the matching filter is
selected. The finding therefore asks whether excluding violations matching
that rule is intentional. It does not claim a matching violation exists, that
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
[kicad-10-board-setup]: https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html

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
source-hashed `.kicad_pro` sets one of thirteen documented Error-default DFM
checks to `warning`: `hole_clearance`, `hole_to_hole`, `track_width`,
`track_angle`, `track_segment_length`, `annular_width`, `drill_out_of_range`,
`microvia_drill_out_of_range`, `courtyards_overlap`, `malformed_courtyard`,
`invalid_outline`, `solder_mask_bridge`, or `track_on_post_machined_layer`.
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
source-hashed `.kicad_pro` sets one of the same thirteen documented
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

## Review unknown PCB DRC severity keys

`pcb.drc_unknown_severity_key` prompts when a PCB or PCB-only project's
source-hashed `.kicad_pro` contains a `board.design_settings.rule_severities`
key absent from KiCad 10.0.8's exact key catalog. The catalog contains 62
current DRC item keys and three recognized migration aliases. This rule is
enabled only for exactly KiCad 10.0.8; other patches remain out of scope until
their serialized keys and native loading behavior are checked.

KiCad 10.0.8 applies saved severities to recognized DRC keys and skips unknown
keys. The pinned native fixture shows that an unknown `track_dangling_typo`
does not suppress the `track_dangling` warning, while the recognized
`track_dangling=ignore` control does. The review does not guess an intended key,
claim a board defect, run DRC on project boards, or establish electrical or
manufacturing approval. Projects can use `review`, `block`, `off`, or an exact
fingerprint ignore. Synthetic settings are documented in
[`tests/fixtures/design_lint/pcb-drc-unknown-severity-key/`](../tests/fixtures/design_lint/pcb-drc-unknown-severity-key/README.md).

## Review duplicate PCB DRC severity keys

`pcb.drc_duplicate_severity_key` prompts when a source-hashed KiCad 10.0.8
`.kicad_pro` repeats a key in `board.design_settings.rule_severities`. It
preserves each canonical JSON value in source order so conflicting or repeated
identical entries are visible to review. The rule is enabled only for PCB and
PCB-only projects configured for exactly KiCad 10.0.8; other patches remain
out of scope.

A digest-pinned KiCad 10.0.8 regression measures order-sensitive application
for the known `track_dangling` key: duplicate `warning`, then `ignore`
suppresses its fixture findings; reversing the entries emits Warning results;
the unique `warning` control also emits Warning results. This observation is
specific to that key, fixture, and image. The rule does not infer which value
was intended, claim that every duplicate changes behavior, run DRC on project
boards, or establish a board defect or manufacturing readiness. Projects may
select `review`, `block`, `off`, or an exact-fingerprint ignore. Synthetic
settings are documented in
[`tests/fixtures/design_lint/pcb-drc-duplicate-severity-key/`](../tests/fixtures/design_lint/pcb-drc-duplicate-severity-key/README.md).

## Review duplicate top-level PCB board sections

`pcb.drc_duplicate_board_section` prompts when an exact KiCad 10.0.8
source-hashed `.kicad_pro` repeats the root-level `board` member. It preserves
each section's nested key/value pairs in source order and asks the project
owner to retain the intended section. The check is enabled for PCB and
PCB-only projects configured for exactly KiCad 10.0.8; other patches remain
out of scope.

A digest-pinned native fixture showed the last duplicate `board` section
controlling the `track_dangling` severity: a warning section followed by an
ignore section suppressed its fixture warnings, while the reversed order and
the unique-warning control emitted warnings. This evidence applies only to
that DRC key, fixture, and image. The rule does not choose an intended section,
generalize the result to other settings, run DRC on project boards, or establish
a board defect or manufacturing readiness. Projects may set `review`, `block`,
or `off`, or record an exact-fingerprint ignore. Synthetic settings are
documented in
[`tests/fixtures/design_lint/pcb-drc-duplicate-board-section/`](../tests/fixtures/design_lint/pcb-drc-duplicate-board-section/README.md).

## Review duplicate top-level PCB net settings sections

`pcb.drc_duplicate_net_settings_section` prompts when an exact KiCad 10.0.8
source-hashed `.kicad_pro` repeats the root-level `net_settings` member. It
retains each complete section in source order and asks the project owner to
keep the intended settings. It is enabled for PCB and PCB-only projects
configured for exactly KiCad 10.0.8; other patches remain out of scope.

A digest-pinned native fixture assigns two nets to one netclass and routes
tracks with 0.10 mm edge spacing. With a 0.05 mm class clearance last, DRC
reports no clearance violation; reversing the duplicate sections so the
0.20 mm clearance is last emits one. The unique 0.05 mm control also emits no
clearance violation. This establishes last-section behavior only for this
synthetic netclass clearance case and image. The rule does not choose an
intended section, run DRC on project boards, or establish a board defect or
manufacturing readiness. Projects may set `review`, `block`, or `off`, or
record an exact-fingerprint ignore. The synthetic files are documented in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review malformed PCB netclass inventories

`pcb.drc_malformed_netclass_inventory` prompts for exact KiCad 10.0.8
PCB/PCB-only projects when the unique `net_settings.classes` member is not an
array, an array item is not an object, or an object item has no usable `name`
member. A usable name is a nonempty JSON string. Evidence retains the source
hash, malformed location, problem kind, JSON type, and array index where
applicable. Valid named classes and an empty classes array remain quiet.
Repeated or ambiguous root settings and `classes` members are handled by
existing duplicate-setting reviews. Other repeated JSON keys remain strict
validation errors.

In the digest-pinned two-track fixture, an object in place of the classes array,
a `null` array item, a class object without `name`, each non-string JSON name,
and an empty name produce the same clearance result as explicit `Default`; the
valid `Narrow` control remains distinct. KiCad 10.0.8 initializes names from
the class `name` value and silently leaves these settings without the assigned
`Narrow` definition. See the [net-settings parser][kicad-netclass-name-parser]
and [class loading path][kicad-netclass-name-loader].
This source-bound review does not infer an intended class, validate other class
properties, inspect copper, or establish an electrical defect. Projects may
choose `review`, `block`, or `off`, or add an exact-fingerprint ignore. Fixture
hashes, native image, and focused pytest selectors are recorded in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review malformed PCB netclass numeric constraints

`pcb.drc_malformed_netclass_numeric_constraints` prompts for exact KiCad
10.0.8 PCB/PCB-only projects when a present `clearance`, `track_width`,
`via_diameter`, `via_drill`, `microvia_diameter`, `microvia_drill`,
`diff_pair_width`, `diff_pair_gap`, or `diff_pair_via_gap` value in a unique
`net_settings.classes` array is not a JSON number. Evidence retains the source
hash, class index and name, property, observed JSON type, and repeated-member
occurrence. Omitted properties and JSON numbers remain quiet. The predicate
does not validate numeric ranges or decide whether a value is appropriate.

KiCad 10.0.8's shared conversion helper reads these values only when they are
JSON numbers; other types leave the optional constraint unset. In the pinned
two-track fixture, malformed `Narrow.clearance` values (array, boolean, null,
object, string) produce the same clearance result as explicit `Default`, while
numeric `Narrow.clearance = 0.2` reports a clearance violation. This native
observation is limited to clearance, these fixtures, the board geometry, and
the pinned KiCad image. The other eight properties have deterministic
source-shape coverage; their native effects are not claimed. See the
[KiCad numeric conversion helper][kicad-netclass-numeric-conversion] and its
[netclass field call sites][kicad-netclass-numeric-fields].

The review reports malformed source types; it does not infer intended values,
establish an electrical defect, or prove a particular board's effective
constraints. Projects may choose `review`, `block`, or `off`, or add an exact-
fingerprint ignore. Synthetic files, hashes, native image, and focused pytest
selectors are recorded in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review conflicting PCB netclass definitions

`pcb.drc_conflicting_netclass_definitions` prompts when an exact KiCad 10.0.8
source-hashed `.kicad_pro` has conflicting values in repeated
`net_settings.classes` members, gives one class name different definitions
in the same list, repeats a class `clearance` value, or assigns one net to
different classes more than once in `netclass_assignments`. The review retains
the conflicting JSON values in source order and asks the project owner to
resolve the settings. It is enabled for PCB and PCB-only projects configured
for exactly KiCad 10.0.8; other patches remain out of scope.

Digest-pinned native DRC was run twice for each synthetic fault and control.
With the `Narrow` class's 0.05 mm clearance last, the fixture has no clearance
violation; with its 0.20 mm clearance last, DRC reports one. The same board has
no clearance violation when `N1` is assigned to `Narrow` last, and one when
the duplicate `N1` assignment to `Default` is last. These results cover the
listed duplicate forms, values, KiCad image, and geometry only. The check does
not choose an intended definition, infer an electrical defect, run DRC on
adopter boards, or establish manufacturing readiness. Projects may select
`review`, `block`, or `off`, or record an exact-fingerprint ignore. Synthetic
settings and measured results are documented in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review PCB nets assigned to undeclared netclasses

`pcb.drc_unresolved_netclass_assignment` prompts when an exact KiCad 10.0.8
source-hashed project assigns a net to a class name absent from its one complete
`net_settings.classes` list. It retains the exact net, requested class, and
declared class names. Class names are compared as written, including case. The
check requires a complete list with a `Default` class and skips ambiguous or
malformed class inventories and conflicting duplicate net assignments.

In the synthetic two-track fixture, assigning `N1` to an undeclared class or
the case-mismatched `narrow` produces the same clearance violation as an
explicit `Default` assignment; assigning it to the declared `Narrow` class
does not. Repeated digest-pinned DRC runs confirmed this only for the fixture's
values, geometry, and KiCad 10.0.8 image. The review asks the project owner to
check the assignment or class definition. It does not infer the intended class,
run DRC on adopter boards, or establish a board defect. Projects may select
`review`, `block`, or `off`, or record an exact-fingerprint ignore. The
synthetic sources and native boundary are documented in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review malformed PCB netclass assignment shapes

`pcb.drc_malformed_netclass_assignment` prompts for exact KiCad 10.0.8
PCB/PCB-only projects when the unique `net_settings.netclass_assignments` value
is not an object, or when a per-net assignment is neither a legacy string nor
an array of nonempty class-name strings. Evidence retains the settings source
hash, observed JSON type, exact net name when present, and invalid member
indexes and types. Empty legacy strings and empty arrays are quiet controls.
Repeated root settings or assignment maps and conflicting duplicate net keys
remain outside this check.

In the digest-pinned two-track fixture, an array containing a valid `Narrow`
name and `null`, a numeric per-net value, and an array in place of the
assignment map each produce the same clearance result as explicit `Default`.
The valid `Narrow` array control does not. This is a bounded KiCad 10.0.8
import observation; the review asks someone to inspect the saved setting. It
does not choose a class or infer an electrical defect. Projects may select
`review`, `block`, or `off`, or record an exact-fingerprint ignore. Fixture
hashes, native image, and focused pytest selectors are recorded in
[`tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/`](../tests/fixtures/design_lint/pcb-drc-duplicate-net-settings/README.md).

## Review invalid PCB DRC severity strings

`pcb.drc_invalid_severity_value` prompts when a source-hashed KiCad 10.0.8
project assigns a string other than `error`, `warning`, or `ignore` to a known
string-valued `board.design_settings.rule_severities` key. The exact catalog
covers the 62 current DRC keys and the string-valued `hole_near_hole`
migration alias. The two legacy boolean aliases remain outside this check.

KiCad 10.0.8 converts `warning` and `ignore` explicitly; every other string
becomes `error`. The digest-pinned native fault/control shows a misspelled
`track_dangling` value changes its emitted severity to Error while the exact
`warning` control remains Warning. This is a settings review, not a board
defect finding. It does not run DRC on project boards, establish check
applicability, inspect copper, or prove electrical or manufacturing readiness.
Only exact KiCad 10.0.8 is supported until each patch is audited. Synthetic
settings are in
[`tests/fixtures/design_lint/pcb-drc-invalid-severity-value/`](../tests/fixtures/design_lint/pcb-drc-invalid-severity-value/README.md).

## Review non-string PCB DRC severity values

`pcb.drc_nonstring_severity_value` prompts when a source-hashed KiCad 10.0.8
project assigns a non-string JSON value to a recognized string-valued
`board.design_settings.rule_severities` key. It covers the same 62 current DRC
keys and `hole_near_hole` migration alias. The two legacy boolean aliases are
excluded because KiCad migrates them as boolean settings.

A digest-pinned KiCad 10.0.8 probe tested boolean, number, null, array, and
object values for `track_dangling`; all left the fixture's native Warning
severity unchanged. The retained regression repeats a boolean fault and exact
`warning` control. This is a saved-settings review, not a board-defect finding;
it does not infer whether the built-in default is appropriate, run DRC on
project boards, or establish electrical or manufacturing readiness. Only exact
KiCad 10.0.8 is supported. Synthetic settings are in
[`tests/fixtures/design_lint/pcb-drc-nonstring-severity-value/`](../tests/fixtures/design_lint/pcb-drc-nonstring-severity-value/README.md).

## Review persisted schematic ERC exclusions

`schematic.erc_exclusion_present` prompts when a source-hashed KiCad 10.0.x
project `.kicad_pro` file contains a saved per-violation ERC exclusion. The
finding includes the ERC error type, stable marker hash, any saved comment, the
project file hash, and the exact configured KiCad patch version. The check
reads KiCad 10.0 ERC settings schema 0 and accepts serialized marker strings
or `[marker, comment]` pairs. It requires the serializer's eight fields and
integer internal-unit coordinates. KiCad 10.0.0 and 10.0.5 store these under
`erc.erc_exclusions`; `SCH_MARKER::SerializeToString` defines the marker text.
KiCad's CLI can list excluded ERC violations with `--severity-exclusions`
([KiCad 10 CLI reference][kicad-10-erc-cli]). The tagged source documents the
[settings schema][kicad-10-erc-settings-source] and
[marker serialization][kicad-10-erc-marker-source].

This is a review prompt for an exception, not proof that an ERC violation still
exists or that the exception is wrong. The rule does not resolve a saved marker
against the current schematic or infer connectivity. A saved comment is
evidence, not approval. Project policy can select `review`, `block`, `off`, or
an exact-fingerprint ignore. Tooling-owned synthetic settings are in
[`tests/fixtures/design_lint/schematic-erc-exclusions/`](../tests/fixtures/design_lint/schematic-erc-exclusions/).

[kicad-10-erc-cli]: https://docs.kicad.org/10.0/en/cli/cli.html
[kicad-10-erc-settings-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/eeschema/erc/erc_settings.cpp
[kicad-10-erc-marker-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/eeschema/sch_marker.cpp

## Review globally ignored schematic ERC rules

`schematic.erc_rule_ignored` prompts for each audited exact KiCad 10.0 project setting
under `erc.rule_severities` that sets a rule to `ignore`, except the four rules
KiCad itself documents with Ignore defaults: `footprint_filter`,
`four_way_junction`, `simulation_model_issue`, and `single_global_label`. The
finding names the exact rule key, hashes the `.kicad_pro` source, and records
the configured KiCad patch version. The check supports exactly 10.0.0, 10.0.1,
10.0.2, 10.0.4, 10.0.5, 10.0.6, 10.0.7, and 10.0.8. KiCad 10.0 uses ERC
settings schema 0. Its patch-tagged settings sources define the severity map
and show the four Ignore defaults for [10.0.0][kicad-erc-settings-100],
[10.0.1][kicad-erc-settings-101], [10.0.2][kicad-erc-settings-102],
[10.0.4][kicad-erc-settings-104], [10.0.5][kicad-erc-settings-105],
[10.0.6][kicad-erc-settings-106], [10.0.7][kicad-erc-settings-107], and
[10.0.8][kicad-erc-settings-108]. The native fixture confirms that
`pin_not_connected` disappears from the standard ERC report when set to Ignore
and returns as an error when set back to Error on every supported pinned image.
KiCad 10.0.3 and other unaudited patches are left to
`schematic.erc_catalog_unverified` when explicit severity overrides exist.

This is a review prompt, not a defect claim. It does not run ERC, identify which
objects are affected, infer which connector pins should share ground, or prove
schematic or PCB connectivity. The rule is configurable as `review`, `block`,
or `off`, and supports exact-fingerprint ignores. Synthetic settings are in
[`tests/fixtures/design_lint/schematic-erc-global-severity/`](../tests/fixtures/design_lint/schematic-erc-global-severity/README.md).

[kicad-erc-settings-100]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.0/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-101]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.1/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-102]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.2/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-104]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.4/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-105]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.5/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-106]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.6/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-107]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.7/eeschema/erc/erc_settings.cpp
[kicad-erc-settings-108]: https://gitlab.com/kicad/code/kicad/-/raw/10.0.8/eeschema/erc/erc_settings.cpp

## Review Error-default schematic ERC checks set to Warning

`schematic.erc_error_downgraded` prompts for each explicitly configured KiCad
10.0 ERC rule in the tooling's documented Error-default key set when its saved
severity is `warning`. The finding identifies the exact rule key, source hash,
and configured KiCad patch version. The audited versions are exactly 10.0.0,
10.0.1, 10.0.2, 10.0.4, 10.0.5, 10.0.6, 10.0.7, and 10.0.8. The
Error-default sets match across those releases, and native fault/control
fixtures run on each digest-pinned image. Other patches remain unsupported
until their source and native behavior are verified;
`schematic.erc_catalog_unverified` reports explicit overrides on those patches
for review. Patch-specific source audits include the [10.0.0 settings
loader][kicad-10.0.0-erc-settings-source], 10.0.1, 10.0.2, and 10.0.4
[settings loaders][kicad-10.0.1-erc-settings-source], [10.0.5 ERC item
definitions][kicad-10.0.5-erc-item-source], and 10.0.6 through 10.0.8 settings
and item definitions.
Default Warning and Ignore checks are valid controls. Native fixtures show
`pin_not_connected` as a Warning after the override and as an Error in the
control on every audited image.

This is a review prompt about a severity-policy change, not proof that a
violation exists or that the override is wrong. It does not run ERC, identify
affected schematic objects, infer connector power or ground intent, or prove
PCB connectivity. Project policy can set it to `review`, `block`, or `off`, or
ignore an exact fingerprint. Tooling-owned settings fixtures are in
[`tests/fixtures/design_lint/schematic-erc-warning-downgrade/`](../tests/fixtures/design_lint/schematic-erc-warning-downgrade/README.md).

[kicad-10.0.0-erc-settings-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/eeschema/erc/erc_settings.cpp
[kicad-10.0.5-erc-item-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/eeschema/erc/erc_item.cpp
[kicad-10.0.1-erc-item-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.1/eeschema/erc/erc_item.cpp
[kicad-10.0.1-erc-settings-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.1/eeschema/erc/erc_settings.cpp
[kicad-10.0.2-erc-item-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.2/eeschema/erc/erc_item.cpp
[kicad-10.0.2-erc-settings-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.2/eeschema/erc/erc_settings.cpp
[kicad-10.0.4-erc-item-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.4/eeschema/erc/erc_item.cpp
[kicad-10.0.4-erc-settings-source]: https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.4/eeschema/erc/erc_settings.cpp

## Review unknown schematic ERC severity keys

`schematic.erc_unknown_rule_key` prompts for each saved
`erc.rule_severities` key missing from the audited KiCad 10.0.0, 10.0.1,
10.0.2, 10.0.4, 10.0.5, 10.0.6, 10.0.7, or 10.0.8 catalog. The finding names
the exact key, saved severity, project source hash, and configured patch
version. KiCad's tagged
settings loaders walk the registered items in each matching release and apply
a saved severity only when its key matches a registered item. An unknown entry
can therefore be ignored by ERC. The catalog has 46 keys in 10.0.0, 10.0.1,
10.0.2, 10.0.4, 10.0.5, and 10.0.6; 10.0.7 and 10.0.8 add the
warning-default key `same_local_global_power` for 47 keys. Exact native
fault/control runs use all eight supported pinned releases.

This is a review prompt for a possible typo, stale setting, or patch-version
mismatch. It does not guess a replacement key, claim an electrical defect, or
run ERC for the project. KiCad 10.0.3 and patches outside the explicit catalog
stay out of scope until exact native behavior is verified.
The [official image list][kicad-docker-versions] has no digest-pinned 10.0.3
image. KiCad 10.0.7 adds `same_local_global_power`; exact release sources show
why a 10.0-wide key whitelist would be unsafe. Tagged settings loaders and item
definitions for 10.0.1 ([settings][kicad-10.0.1-erc-settings-source],
[items][kicad-10.0.1-erc-item-source]), 10.0.2
([settings][kicad-10.0.2-erc-settings-source],
[items][kicad-10.0.2-erc-item-source]), and 10.0.4
([settings][kicad-10.0.4-erc-settings-source],
[items][kicad-10.0.4-erc-item-source]) match the 46-key catalog at source level,
and exact native fault/control fixtures now pass on their digest-pinned images.
The 10.0.6 ([settings][kicad-10.0.6-erc-settings-source],
[items][kicad-10.0.6-erc-item-source]), 10.0.7
([settings][kicad-10.0.7-erc-settings-source],
[items][kicad-10.0.7-erc-item-source]), and 10.0.8
([settings][kicad-10.0.8-erc-settings-source],
[items][kicad-10.0.8-erc-item-source]) show the exact patch boundaries.
Project policy can select `review`, `block`, or `off`, or ignore an exact
fingerprint. The synthetic setting is in
[`tests/fixtures/design_lint/schematic-erc-global-severity/`](../tests/fixtures/design_lint/schematic-erc-global-severity/README.md).

Select the unit and CLI/MCP parity regressions with
`tests/test_schematic_erc_unknown_rule_key.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_unknown_rule_key.py` using
`design_lint and schematic_lint and design_lint_rule(rule_id="schematic.erc_unknown_rule_key")`.
The exact native regression is in
`tests/test_schematic_erc_global_severity_native_fixture_lane.py` and runs with
`KICAD_RUN_NATIVE_SCHEMATIC_ERC_GLOBAL_SEVERITY_FIXTURES=1`.

[kicad-10.0.7-erc-item-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.7/eeschema/erc/erc_item.cpp
[kicad-10.0.6-erc-item-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.6/eeschema/erc/erc_item.cpp
[kicad-10.0.6-erc-settings-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.6/eeschema/erc/erc_settings.cpp
[kicad-10.0.7-erc-settings-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.7/eeschema/erc/erc_settings.cpp
[kicad-10.0.8-erc-item-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/eeschema/erc/erc_item.cpp
[kicad-10.0.8-erc-settings-source]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/eeschema/erc/erc_settings.cpp

## Review invalid schematic ERC severity strings

`schematic.erc_invalid_severity_value` prompts when an audited KiCad 10.0
project assigns a string outside `error`, `warning`, or `ignore` to a
recognized `erc.rule_severities` key. For example, `warnnig` is not the
canonical `warning` value. The finding is bound to the settings source hash,
exact configured version, key, and saved string. Unknown keys stay with
`schematic.erc_unknown_rule_key`; non-string values are outside this rule.

Exact digest-pinned native fault/control runs cover KiCad 10.0.0, 10.0.1,
10.0.2, 10.0.4, 10.0.5, 10.0.6, 10.0.7, and 10.0.8. On each image the
invalid string leaves the fixture's `pin_not_connected` finding at Error, and
the valid `warning` control lowers it to Warning. This asks for severity
review; it does not infer intended policy, assert an electrical defect, or run
ERC against the inspected project. KiCad 10.0.3 and unaudited versions remain
outside the exact catalog.

Select the synthetic and CLI/MCP parity regressions with
`tests/test_schematic_erc_invalid_severity_value.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_invalid_severity_value.py` using
`design_lint and schematic_lint and design_lint_rule(rule_id="schematic.erc_invalid_severity_value")`.
The exact native regression is in `tests/test_schematic_erc_global_severity_native_fixture_lane.py`
and runs with `KICAD_RUN_NATIVE_SCHEMATIC_ERC_GLOBAL_SEVERITY_FIXTURES=1`. See the tooling- owned
[synthetic settings](../tests/fixtures/design_lint/schematic-erc-invalid-severity/README.md) and
KiCad 10.0.8
[ERC settings loader](https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.8/eeschema/erc/erc_settings.cpp)
and
[severity conversion](https://github.com/KiCad/kicad-source-mirror/blob/10.0.8/common/widgets/ui_common.cpp).

## Review non-string schematic ERC severity values

`schematic.erc_nonstring_severity_value` prompts when a source-hashed,
schematic-capable KiCad 10.0.8 project stores a boolean, number, null, array,
or object in `erc.rule_severities`. It also reports non-string values on
unknown keys, so malformed setting types remain visible even when another
rule cannot interpret the key. String values, including invalid strings owned
by `schematic.erc_invalid_severity_value`, stay outside this predicate.

The digest-pinned KiCad 10.0.8 fixture repeats the five non-string values for
`pin_not_connected`, where the fixture's native ERC result remains Error; a
string `warning` control changes it to Warning. This establishes behavior for
that key only. The finding preserves the source hash, setting key, JSON type,
and canonical value, but does not infer the intended severity or establish an
electrical defect. Other KiCad patches remain outside the measured boundary.

Select the synthetic and CLI/MCP parity regressions with
`tests/test_schematic_erc_nonstring_severity_value.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_nonstring_severity_value.py`
using
`design_lint and schematic_lint and
design_lint_rule(rule_id="schematic.erc_nonstring_severity_value")`.
The exact native regression is in
`tests/test_schematic_erc_nonstring_severity_value_native.py` and runs with
`KICAD_RUN_NATIVE_SCHEMATIC_ERC_NONSTRING_SEVERITY_FIXTURES=1`. See the
tooling-owned
[synthetic settings](../tests/fixtures/design_lint/schematic-erc-nonstring-severity/README.md)
and KiCad 10.0.8
[ERC settings loader](https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.8/eeschema/erc/erc_settings.cpp).

## Review duplicate top-level schematic ERC sections

`schematic.erc_duplicate_section` prompts when a source-hashed KiCad 10.0.8
`.kicad_pro` repeats its root `erc` member. It preserves each complete section
in source order and asks the project owner to retain one intended section.
Only schematic-capable project kinds configured for exactly KiCad 10.0.8 are
in scope.

A digest-pinned native fixture measured last-section behavior for the
`pin_not_connected` setting: a warning section followed by an ignore section
suppressed its two fixture violations, while the reversed order emitted both
as warnings. Unique warning and ignore controls matched their settings. This
observation is limited to that key, schematic, and image. The rule does not
select an intended section, generalize native behavior to other settings or
patches, assert an electrical defect, or establish manufacturing readiness.
Projects may select `review`, `block`, `off`, or an exact-fingerprint ignore.

Run the source-bound and CLI/MCP parity regressions in
`tests/test_schematic_erc_duplicate_section.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_duplicate_section.py` with
`design_lint`, `schematic_lint`, and
`design_lint_rule(rule_id="schematic.erc_duplicate_section")`. The exact
native fixture is `tests/test_schematic_erc_duplicate_section_native.py` with
`KICAD_RUN_NATIVE_SCHEMATIC_ERC_DUPLICATE_SECTION_FIXTURES=1`. Tooling-owned
settings and their evidence boundary are documented in
[`tests/fixtures/design_lint/schematic-erc-duplicate-section/`](../tests/fixtures/design_lint/schematic-erc-duplicate-section/README.md).
[kicad-docker-versions]: https://github.com/KiCad/kicad-docker/pkgs/container/kicad/versions?filters%5Bversion_type%5D=tagged

## Review duplicate schematic ERC severity keys

`schematic.erc_duplicate_severity_key` prompts when the source-hashed
`erc.rule_severities` JSON object repeats a key in an exact KiCad 10.0.8
project. It retains every value in source order, including duplicates on
unknown keys. This makes the ambiguity visible before a normal JSON mapping
collapses repeated names to one value.

The digest-pinned native fixture measures the known `pin_not_connected` key:
`ignore` as the last repeated value suppresses its two fixture violations;
`warning` as the last value emits both as warnings. A unique `warning` control
also emits both warnings. That observation is limited to KiCad 10.0.8 and this
known key. It does not determine which duplicate was intended, claim behavior
for other keys or patches, infer an electrical defect, or replace project
review.

Select the synthetic and CLI/MCP parity regressions with
`tests/test_schematic_erc_duplicate_severity_key.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_duplicate_severity_key.py`
using the `design_lint` and `schematic_lint` markers plus
`design_lint_rule(rule_id="schematic.erc_duplicate_severity_key")`.
The exact native regression is in
`tests/test_schematic_erc_duplicate_severity_key_native.py` and runs with
`KICAD_RUN_NATIVE_SCHEMATIC_ERC_DUPLICATE_SEVERITY_FIXTURES=1`. See the
tooling-owned
[synthetic settings](../tests/fixtures/design_lint/schematic-erc-duplicate-severity/README.md)
and KiCad 10.0.8
[ERC settings loader](https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0.8/eeschema/erc/erc_settings.cpp).

## Review ERC overrides on an unaudited KiCad patch

`schematic.erc_catalog_unverified` emits one source-bound review when a
schematic-capable project contains explicit `erc.rule_severities` settings but
its configured KiCad version has no audited ERC catalog. The finding lists the
configured keys and severities, the exact patch version, and the `.kicad_pro`
source hash. It points to a coverage gap: the tooling cannot confirm that those
keys exist or that their configured severities match the engineer's intent.

This review does not declare an override invalid, infer electrical intent, or
run ERC. Projects with an audited patch, no explicit severity entries, or no
schematic-capable project kind stay quiet. The project can set the finding to
`review`, `block`, or `off`, or ignore an exact fingerprint. Unit and CLI/MCP
parity regressions are in `tests/test_schematic_erc_catalog_coverage.py` and
`tests/test_design_lint_mcp_parity_schematic_erc_catalog_coverage.py`.

## Review persisted per-violation PCB DRC exclusions

`pcb.drc_exclusion_present` prompts when a KiCad 10.0.x PCB project's
source-hashed `.kicad_pro` contains an individual saved DRC exclusion. The
finding includes the serialized marker, a stable marker hash, any saved comment,
and the exact project-configured KiCad patch version. The check reads the
`board.design_settings.drc_exclusions` list and accepts the KiCad 10.0 schema 2
string or marker/comment-pair forms.

The prompt asks an engineer to confirm that the exception is still intentional.
When the selected native summary contains a digest-matched DRC report, the
finding also says whether the report contains an excluded violation with the
same rule key, saved comment, and participating item UUIDs. A missing or
unbound report is reported as unavailable; it is never treated as a clean
match. If no matching violation is present, the finding asks the reviewer to
check whether the saved marker is stale.

This comparison does not run DRC, compare the saved marker coordinates, prove
that an exception is wrong, or inspect copper geometry. Repeated marker
identities can remain ambiguous. Project policy can select `review`, `block`,
`off`, or an exact-fingerprint ignore. Tooling-owned synthetic settings are in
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
      },
      {
        "rule_id": "pcb.differential_pair_route_skew",
        "mode": "review",
        "reason": "Measure the mapped pair routes against the authored skew maximum"
      },
      {
        "rule_id": "pcb.differential_pair_route_layer_mismatch",
        "mode": "review",
        "reason": "Review different native copper-layer sequences in mapped pair routes"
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
route geometry; the coverage audit checks authored bounds and exact rule
coverage. Separately, `pcb.differential_pair_route_skew` measures track
centerline lengths along exact mapped endpoints and compares bundle skew with
the authored maximum. It permits off-path branches only when the mapped path
is unique; alternate paths between mapped pads remain incomplete. It does not
infer pair membership, select a universal skew limit, measure via barrels, or
establish propagation delay, impedance, coupling, or off-board geometry. The
separate `pcb.differential_pair_route_layer_mismatch` prompt compares the
ordered copper-layer sequence along each fully resolved mapped route. It can
surface a layer-transition difference when measured centerline skew is zero;
the difference is a review cue and does not establish a signal-integrity
defect or require the routes to share a layer profile. The
edge-clearance rule does not infer signal criticality or select a universal
board-edge margin. Ignored native DRC
severities and a matching custom rule with `(severity ignore)` do not count as
coverage. Absent or duplicate rules, changed bounds, unsupported syntax, stale
endpoints, and disconnected pads remain review findings.

When this coverage is enabled, `pcb.signal_path_unmapped_native_rule` also
prompts about a named native `length` rule whose exact literal net exists in
the source-bound schematic but is absent from every mapped path. This can
surface an omitted path-map entry for a reviewed serial or USB route. It does
not infer that the net is important or that the map must include it. Wildcard,
compound, variable-backed, unnamed, and other nonliteral rule scopes are
skipped. The rule defaults to `review`; a project can override it to `block`
or `off` after deciding how to handle these prompts. Native DRC still checks
its configured length constraints, and the prompt does not prove routed-copper
or cable continuity.

The same coverage gate applies to `pcb.signal_path_unmapped_edge_clearance_rule`
for exact native `edge_clearance` constraints. It prompts when a named exact-net
rule applies to a source-netlist net that is absent from every mapped path. This
does not infer that the net needs an edge-clearance margin or that the path map
must include it. Broad, compound, variable-backed, unnamed, and other nonliteral
scopes are skipped. The rule defaults to `review` and has its own project mode.

`pcb.signal_path_unmapped_from_to_length_rule` uses the same gate to prompt
when an exact native `length` rule targets two literal pads that share a
source-netlist net but whose unordered endpoint pair is absent from the
signal-path map. Reversed endpoint order is treated as the same pair. This can
surface an omitted path entry even when a per-net rule does not mention it.
Wildcard, compound, variable-backed, malformed, ambiguous, and
source-netlist-unconfirmed scopes are skipped. The prompt is a coverage review;
it does not infer criticality, PCB copper continuity, or that the map must be
expanded. It cannot catch disconnected pins unless a matching rule and common
source-netlist assignment exist. The rule defaults to `review` and has its own
project mode.

The focused synthetic unit and CLI/MCP regressions, architecture boundary, and
exact-version native selector case are:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_unmapped_rules.py \
  tests/test_design_lint_mcp_parity_pcb_signal_path_unmapped.py \
  tests/test_design_lint_architecture_pcb_signal_path_unmapped.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.signal_path_unmapped_native_rule")'

.venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_unmapped_edge_clearance_rules.py \
  tests/test_design_lint_mcp_parity_pcb_signal_path_unmapped_edge_clearance.py \
  tests/test_design_lint_architecture_pcb_signal_path_unmapped_edge_clearance.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.signal_path_unmapped_edge_clearance_rule")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.signal_path_unmapped_native_rule")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.signal_path_unmapped_edge_clearance_rule")'

.venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_unmapped_fromto_rules.py \
  tests/test_design_lint_mcp_parity_pcb_signal_path_unmapped_fromto.py \
  tests/test_design_lint_architecture_pcb_signal_path_unmapped_fromto.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.signal_path_unmapped_from_to_length_rule")'

KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_signal_path_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.signal_path_unmapped_from_to_length_rule")'
```

The Docker lane confirms that KiCad 10.0.0 and 10.0.5 accept and report the
synthetic exact-net `length`, exact `fromTo` `length`, and `edge_clearance`
rules. The lints check scope coverage; the native test does not establish the
adequacy of route geometry or limits.

### Review reference-via proximity at pair layer transitions

For a project-reviewed two-path pair, a bundle can opt into this proximity
heuristic without a separate skew limit by adding both fields:

```json
{
  "reference_net": "GND",
  "max_reference_via_distance_nm": 2000000
}
```

The referenced net must appear in the source-bound schematic netlist. The
checker inspects every cross-layer transition on each uniquely mapped native
route and looks for a via assigned to that exact net that spans the transition
layers within the authored Euclidean distance. The default rule mode is
`review`; use `off` to disable it or `block` only after reviewing the project
threshold and intended return topology. Bundles without both fields are not
checked. The rule supports exactly two mapped signal paths.

This is a geometric review cue. A via carrying the expected net does not prove
that it connects to a continuous plane or gives adequate return-current,
signal-integrity, or emissions performance. Missing or stale native route
evidence remains blocked/reviewable rather than clean. Select the synthetic
regressions with:

```text
design_lint and pcb_lint and
design_lint_rule(rule_id="pcb.differential_pair_reference_via_stitching")
```

The digest-pinned KiCad 10.0.0/10.0.5 fault/control lane also runs in
`KICAD_RUN_NATIVE_PCB_FIXTURES=1`.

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
requirements. KiCad native DRC evaluates its authored length and skew
constraints; the separate routed-skew check measures mapped copper centerlines.
This audit checks that the reviewed requirements are represented by active
native rules and that mapped endpoints agree with source and copper evidence;
it does not establish that a chosen limit is electrically appropriate, nor
prove off-board wiring or physical continuity.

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

## Review PCB footprint paths with a trailing separator

`pcb.footprint_path_trailing_separator` reports a source-bound PCB footprint
whose single quoted instance `path` contains one or more canonical UUID
segments and ends in `/`. A trailing separator leaves an empty final segment;
the rule asks for identity review because a normal schematic-backed footprint
path includes its symbol UUID.

This is a heuristic clue, not proof that the schematic association is lost.
Pinned KiCad 10.0.0 and 10.0.5 DRC accepted the tooling-owned fault and
complete-path control and emitted identical violations and unconnected-item
evidence. The native check did not exercise Update-from-Schematic. The lint
does not establish electrical or layout correctness, and it does not propose
an edit. It defaults to `review`; policy may set `block`, `off`, or ignore an
exact fingerprint. Board-only root paths, malformed or noncanonical paths,
duplicate path fields, and other KiCad patches are outside its predicate.

Source-bound fault/control, metamorphic, CLI/MCP parity, and native evidence are in the
[fixture note](../tests/fixtures/design_lint/pcb-footprint-path-trailing-separator/README.md).

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_footprint_path_integrity.py \
  tests/test_design_lint_mcp_parity_pcb_footprint_path_trailing_separator.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.footprint_path_trailing_separator")'
```

## Review extra unassigned copper pads in mixed-net footprints

`pcb.unassigned_copper_pad_review` reviews an unassigned copper-layer pad when
its footprint has another net-assigned copper pad and the footprint is neither
DNP nor board-only. For numbered pads, the number must be absent from the
source-bound schematic pin inventory, so known schematic pins remain with
`pcb.schematic_pcb_pad_net_mismatch`. Unnumbered pads cannot be matched to a
schematic pin; evidence identifies them by source line and copper-pad ordinal.

This is a heuristic clue, not an electrical defect declaration. Extra NC,
mechanical, shield, thermal, BGA, connector mounting, or alternate-footprint
pads can be intentional. PCB-only projects lack an authoritative schematic pin
inventory and are outside scope. All-netless footprints, unknown schematic pin
inventories, non-copper pads, and duplicate-numbered pads are also outside the
predicate. The rule defaults to `review`; project policy can set
`block`, `off`, or ignore an exact fingerprint. Only KiCad 10.0.0 and 10.0.5
are supported by the measured native fixture.

The idea comes from the `ghost-pad` check in the public MIT
[`kicad-board-lint` candidate](https://github.com/94xhn/kicad-board-lint/tree/3296d711b9d9b0d6c724cb3b4e404202ca0a13c4).
This implementation reuses the tooling's source-bound board reader and
S-expression parser; it does not install the candidate or copy its board data.
Pinned native DRC produced identical reports within each numbered and
unnumbered synthetic fault/control pair on both supported KiCad versions. Each
report had the same missing synthetic footprint-library warning and no
unconnected-item findings; these pad differences did not change native DRC
evidence.

The tooling-owned synthetic board pair and native DRC details are in the
[fixture note](../tests/fixtures/design_lint/pcb-unassigned-copper-pad/README.md).

Run the source, CLI/MCP, catalog, and architecture regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_unassigned_copper_pad.py \
  tests/test_design_lint_mcp_parity_pcb_unassigned_copper_pad.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.unassigned_copper_pad_review")'
```

Run the native comparison with Docker and:

```sh
KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_unassigned_copper_pad_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.unassigned_copper_pad_review")'
```

## Review conflicting nets on duplicate-numbered PCB pads

`pcb.duplicate_pad_net_conflict` compares repeated copper pad numbers within
one fitted footprint when the same reference and pin number exist in the
current native schematic pin inventory. It reports a source-bound REVIEW
candidate when those physical pads have different assigned nets, or when one
pad is assigned and another is unassigned. Evidence gives each pad's copper
ordinal, source line, net code, and exact net name.

The [KiCad 10 PCB Editor manual](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html)
documents duplicate-numbered jumper pads as one internally connected contact
that shares one net. This rule applies that deterministic relationship only
to pad numbers backed by the schematic pin inventory. It does not choose an
intended net or prove copper continuity, board correctness, or manufacturing
readiness. The rule defaults to `review`; project policy
can set `block`, `off`, or ignore one exact fingerprint. Only KiCad 10.0.0 and
10.0.5 are supported by the native fixture comparison.

The public MIT [`kicad-board-lint` candidate][kicad-board-lint-duplicate-pad]
describes a duplicate-pad net-conflict detector. This local rule uses the
candidate as a test lead and stores no cohort implementation or board data.
The [tooling-owned fault/control fixture][duplicate-pad-conflict-fixture]
sets `duplicate_pad_numbers_are_jumpers` explicitly. Native DRC produced
identical violations and unconnected-item evidence for its conflicting-net
fault and same-net control on both pinned versions.

Run the source, CLI/MCP, catalog, and architecture regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_pcb_duplicate_pad_net_conflicts.py \
  tests/test_design_lint_mcp_parity_pcb_duplicate_pad_net_conflict.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.duplicate_pad_net_conflict")'
```

Run the native comparison with Docker and:

```sh
KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_pcb_duplicate_pad_net_conflicts_native.py \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.duplicate_pad_net_conflict")'
```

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
          "basis": "Required interface controller"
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

A configured map activates the rule in `block` mode by default. A project can
select `review` or `off` with the normal rule override; an explicitly enabled
rule without a map blocks coverage. Findings bind the canonical requirement
map, netlist, board, native snapshot, KiCad version, image, and probe. Variant
findings also include the exact variant project, schematic, board, probe, and
all/fitted export digests. The rule does not validate requirements against an
external BOM or approval record, infer variants omitted from the map, or
establish physical population. Exact ignores follow the standard fingerprint
lifecycle.

`pcb.required_board_only_reference` checks an independently authored list of
exact references that must be on the base PCB and absent from the schematic.
It can require mounting holes or other intentional board-only footprints
without guessing from reference prefixes or footprint names:

```json
{
  "design_lint": {
    "pcb_required_board_only_reference_map": {
      "schema_version": "2",
      "basis": "Reviewed mechanical drawing and base-board assembly requirements",
      "requirements": [
        {
          "reference": "H1",
          "footprint": "MountingHole:NPTH_3.2mm",
          "basis": "Required base-board mounting point",
          "holes": [
            {
              "id": "mount-1",
              "center_nm": [40000000, 30000000],
              "position_tolerance_nm": 50000,
              "drill_diameter_nm": 3200000,
              "drill_tolerance_nm": 25000
            }
          ]
        }
      ]
    }
  }
}
```

Schema version 1 requires exact reference and footprint identity. Version 2
can also require one or more circular NPTH geometries for a reference. Hole
centers use absolute board coordinates in integer nanometers; center and drill
tolerances are explicit and inclusive; the position tolerance is applied
independently to the X and Y coordinate differences. Ambiguous matches, missing
required holes, and unmatched NPTH holes are reported. Version 3 also accepts
obround NPTH slots. Author the two absolute centerline endpoints, centerline
tolerance, drill width, and width tolerance in integer nanometers. Endpoint
order is immaterial; their coordinates define the slot's position and axis.
Obround checks require native PCB snapshot schema 26, which retains the
effective centerline from KiCad's native drill geometry. Schemas 1 and 2 remain
valid; circular checks continue to accept native schema 25 or later. The project
owner must supply each requirement from an approved drawing or other independent
source.

```json
{
  "id": "mount-slot-1",
  "shape": "obround",
  "centerline_endpoints_nm": [[39000000, 30000000], [41000000, 30000000]],
  "centerline_tolerance_nm": 50000,
  "drill_width_nm": 2000000,
  "drill_width_tolerance_nm": 25000
}
```

Schema version 4 retains both hole geometries and adds an optional edge-clearance
requirement to a reference. The authored minimum applies to every NPTH hole
listed for that reference; author the native rule name and minimum from the
reviewed mechanical requirement:

```json
{
  "schema_version": "4",
  "basis": "Reviewed mounting drawing",
  "requirements": [
    {
      "reference": "H1",
      "footprint": "MountingHole:NPTH_3.2mm",
      "basis": "H1 is a required board-only mounting point",
      "holes": [
        {
          "id": "mount-1",
          "center_nm": [40000000, 30000000],
          "drill_diameter_nm": 3200000
        }
      ],
      "npth_board_edge_clearance_rule_name": "mount-hole-edge-minimum",
      "npth_board_edge_clearance_minimum_nm": 1000000
    }
  ]
}
```

The named `.kicad_dru` rule must use `physical_hole_clearance` with the exact
condition `A.Reference == 'H1' && B.Layer == 'Edge.Cuts'` and the authored
minimum. `pcb.required_board_only_hole_edge_clearance` checks this
source-bound rule coverage and defaults to `block` when a minimum is authored.
The pinned native fault/control is verified on KiCad 10.0.5. KiCad 10.0.0 did
not apply this conditional rule to the NPTH fault, so this gate blocks there.
Native DRC measures actual geometry; the lint does not choose clearances or
approve fabrication.

Schema version 5 retains circular and obround geometry and can author a named
NPTH-to-copper minimum, an NPTH-to-edge minimum, or both for each reference.
The copper minimum applies to every mapped NPTH hole on that reference and
every copper layer. For example, the entry can add
`npth_board_copper_clearance_rule_name: "mount-hole-copper-minimum"` and
`npth_board_copper_clearance_minimum_nm: 500000`. The named `.kicad_dru` rule
must use `physical_hole_clearance` with the exact condition
`A.Reference == 'H1' && B.Layer == '*.Cu'` and the authored minimum.
`pcb.required_board_only_hole_copper_clearance` checks this source-bound rule
coverage and defaults to `block` when a minimum is authored. Pinned native
fault/control fixtures cover both F.Cu and B.Cu on KiCad 10.0.5; KiCad 10.0.0
does not apply the conditional rule to either copper fault and remains
unsupported. The project owner provides the requirement and value; the lint
does not infer universal clearances or approve fabrication. The
[synthetic fixture record](../tests/fixtures/design_lint/pcb-required-board-only-hole-copper-clearance/README.md)
documents the measured geometry and exact native-version boundary.

The map continues to activate `pcb.required_board_only_reference` in `block`
mode. A project may select `review` or `off`; explicitly enabling that rule
without a map blocks coverage. Findings bind the canonical map, schematic
netlist, board, native snapshot, KiCad version, image, and probe digests. The
reference check does not establish mechanical purpose, fabrication, or assembly
suitability.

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

Add exact component pad numbers, footprints, nets, and any reviewed distance
limits to the project's `design_lint` policy. This example uses synthetic
identities and test-only limits; choose project values from an independently
reviewed design requirement.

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
          "max_distance_3d_um": 1500,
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

`max_distance_3d_um` is an optional layer-aware review screen. Native PCB
snapshot schema 23 records exact pad centers on `F.Cu` and `B.Cu`, plus the
KiCad board thickness. The screen combines the XY center distance with board
thickness as the vertical offset between opposite outer-copper sides. A missing
surface or thickness measurement leaves the configured candidate incomplete.
This is a board-side placement estimate; it does not measure routed path length,
exact copper-layer spacing, return-loop geometry, inductance, or electrical
performance. Set it only from a project-reviewed limit. Snapshots predating
schema 23 remain valid for the planar check, but cannot satisfy this optional
layer-aware requirement.

When `max_return_via_distance_um` is configured, the same capacitor must also
have a via in its native-connected return-pad component within that limit. The
measurement uses the return pad center and the nearest connected via center;
a physically close via on another net or outside that copper component does
not count. Omitting the field does not require a via. A board that connects a
return pad directly to a plane may be valid without one.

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
10.0.6 SVG exporter. It supports standard-stroke text with explicit positive
font sizes. KiCad serializes those sizes as height then width, and the bounds
scale each axis independently. Other Unicode glyphs remain unsupported.
Horizontal placement may be centered by default, represented by an empty
`(justify)` field, or explicitly aligned left or right. Vertical placement may
be centered, aligned top, or aligned bottom; one horizontal and one vertical
option can be combined. The top/bottom offset is measured from KiCad's SVG
output as 0.585 times font height plus half a line spacing for each additional
line. Mirroring and conflicting
justification options remain unsupported. Coincident anchors remain the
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
all rendered strokes. Native top/bottom multiline checks also confirm that the
reported envelope contains every rendered stroke. Cardinal rotations at exact
multiples of 90 degrees are supported by rotating the local envelope corners
around the insertion anchor. Their axis-aligned envelopes expand by the greater
of 0.03 mm and half the scaled standard-stroke width; pinned KiCad 10.0.5 and
10.0.6 SVG controls, including combined left/top and right/bottom justification,
show this contains every tested rotated stroke. Non-cardinal rotations remain
unsupported. Mirrored or
conflicting justification, Unicode glyphs outside the calibrated set, formatted
text, custom faces, and bold/italic/thick text leave enabled text rules that
consume those bounds partial. A doubled backslash followed by
`n` remains literal text; a single KiCad `\\n` escape represents a line break.
Literal source newlines inside quoted S-expressions remain unsupported. The
remaining unsupported typography variants have exact KiCad 10.0.6 controls with
unchanged native component identities, pin/net assignments, and ERC signatures.
The rule is off by default, supports project overrides and exact ignores, and
never edits the schematic.

Synthetic exact-version exports provide an explicit non-cardinal boundary:
source angles 17.5°, 45°, and 315° are retained in the schematic, while the
tested KiCad 10.0.5 and 10.0.6 SVG text strokes match horizontal controls. The
text-overlap rule keeps those angle cases `PARTIAL`; the tested 45°
text-over-wire and text-over-symbol-body cases also remain `PARTIAL`. The
tooling does not infer rotated geometry from the source angle.

A `free_text_over_wire` candidate records a top-level free-text object and a
native wire segment whose centerline clips the text envelope by at least
0.2 mm after a 0.12 mm edge guard. It shares the `free_text_overlap` font
metrics and therefore supports standard-stroke text with the calibrated glyph
set (printable ASCII plus U+00B0, U+00B1, U+00B5, U+00D7, U+03A9, and U+2014),
horizontal centered/left/right and vertical centered/top/bottom alignment,
and an explicit positive font size whose height and width axes are scaled
independently. Exact cardinal rotations share the native-SVG margin described
above; non-cardinal rotations remain unsupported. Exact KiCad 10.0.5 and 10.0.6
synthetic exports also show the tested non-cardinal text strokes matching
horizontal controls, so enabled coverage stays `PARTIAL`. Mirroring and conflicting
justifications remain unsupported; other Unicode glyphs leave enabled geometry
coverage partial.
Exact KiCad 10.0.5 and 10.0.6 SVG fault/control evidence confirms the tested wire crosses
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
styles are outside this rule or leave its coverage partial when enabled. Exact
KiCad 10.0.5 and 10.0.6 SVG fault/control tests also confirm that supported
vertical alignment changes the text-body candidate while native netlist and ERC
signatures stay the same. Cardinal text rotations use the same measured
transformed envelope and native-SVG margin; non-cardinal rotations leave
coverage partial. Exact KiCad 10.0.5 and 10.0.6 synthetic exports show the
tested non-cardinal text strokes matching horizontal controls, so no rotated
geometry is inferred and enabled coverage stays `PARTIAL`. It is off by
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

## Prompt when I2C pull-up requirements are missing

`bus.i2c_pullup_contract_coverage` emits one default-REVIEW prompt when a
recognized current U/IC SDA/SCL endpoint pair or a complete connector SDA/SCL
pair has a visible local resistor pull-up on at least one line, but the
electrical requirements do not name that exact ordered bus pair. It also
prompts when a fully inventoried resistor array has a conventional 1 kΩ–100 kΩ
per-element value and native pins assigned to an observed I2C signal and a
recognized positive rail. Connector evidence requires complete native pin
inventory, SDA/SCL functions and types, and unique net assignments. Connector
pairs already represented by U/IC coverage are deduplicated. The evidence
includes the nets, endpoint pins, visible resistor path or array pin
assignments, positive rail, electrical-contract path and digest when present,
and the raw native netlist digest. This asks the project owner to record the
expected per-line rail, array channel and resistance range, or an explicit
`not_applicable` decision when the topology is outside board-local pull-up
review.

An exact bus entry suppresses this coverage prompt even if its resistor path
or limits fail; the existing I2C topology and input-voltage findings report
those cases. Array pin assignments do not show the array's internal channels
or prove that it creates a pull-up path, so the result only requests explicit
coverage. This rule does not decide that pull-ups are required, validate
electrical limits, infer array topology, or prove PCB and off-board continuity.
Incomplete connector pin metadata and external pull-ups remain outside its
candidate set. It remains configurable with the project's standard
`review`, `block`, `off`, and exact-ignore controls.

Run the source-bound synthetic, CLI/MCP, and pinned Docker cases with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_i2c_pullup_contract_coverage.py \
  tests/test_design_lint_mcp_parity_i2c_pullup_contract_coverage.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.i2c_pullup_contract_coverage")'

KICAD_RUN_NATIVE_I2C_PULLUP_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_i2c_pullup_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_pullup_contract_coverage")'
```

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
third resistor, and out-of-window values. Tooling-owned native schematics add a
two-resistor control, three-resistor excess fault, both-resistors-DNP missing
fault, and one-resistor-across-three-endpoints partial case. The existing
missing and excess rules run on all cases, and the single-local rule reviews
only the partial case using the exact KiCad 10.0.0 and 10.0.5 toolchains. The
missing-termination rule stays at `REVIEW` because
split or external topologies can be valid. Catalog maturity remains
`synthetic_validated`; native fixture compatibility is recorded separately and
does not establish field value. See the [synthetic native fault/control fixture
record](../tests/fixtures/design_lint/can-termination-heuristics-native/README.md)
for source hashes and coverage boundaries.

`bus.can_single_local_termination` asks for review when at least two fitted
components expose the same supported CANH/CANL pair and exactly one fitted
direct 108 Ω–132 Ω resistor spans it. The prompt includes endpoint references
and the fitted resistor, but does not claim that another local resistor is
required: external, split, switchable, or specialized topologies can be valid.
A one-endpoint circuit with one direct resistor stays quiet. The check
supports `review`, project `block` or `off`, and exact ignores. Its native
fault/control adds a three-endpoint schematic with one of two 120 Ω options
marked DNP; exports are repeated with KiCad 10.0.0 and 10.0.5. See the
[fixture record](../tests/fixtures/design_lint/can-termination-heuristics-native/README.md).

`bus.can_termination_contract_coverage` asks for an authored decision when a
recognized CANH/CANL pair has a fitted direct 108 Ω–132 Ω resistor but the
electrical contract does not declare that ordered net pair and its complete
recognized endpoint-pin sets. The prompt is `REVIEW` by default and includes
the visible resistor references, native netlist digest, and electrical
contract path and digest. A complete exact bus declaration suppresses this
coverage prompt even if a separate authored topology check fails. An explicit
`not_applicable` decision also suppresses it; missing, pending, or incomplete
coverage stays visible. This is a coverage question, not a finding that local
termination is required or that the visible value is correct. It does not
locate physical bus ends, assess cable impedance, or prove placement, copper,
or off-board connectivity. Synthetic fault/control cases and CLI/MCP parity
are covered by:

```sh
python -I -m pytest \
  tests/test_can_termination_contract_coverage.py \
  tests/test_design_lint_mcp_parity_can_termination_coverage.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.can_termination_contract_coverage")'
```

The native case uses the existing tooling-owned CAN schematic fixtures and
the exact KiCad 10.0.0 and 10.0.5 Docker images. Select it with
`KICAD_RUN_NATIVE_CAN_TERMINATION_FIXTURES=1` and
`tests/test_can_native_fixture_lanes.py`.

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

### Require exact SPI chip-select pull-up paths

`bus.spi_chip_select_pullup_contract_coverage` reviews a visible fitted direct
or unbranched 1 kΩ–100 kΩ pull-up path when the project has not named its exact
active-low endpoint pins, resistor chain, positive rail, and acceptable
nominal resistance range. Add the optional `chip_select_pullups` field to the
project-authored `spi` analysis:

```json
{
  "chip_select_pullups": {
    "mode": "required",
    "requirements": [
      {
        "id": "flash-select-bias",
        "bus_id": "main",
        "signal_net": "SPI_CS_N",
        "endpoint_pins": ["U2.1"],
        "resistor_references": ["R12", "R13"],
        "rail_net": "+3V3",
        "minimum_resistance_ohms": 9000,
        "maximum_resistance_ohms": 11000,
        "basis": "Reviewed startup-state requirement and resistor range"
      }
    ]
  }
}
```

List every device select pin on that declared bus net. The resistor references
are ordered from the signal net toward the rail. A finding appears when a
visible path has an uncovered endpoint set, resistor chain, rail, or nominal
value. An exact match suppresses only this coverage prompt; separate checks
still own missing paths, array identity, logic levels, and other SPI topology.
Pending coverage prompts for review, while explicit `not_applicable` suppresses
the prompt. The default is `review`; projects can use their normal `block`,
`off`, or exact-fingerprint ignore decision.

This bounded path pattern does not imply that a pull-up is required or that its
value is safe. The authored basis and range are project assertions. The lint
does not inspect firmware/reset behavior, validate datasheet claims, measure
resistor tolerance, identify unfamiliar rails, follow active or off-board
paths, or prove PCB copper continuity. Mapped resistor arrays remain covered
by the existing `chip_select_pullup_arrays` contract.

Select the synthetic and CLI/MCP parity regressions with:

```sh
.venv/bin/python -I -m pytest \
  tests/test_spi_chip_select_pullup_contract_coverage.py \
  tests/test_design_lint_mcp_parity_spi_chip_select_pullup_coverage.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.spi_chip_select_pullup_contract_coverage")'
```

The native fault/control fixture reuses the tooling-owned synthetic flash
schematic and checks exact KiCad 10.0.0 and 10.0.5 Docker images:

```sh
KICAD_RUN_NATIVE_SPI_CHIP_SELECT_PULLUP_CONTRACT_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_spi_chip_select_pullup_contract_coverage_native.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_chip_select_pullup_contract_coverage")'
```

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

Use `component_voltage_ratings` when a project has a reviewed maximum voltage
stress envelope and a datasheet working-voltage rating for an exact fitted
part. This is an opt-in project requirement, not a generic rail-name heuristic.
Each entry names the component's symbol, footprint, `PART_ID`, two native pins,
their expected nets, rated working voltage, maximum expected voltage, rating
and stress sources, conditions, and an owner-selected maximum utilization
fraction. The native KiCad netlist must export the matching component property
and exact pin inventory before the numeric comparison can pass.

```json
{
  "component_voltage_ratings": {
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

The configurable `bus.rs485_receiver_outputs_share_net` heuristic checks a different topology:
receiver-output pins from multiple fitted, explicitly identified RS-485 transceivers assigned to one
non-return schematic net. It requires unique native pin inventories and assignments, skips ambiguous
role evidence, and leaves two native output-type pins to ERC. A muxed or otherwise controlled shared
path can be valid, so this defaults to `review`; it does not model enable signals, establish project
intent, or prove PCB continuity. See the
[synthetic fault/control fixture record](../tests/fixtures/design_lint/rs485-receiver-output-sharing/README.md).

The configurable `bus.rs485_generic_connector_pair_review` rule asks whether
generic connector contacts on both exact line nets of an explicitly identified
RS-485 transceiver have a reviewed pinout. It requires complete native
connector and endpoint inventories and distinct A/B assignments. A current
source-matched A/B pin map or `NOT_APPLICABLE` disposition suppresses the
prompt. The check does not infer connector purpose, common return or supply
intent, off-board wiring, or PCB copper. Findings also show every other
inventoried contact's native function and assigned net, including `unassigned`
contacts. This is review context; it does not say those contacts should be
connected. Its default is `review`; see the [synthetic fixture
record](../tests/fixtures/design_lint/rs485-generic-connector-native/README.md).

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
exists, verify electrical pin types or physical current direction, identify
omitted devices that were never declared, verify the voltage/current rating,
sequencing, protection, regulator behavior, or copper path, or decide whether
ERC findings are acceptable. Continue to run ERC and review the complete supply
tree. Keep the section `pending` until the source/load map is reviewed; use
`not_applicable` when this map is not relevant. Older contracts without
`power_connectivity` make no pin-level source/load membership claim.

When `power_connectivity` is required, electrical analysis also compares the
map with the project's complete connector inventory and interface catalog.
Every source-matched connector pin with the reviewed `supply` role and one
current net assignment must appear by exact pin and net in a source group or
load endpoint. A mapped open supply contact needs an explicit
`unconnected_pin_reasons` entry. Missing power endpoints or net disagreement
are reported as `NOT_CONFIGURED`; incomplete connector inventory is also a
coverage gap. A missing or changed catalog digest is `NOT_RUN`. These results
do not claim an electrical defect, and they do not infer whether a connector
contact is a source or a load. Projects still choose the role and rail
relationship in `power_connectivity`; separate supplies are not automatically
joined. The catalog digest is included in the electrical input binding and
the same comparison is replayed from retained source-bound netlist evidence.

This coverage check is schematic pin membership only. It does not prove PCB
copper continuity, current capacity, off-board wiring, or that the authored
connector inventory is physically exhaustive. Run it with the existing power
contract tests:

```sh
python -I -m pytest \
  tests/test_power_connectivity_connector_coverage.py \
  tests/test_electrical_power_connectivity_parity.py \
  -m 'design_lint and power_lint'
```

The existing native connector power-input lane also runs a tooling-owned
fault/control source through the digest-pinned KiCad 10.0.0 and 10.0.5 images.

### Require mapped IC supply pins in the power contract

Set `component_supply_pin_coverage` to `required` inside `power_connectivity`
when the project has authored a complete `design_lint.component_supply_voltage_range_map`
and wants every mapped IC supply input represented in the source/load contract:

```json
{
  "power_connectivity": {
    "component_supply_pin_coverage": "required",
    "unconnected_component_supply_pin_reasons": {
      "U3.7": "This reviewed IC supply option is intentionally unused"
    }
  }
}
```

The range map lives in the project's `tests/contract.json` alongside its
`design_lint` policy. With this option enabled, the check scans fitted `U` and
`IC` references in KiCad's current netlist, verifies complete native pin-number
and electrical-type inventories, and requires every connected `power_in` pin
to have an exact source/load endpoint. Each pin must also match a current range
map entry by component identity, pin number, and native pin function. An open
`power_in` pin can be omitted from both maps only when its exact pin has a
project-authored reason in `unconnected_component_supply_pin_reasons`; the
check rejects a reason if the pin is assigned to a net or also appears in the
power contract. Stale identities, incomplete pin metadata, missing range-map
entries, and omitted endpoints produce `NOT_CONFIGURED`; the report does not
label these coverage gaps as electrical defects. The default is `off`.

The shared power-connectivity check still verifies the assigned net for each
declared endpoint. The new check only closes omissions in the endpoint list; it
does not infer source/load direction, recommend that pins share a rail, or
validate the authored voltage range. Its candidate inventory relies on the
native symbol's `power_in` type and the bounded `U`/`IC` reference convention.
It cannot prove that the symbol contains every physical package pin or that
the library assigned correct electrical types. The project manifest, checks,
and electrical requirements are included in the electrical input binding, and
retained evidence replay runs the same comparison against the current netlist.

```sh
python -I -m pytest \
  tests/test_power_connectivity_ic_supply_coverage.py \
  tests/test_electrical_power_connectivity_ic_coverage_parity.py \
  tests/test_electrical_power_connectivity_coverage_evidence.py \
  -m 'design_lint and power_lint'
```

The existing source-hashed component supply fixture also runs an omitted-pin
fault and complete control through digest-pinned KiCad 10.0.0 and 10.0.5.

### Require fitted IC power inputs to be accounted for

Set `component_power_input_coverage` to `required` inside
`power_connectivity` when the project wants every fitted U/IC pin that KiCad
types as `power_in` accounted for by the source/load contract. Connected pins
must appear as exact load endpoints. A deliberately open input must have an
exact entry in `unconnected_component_supply_pin_reasons` and must not appear
in any endpoint group:

```json
{
  "power_connectivity": {
    "component_power_input_coverage": "required",
    "unconnected_component_supply_pin_reasons": {
      "U8.4": "This reviewed supply option is intentionally unused"
    }
  }
}
```

This coverage mode does not require a component voltage-range map. LINT-613's
`component_supply_pin_coverage` remains available when the project also wants
exact part identity, pin-function, and voltage-range requirements. Both modes
use the current native pin inventory; DNP components are excluded. Incomplete
or stale pin-type data and an omitted or misclassified endpoint produce
`NOT_CONFIGURED`. Missing manifest, checks, or electrical-requirement source
bindings produce `NOT_RUN`.

The check treats native `power_in` as an inventory cue; it does not establish
the physical device role, voltage range, valid source, current capacity, or PCB
copper continuity. A coverage gap is not itself an electrical defect. The
existing power-connectivity check validates the net for each endpoint the
project declares.

```sh
KICAD_TEMPLATE_ROOT=/path/to/public-template python -I -m pytest \
  tests/test_power_connectivity_ic_input_coverage.py \
  tests/test_electrical_power_connectivity_ic_input_coverage_parity.py \
  -m 'design_lint and power_lint'
```

### Review missing IC power-input coverage decisions

The project-authored coverage option above is opt-in. This default-`review`
heuristic helps surface fitted ICs that have KiCad-native `power_in` pins when
the electrical contract has no power-connectivity decision, leaves coverage
disabled, or marks the review pending. It emits one candidate per fitted `U` or
`IC` reference. An incomplete native pin inventory also prompts review because
the tool cannot safely conclude that no power input exists. Complete inventories
with no `power_in` pins stay quiet, and DNP parts are excluded.

The finding includes the IC reference, discovered pins or inventory gaps, the
electrical-requirements path and digest when present, and the native netlist
digest. An explicitly `not_applicable` power-connectivity decision suppresses
the prompt. Enabling either `component_power_input_coverage` or
`component_supply_pin_coverage` also suppresses it; those authored modes then
run their own endpoint checks and still report an incomplete map. Project
`design_lint.rules` can promote this heuristic to `block` or turn it `off`, and
an exact finding fingerprint can be ignored with a reason.

This prompt asks for an authored coverage decision. It does not decide whether
separate supplies or returns should be joined, infer pin function from names,
require a rail, or prove PCB copper continuity. Its discovery is limited to
fitted `U`/`IC` references and KiCad's current pin-number and electrical-type
inventory; custom reference conventions, incorrect symbol types, or omitted
physical package pins can evade it.

```sh
python -I -m pytest \
  tests/test_design_lint_power_input_coverage_review.py \
  tests/test_design_lint_mcp_parity_power_input_coverage.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.ic_power_input_coverage_unconfigured")'

KICAD_TEMPLATE_ROOT=/path/to/public-template \
KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES=1 \
  python -I -m pytest tests/test_component_rating_native_fixture_lane.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.ic_power_input_coverage_unconfigured")'
```

The native lane uses tooling-owned synthetic schematics and digest-pinned KiCad
10.0.0/10.0.5 images. It confirms the warning against exported native pin
metadata; it does not validate any project-specific rail intent.

### Review missing IC power-output source dispositions

This default-`review` heuristic prompts when fitted `U` or `IC` components
expose native `power_out` pins but the electrical contract has not enabled
`component_power_output_coverage`. An incomplete pin inventory also prompts,
since the tool cannot safely conclude there are no such outputs. DNP parts and
complete inventories with no `power_out` pins stay quiet.

The finding names the exact reference and discovered pins and binds the current
electrical-requirements path/digest and native netlist digest. Explicit
`not_applicable` and enabled output coverage suppress this configuration
prompt. Enabling input or supply-pin coverage alone does not decide whether
power outputs are sources; the output-coverage decision remains separate.
When enabled, LINT-614 checks that each fitted output has a source endpoint or
an explicit non-source reason.

This asks the project owner to classify each output. It does not infer that a
pin is a board rail or must be connected, and it does not prove source
direction, voltage/current capability, PCB copper continuity, or physical
behavior. The scan is limited to fitted `U`/`IC` references and native pin
metadata; custom reference conventions, incorrect symbol pin types, and
package pins absent from the symbol can evade it. Project rule overrides and
exact finding ignores remain available.

```sh
python -I -m pytest \
  tests/test_design_lint_power_output_coverage_review.py \
  tests/test_design_lint_mcp_parity_power_output_coverage.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.ic_power_output_coverage_unconfigured")'

KICAD_TEMPLATE_ROOT=/path/to/public-template \
KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES=1 \
  python -I -m pytest tests/test_component_rating_native_fixture_lane.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.ic_power_output_coverage_unconfigured")'
```

The exact-version native lane reuses tooling-owned synthetic schematics on
digest-pinned KiCad 10.0.0 and 10.0.5 images. It validates the exported pin
types, not project-specific source intent.

### Review mapped connector supplies when power coverage is not configured

`power.connector_supply_coverage_unconfigured` adds a default `review` prompt
for each fitted connector with a current source-matched interface pin authored
as `role: supply` and no explicit interface-map open-pin reason, when the
electrical requirements have no current `power_connectivity` map or that
decision is pending. DNP connectors are excluded. The interface catalog,
mapped pin number, assigned native net, electrical-requirements source when
present, and native-netlist digest stay in the finding evidence. Stale mapped
pin evidence is not reused. A current power-connectivity map suppresses this
setup prompt; LINT-612 then checks whether the configured map accounts for the
mapped connector supply pins. Explicit `not_applicable` decisions and already
documented open connector contacts also suppress this prompt.

This asks reviewers to author the intended source/load relationship or an
explicit open-pin reason. It does not infer which connector supplies power,
require supplies to share a net, identify off-board wiring, or establish PCB
continuity. `design_lint.rules` may change the prompt to `block` or `off`, and
fingerprint ignores remain available.

```sh
python -I -m pytest \
  tests/test_design_lint_connector_supply_coverage_review.py \
  tests/test_design_lint_mcp_parity_connector_supply_coverage.py \
  -m 'design_lint and power_lint and interface_lint'

KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 \
  python -I -m pytest tests/test_connector_named_power_input_native_fixture_lane.py \
  -m 'design_lint and power_lint and interface_lint and native_kicad'
```

The native selection uses tooling-owned schematics on digest-pinned KiCad
10.0.0 and 10.0.5. It demonstrates source-matched prompt behavior on exported
connector pins; it does not infer whether those supplies should be common.

### Review mapped connector returns when PCB coverage is not configured

`returns.pcb_contract_unconfigured` emits a default `review` prompt per fitted
connector when a complete source-matched interface map identifies connected
`role: return` pins but the electrical requirements are missing or
`pcb_return_paths` is still pending. Each finding retains the exact mapped pin
numbers, current native net assignments, connector-catalog identity, electrical
requirements identity or missing state, and native-netlist digest. DNP
connectors, stale mappings, ambiguous or open pins, and explicit interface-map
open dispositions are excluded.

This prompt asks the project to author the intended board return relationship:
direct, bonded through specified components, or intentionally separate. It
does not infer that similar connector returns must be common. A required return
contract suppresses the setup prompt; LINT-611 checks its endpoint coverage and
the native PCB check evaluates its declared copper topology. An explicit
`not_applicable` decision suppresses the prompt as a project scope choice.

```sh
python -I -m pytest \
  tests/test_design_lint_return_path_coverage_review.py \
  tests/test_design_lint_mcp_parity_pcb_return_coverage.py \
  -m 'design_lint and return_path_lint and design_lint_rule(rule_id="returns.pcb_contract_unconfigured")'

KICAD_RUN_NATIVE_DB9_RETURN_CONTRACT_FIXTURES=1 \
  python -I -m pytest tests/test_native_db9_return_contracts.py \
  -m 'design_lint and return_path_lint and native_kicad and design_lint_rule(rule_id="returns.pcb_contract_unconfigured")'
```

The native regression uses the tooling-owned four-DB9 common-return fault and
control schematics on digest-pinned KiCad 10.0.0, 10.0.5, and 10.0.8. Both
topologies prompt while no PCB contract exists; this demonstrates coverage
visibility rather than an assertion that the split fault is electrically
wrong. Project overrides can set the prompt to `off` or `block`, and exact
fingerprint ignores remain available.

### Review when no IC supply-range map is configured

`power.component_supply_range_map_unconfigured` prompts when the current
project policy has no `component_supply_voltage_range_map` and a fitted `U`/`IC`
has native `power_in` pins or an incomplete native pin inventory. The finding
includes the component, pins or inventory gaps, current policy path and digest,
and native-netlist digest. This default-`REVIEW` prompt asks whether the project
needs source-backed operating-range coverage; it does not choose voltage limits,
infer a rail, or claim the pin is electrically wrong.

Add a reviewed `component_supply_voltage_range_map` to state exact part and
pin ranges with source conditions. A present map suppresses this
configuration-only prompt. To review a partial map, enable the separate
`power.component_supply_range_map_coverage` and
`power.component_supply_range_pin_coverage` rules. Project policy can set this
prompt to `off` or `block`, and exact findings can be ignored with a reason.
Turning it off or ignoring it does not establish that a component's operating
range is known.

```sh
python -I -m pytest \
  tests/test_design_lint_supply_range_coverage_review.py \
  tests/test_design_lint_mcp_parity_supply_range_map.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.component_supply_range_map_unconfigured")'

python -I -m pytest tests/test_design_lint_architecture_supply_range_coverage.py \
  -m 'architecture and power_lint'
```

The exact-version native regression extends the synthetic component-rating
lane and runs with digest-pinned KiCad 10.0.0 and 10.0.5 using
`KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES=1`.

### Require fitted IC power outputs to be accounted for

Set `component_power_output_coverage` to `required` inside
`power_connectivity` when the project wants every fitted U/IC pin typed by
KiCad as `power_out` to have an authored source decision. Each connected
output must appear by exact pin in a `power_connectivity` source group. If an
output is not a board-rail source, add an exact pin reason under
`non_source_component_power_output_reasons`:

```json
{
  "power_connectivity": {
    "component_power_output_coverage": "required",
    "non_source_component_power_output_reasons": {
      "U7.4": "This diagnostic output is not a board supply source"
    }
  }
}
```

The project-authored reason is a disposition for a connected or open
`power_out` pin. A pin listed in a source group cannot also have a non-source
reason. DNP components are excluded. The check requires current native pin
number and electrical-type inventories for fitted U/IC references; absent or
stale coverage is reported as `NOT_CONFIGURED`, not as an inferred electrical
defect. The existing source/load connectivity check still compares every
declared source endpoint with its expected net.

This option is off by default and is source-bound to the project manifest,
checks, electrical requirements, and current native netlist. Retained evidence
replays the same comparison. Native `power_out` metadata can be incomplete or
incorrect, and the symbol can omit package pins; this check therefore verifies
coverage of KiCad's typed schematic pins, not regulator function, rail voltage,
PCB continuity, or physical connectivity.

```sh
KICAD_TEMPLATE_ROOT=/path/to/public-template python -I -m pytest \
  tests/test_power_connectivity_ic_output_coverage.py \
  tests/test_electrical_power_connectivity_ic_output_coverage_parity.py \
  -m 'design_lint and component_lint and power_lint'
```

The component-rating native acceptance lane also checks the mapped-output
fault and complete control on digest-pinned KiCad 10.0.0 and 10.0.5.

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
              "side_b_net": "VIN_FILTERED"
            }
          ]
        }
      ]
    }
  }
}
```

The map checks exact symbol and footprint identity, native pin inventory,
fitted state, and every declared pin's net. Ordered elements must form a
continuous chain with distinct nets. It does not check component value or
rating, infer whether the requirement applies, prove conduction or electrical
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

The example values are synthetic and are not design guidance. The check does
not choose a universal capacitor value, discover missing map entries, validate
the source requirement, apply tolerance or DC-bias derating, evaluate voltage
rating or transient response, check PCB placement, or prove copper/return-path
continuity. Pair it with the separate PCB decoupling and return-path checks
where those requirements apply.

### Review IC decoupling-map pin coverage

`power.ic_decoupling_map_pin_coverage` is an optional completeness prompt for
fitted `U`/`IC` components when the project has authored an `ic_decoupling_map`.
It compares mapped component identity and pin numbers with KiCad's native pin
inventory and electrical types. It prompts both when a mapped IC omits a native
`power_in` pin and when an unmapped fitted IC has native `power_in` pins.
Incomplete pin metadata, pin-inventory disagreement, or a stale component
identity also produces a review finding. Recognized return-function pins such
as `GND`, `VSS`, and `0V` are excluded even if a symbol classifies one as
`power_in`.

Enable this review for a project by adding the following rule override beside
its existing `ic_decoupling_map`:

```json
{
  "design_lint": {
    "rules": [
      {
        "rule_id": "power.ic_decoupling_map_pin_coverage",
        "mode": "review",
        "reason": "Review IC power-input coverage against native pin metadata"
      }
    ]
  }
}
```

The rule is off by default and requires an authored map to select this review
scope. Whole-component discovery relies on the shared `U`/`IC` reference
convention and exported `power_in` metadata; custom reference conventions and
missing electrical-type metadata are not discovered. The prompt does not claim
that a capacitor is required for every `power_in` pin; the project reviewer
decides whether to add a source-backed requirement or an exact documented
exception. A quiet result cannot prove that the symbol lists every physical
package pin, that the authored basis is correct, or that PCB placement, copper,
or return paths are adequate. Native fault/control coverage runs with
digest-pinned KiCad 10.0.0 and 10.0.5.

## Require mapped power-sequence dependencies

Use `design_lint.power_sequence_map` when an approved requirement says one
regulator's power-good signal must control another rail's enable pin. This is
an opt-in source-to-schematic comparison; it does not infer a sequence from
pin labels or device families. Keep the source document and page in each
`basis` field so reviewers can trace the requirement.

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
              "clearance_mm": 0.2,
              "courtyard_clearance_mm": 0.2,
              "via_clearance_mm": 0.2,
              "track_clearance_mm": 0.2,
              "zone_clearance_mm": 0.2,
              "board_edge_clearance_mm": 0.2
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
`clearance_mm`. For undrilled circles, ovals, rectangles, and rounded
rectangles, the pinned KiCad 10 geometry probe uses the smaller pad dimension
plus KiCad's resolved solder-mask expansion as the centered circular-tip fit.
That fit must meet `tip_diameter_mm + 2 * clearance_mm`. Custom and drilled
pads remain unproven and fail this configured fit check. The probe also
measures from the target pad center to the nearest fitted,
mask-layer-assigned pad on the same board side that belongs to a different net
or has no net. It compares this distance with
`tip_diameter_mm / 2 + clearance_mm`, rounded upward to the nearest nanometer.
The measured distance is rounded down to a nanometer so floating-point geometry
cannot make a marginal placement pass by rounding up.
For `approach_side: "either"`, at least one exposed side must meet the envelope;
a fixed side checks only that side. The native probe request and result are
retained and rechecked against the exact board, requirement, KiCad image, and
probe source.

`courtyard_clearance_mm` is an optional, separate requirement for the gap from
the target pad center to same-side, fitted component courtyard polygons. It
uses the circular tip radius plus the authored courtyard clearance. A nearby
fitted footprint with no same-side courtyard leaves that requirement
`NOT_RUN` when its native bounding box reaches the probe envelope. A courtyard
is a board-authored placement proxy, not proof of the component body's shape or
height, fixture access, approach angle, cover clearance, or physical probe
reach. This optional check requires native PCB snapshot schema v17 or newer.

`via_clearance_mm` is an optional, separate requirement for clearance to vias
on the selected outer copper side. Native KiCad evidence measures the nearest
different-net or unconnected via's effective copper shape from the target pad
center, after excluding same-net vias and vias tented on that side. It compares
the distance with the probe-tip radius plus the authored via clearance. This
check requires source-bound native PCB snapshot schema v18 or newer. Older
snapshots leave this requirement `NOT_RUN`.

`track_clearance_mm` is an optional, separate requirement for clearance to
foreign or unconnected track segments and arcs on the selected outer copper
side. Native KiCad evidence records the nearest track's UUID, net, geometry,
and distance from the target pad center. The comparison uses the probe-tip
radius plus the authored clearance and requires source-bound snapshot schema
v19 or newer. It conservatively measures track copper regardless of whether
solder mask covers it; it does not classify custom mask openings or zone
apertures. A pre-v19 snapshot leaves this requirement `NOT_RUN`.

`zone_clearance_mm` is an optional, separate requirement for clearance to
foreign or unconnected filled copper zones on the selected outer copper side.
The native probe refills zones, restores each filled island's outline and holes,
and records the nearest applicable island's zone UUID, layer, net, island index,
and distance from the target pad center. Same-net zones are excluded. The
comparison uses the probe-tip radius plus the authored clearance and requires
source-bound snapshot schema v20 or newer. This measures filled copper
regardless of solder-mask coverage; it does not infer mask openings from zone
configuration or arbitrary graphics. A pre-v20 snapshot leaves this
requirement `NOT_RUN`.

`board_edge_clearance_mm` is an optional, separate requirement for clearance
to native `Edge.Cuts` drawings, including internal cutouts. KiCad measures the
nearest drawing's effective shape from the target pad center; the check compares
that distance with the probe-tip radius plus the authored board-edge clearance.
It retains the nearest drawing UUID and requires source-bound snapshot schema
v21 with an explicit Edge.Cuts inventory. Missing or empty outline evidence
leaves this requirement `NOT_RUN`. This geometry screen does not validate that
the outline is closed or manufacturable, distinguish an outer perimeter from
an internal cutout, or prove a fixture's physical approach and reach. Projects
must author a reviewed threshold and basis; there is no universal clearance.

`drill_hole_clearance_mm` is an optional, separate requirement for openings
from fitted drilled pads and untented vias that reach the selected outer board
surface. It measures from the target pad center to the nearest retained native
effective hole shape, regardless of the hole's net, and compares that distance
with the probe-tip radius plus the authored clearance. This requires source-
bound native PCB schema v22 with explicit drill-hole and Edge.Cuts inventories
and per-surface measurements. DNP pads, tented vias, and holes that do not
reach the requested outer surface are excluded. Secondary or tertiary pad
drills and backdrilled or post-machined pad holes make capture unavailable;
older snapshots leave the requirement `NOT_RUN`. This screen does not model
probe angle, part bodies, fixtures, covers, or physical reach. Projects author
the threshold and basis; there is no universal clearance.

The synthetic native acceptance fixture exercises a fitted different-net pad,
a closer same-net pad, a closer DNP pad, a no-net obstacle, front-only access,
an undersize circular aperture, an exact-fit aperture with a mask contraction,
a rectangular target, a drilled target, untented front and back vias, an exact
via-clearance boundary, a same-net via decoy, and a nearby tented via that must
be excluded. Track cases include different-net segments, an exact-distance
boundary, a close same-net track control, and an unconnected arc. Zone cases
include front- and back-side one-nanometer-inside foreign-copper faults,
exact-distance boundaries, a close same-net zone decoy, and the clearance hole
around a target pad. Closer opposite-side zones verify layer filtering. Edge
cases include an exact outer-board boundary control and a one-nanometer-inside
internal-cutout fault. Drill-hole cases include circular non-plated openings
at the exact authored boundary and one nanometer inside it, plus plated oblong
1.0 by 0.5 mm slots with source-matched endpoint nets at the 500,001 nm
boundary and 500,000 nm fault. The native snapshot must retain each slot's UUID,
dimensions, oval shape, and front/back surface inventory. It checks
front/back/either-side behavior, exact aperture and clearance boundaries,
unsupported-shape reporting, expected faults, and repeatability across two
native loads. It also checks a nearby footprint with no courtyard plus exact
and failing measured courtyard boundaries. Package acceptance runs it against
the project's digest-pinned KiCad 10.0.0 and 10.0.5 images and retains the
request, snapshot, probe, and command receipt under ignored `build/ci/` output.

This is a bounded pad-aperture, pad-neighbor, via, track, filled-zone, Edge.Cuts,
and optional courtyard-proxy check. It skips DNP footprints and same-net neighbor
pads, vias, tracks, and zones. Via coverage is limited to native via objects
and their side-specific KiCad tenting state. Track and zone coverage measure
outer-layer copper even when the actual solder-mask state is unknown. The zone
check uses filled island outlines and holes, not the authored zone boundary.
These checks do not classify arbitrary mask graphics, and they do not prove
component-body height, fixtures, covers, probe reach, or manufacturing test
coverage. A passing result
describes only the configured geometry around the selected PCB pad. Review the
physical access path and first-article test separately.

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

## Review missing regulator passive-map coverage

`power.regulator_passive_topology_map_coverage_missing` runs only when a
project has a complete, source-bound adjustable-regulator feedback entry. If
the same regulator reference has no entry in
`regulator_passive_topology_map`, it asks the reviewer to check whether the
application needs an authored discrete-passive topology decision. The rule
does not infer that any passive is required. Adding an exact topology entry
clears this coverage prompt; the separate
`power.regulator_required_passive_topology_mismatch` rule then compares that
map with the native netlist. If no discrete-passive map applies, a project may
turn the rule off or ignore the exact finding with a reason.

Blocked, stale, incomplete, and out-of-range feedback evidence does not create
this prompt. Findings retain the feedback-requirement digest and current native
netlist digest so an ignore expires when the mapped requirement or source
changes. This review does not verify the feedback or passive basis against a
datasheet, establish regulator stability, or prove placement or PCB copper.

The focused synthetic and CLI/MCP regressions are:

```sh
.venv/bin/python -I -m pytest \
  tests/test_regulator_passive_map_coverage.py \
  tests/test_regulator_passive_map_coverage_parity.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.regulator_passive_topology_map_coverage_missing")'
```

The exact KiCad 10.0.0/10.0.5 native fault/control lane reuses the synthetic
regulator fixture and the
`KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES=1` switch:

```sh
KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_regulator_required_passives_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.regulator_passive_topology_map_coverage_missing")'
```

## Review a mapped capacitor hold-up estimate

`power.capacitor_hold_up_below_project_minimum` evaluates one exact,
project-mapped capacitor or an explicitly mapped parallel bank using native
schematic values and pin assignments. The project supplies each member's
PART_ID, value, symbol, footprint, two pins, and the common positive and return
nets, along with starting and minimum load voltages, maximum constant-current
load, and minimum hold-up time. The check reports source mismatches or a
nominal estimate below that limit. It supports explicit `mF` and `F` capacitor
values in addition to the existing `pF`, `nF`, and `uF` forms.

For example, two mapped 0.5 F capacitors in parallel and discharged from 5 V
to 3 V at no more than 1 A have a nominal ideal constant-current estimate of
2,000 ms. The rule can compare that value with a project-authored minimum. It
does not infer additional bank members from reference names or net similarity,
and it does not model tolerance, voltage-dependent capacitance, ESR, leakage,
load transients, charge current, lifetime, ratings, or the wider power path.
The result defaults to REVIEW and can be promoted or disabled through the
existing design-lint policy. A passing estimate does not qualify actual
hold-up or safety.

For example, the project policy can map two exact storage parts in parallel
and declare the operating screen explicitly:

```json
{
  "design_lint": {
    "capacitor_hold_up_map": {
      "basis": "Reviewed storage part and system hold-up requirement",
      "requirements": [
        {
          "id": "backup-rail",
          "basis": "Reviewed 5 V to 3 V discharge requirement",
          "capacitor_reference": "C1",
          "expected_value": "0.5F",
          "expected_symbol": "Device:C",
          "expected_footprint": "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
          "expected_part_id": "EDLC-0.5F",
          "positive_pin": "C1.1",
          "return_pin": "C1.2",
          "parallel_capacitors": [
            {
              "capacitor_reference": "C2",
              "expected_value": "0.5F",
              "expected_symbol": "Device:C",
              "expected_footprint": "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
              "expected_part_id": "EDLC-0.5F",
              "positive_pin": "C2.1",
              "return_pin": "C2.2"
            }
          ],
          "positive_net": "BACKUP_V",
          "return_net": "RETURN",
          "starting_voltage_v": 5.0,
          "minimum_load_voltage_v": 3.0,
          "maximum_load_current_ma": 1000.0,
          "minimum_hold_up_ms": 2000.0
        }
      ]
    }
  }
}
```

The primary capacitor and each `parallel_capacitors` member must be independently
reviewed and wired between the same authored positive and return nets. A missing,
DNP, misidentified, or miswired member remains reviewable; DNP members are not
included in the numeric estimate. This is structural example data, not an
approved component requirement. Replace the source, exact identities, nets, and
operating bounds with project-reviewed values. If the check is promoted to
`block`, the project owner must first approve how nominal capacitance, load
current, voltage window, and the omitted electrical effects apply to that design.

The project authors every operating assumption independently; the checker does
not infer storage intent from a reference designator, symbol, or net name. See
the LINT-308 and LINT-309 records in the [design lint backlog](DESIGN_LINT_BACKLOG.md), plus the
[synthetic native fixtures](../tests/fixtures/design_lint/capacitor-hold-up-native/README.md).

## Review high-capacitance series chains without visible cell shunts

`power.series_capacitor_balance_review` is an opt-in screening heuristic for
simple series chains of recognized, fitted two-pin capacitor symbols with
explicit values of at least 100 mF. It reports a chain when at least one cell
has no recognized fitted resistor directly spanning its terminal nets. The
100 mF cutoff only bounds this review prompt; it does not classify EDLC parts
or state that balancing is required. The rule defaults to `off`; enable it in
the project's `tests/contract.json` after reviewing the candidate pattern:

```json
{
  "design_lint": {
    "schema_version": "1",
    "rules": [
      {
        "rule_id": "power.series_capacitor_balance_review",
        "mode": "review",
        "reason": "Review large series-capacitor strings for the approved balance design"
      }
    ]
  }
}
```

Simple unbranched paths of two or more cells are in scope. Unknown or smaller
values, incomplete or ambiguous pin assignments, DNP cells, parallel cells,
branched topologies, and custom unrecognized capacitor symbols stay quiet.
Active or module-integrated balancing can be valid; document and review that
strategy before recording an exact-finding ignore. A visible resistor is only
topology evidence: the rule does not assess resistor sizing, voltage sharing,
charge current, inrush, hold-up, lifetime, placement, copper continuity, or
manufacturing readiness. It does not infer an electrical requirement from
reference text or connectivity.

The synthetic fault and passive-control schematics are source-hashed and
exported twice on digest-pinned KiCad 10.0.0 and 10.0.5 images. The CLI/MCP
parity fixture runs both adapters against the same synthetic source-bound
netlist:

```sh
.venv/bin/python -I -m pytest tests/test_series_storage_balance.py \
  tests/test_series_storage_balance_parity.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.series_capacitor_balance_review")'

KICAD_RUN_NATIVE_SERIES_STORAGE_BALANCE_FIXTURES=1 \
  .venv/bin/python -I -m pytest tests/test_series_storage_balance_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.series_capacitor_balance_review")'
```

See the [LINT-625 record][lint625-record] and the
[source-hashed synthetic fixtures][series-storage-fixtures].

## Review unscoped exposed-pad pin functions

The `pcb.explicit_thermal_pad_scope_unreviewed` rule prompts for review when a
fitted component with an assigned footprint has an exact exported pin function
of `EP`, `EPAD`, `EXPOSED PAD`, or `THERMAL PAD`, and the project has no exact
`reference.pad` entry for that pin in `design_lint.pcb_thermal_via_map`.
Matching ignores case and spaces, underscores, or hyphens between words. The
rule skips DNP components and components without an assigned footprint, and
only runs for PCB or PCB-only project kinds. An unknown project kind produces
no finding. It does not search arbitrary function substrings: for example,
`THERMAL_ALERT` does not match.

This is a review prompt that asks whether an independently reviewed thermal or
layout requirement applies. It does not claim that a pad needs vias, infer a
via count or geometry, or assess thermal performance. If no via requirement
applies, retain a reviewed exact fingerprint ignore or turn the rule off in
project policy. If a requirement does apply, map the exact pad and its
independent basis using the coverage contract below. The default mode is
`review`.
The synthetic native symbol-export fixture is documented in the
[thermal-pad scope fixture README](../tests/fixtures/design_lint/thermal-pad-scope/README.md).

## Review mapped thermal-pad via coverage

Use `design_lint.pcb_thermal_via_map` only when an independently reviewed
thermal or layout requirement identifies the exact PCB pad, footprint, net,
via layer spans, minimum via multiplicities, and maximum via-center distance
from that pad's native center. The values below are synthetic examples, not
thermal design guidance:

```json
{
  "design_lint": {
    "pcb_thermal_via_map": {
      "schema_version": "1",
      "basis": "Synthetic exposed-pad layout requirement",
      "requirements": [
        {
          "id": "synthetic-u1-thermal-pad",
          "basis": "Synthetic package-pad and stackup requirement",
          "pad": "U1.1",
          "footprint": "Package:QFN_Thermal",
          "net": "GND",
          "maximum_center_distance_um": 600,
          "required_layer_spans": [
            {
              "start_layer": "F.Cu",
              "end_layer": "B.Cu",
              "minimum_vias": 4
            }
          ]
        }
      ]
    }
  }
}
```

The check requires the exact fitted pad identity, expected net, copper stack,
native via membership in the pad's connectivity component, required layer
spans, and authored center-distance limit. A nearby unconnected via, a via on
the wrong layer span, or a connected via outside the authored radius does not
count. The default rule mode is `review`; a project can select `block` or `off`
with its ordinary rule override.
The mapped-pad native board fixture is described in the
[thermal-via fixture README](../kicad_tooling/hwrepo/fixtures/pcb-thermal-via-pad-README.md).

This is geometry and connectivity coverage only. It does not prove that a via
lies within the pad's copper shape, estimate thermal resistance or temperature,
validate solderability, or establish thermal adequacy or fabrication readiness.
The project owner must provide and review the independent requirement basis.

## Review a project-authored PCB fiducial minimum

Use `design_lint.pcb_fiducial_map` when a reviewed assembly requirement specifies
a board-level minimum and the exact KiCad footprint identities that represent
fiducials. The following example is synthetic; it does not prescribe a count
or placement:

```json
{
  "design_lint": {
    "pcb_fiducial_map": {
      "schema_version": "1",
      "requirements": [
        {
          "id": "synthetic-board-fiducials",
          "basis": "Synthetic assembly drawing requirement, revision 1",
          "minimum_count": 3,
          "accepted_footprints": ["Fiducial:Fiducial_1mm_Mask2mm"],
          "side": "front"
        }
      ]
    }
  }
}
```

The check counts fitted native PCB footprints whose complete library
identifier exactly matches an authored entry, ignoring case. It applies
`front`, `back`, or `either` to the board side. Use separate requirements
when the front and back have different minima. DNP footprints and other
footprint identities do not count. Without a map, the rule is not requested;
with a map, it defaults to `review`, and project policy can choose `block`,
`off`, or an exact fingerprint ignore.

Evidence is bound to the board hash, native footprint snapshot, project
netlist, KiCad version, image, and probe digest. This is a count screen only.
It does not inspect panel fiducials, pad or solder-mask geometry, vision
performance, placement tolerance, assembly setup, or manufacturing suitability.
Review the actual board and assembly requirements before approving a build.

[kicad-pcb-parser-100]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.0/pcbnew/pcb_io/kicad_sexpr/pcb_io_kicad_sexpr_parser.cpp
[kicad-pcb-parser-105]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/pcb_io/kicad_sexpr/pcb_io_kicad_sexpr_parser.cpp
[kicad-netclass-name-parser]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/common/project/net_settings.cpp#L115-120
[kicad-netclass-name-loader]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/common/project/net_settings.cpp#L187-199
[kicad-netclass-numeric-conversion]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/common/project/net_settings.cpp#L39-45
[kicad-netclass-numeric-fields]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.8/common/project/net_settings.cpp#L127-149
[kicad-board-lint-duplicate-pad]: https://github.com/94xhn/kicad-board-lint/tree/3296d711b9d9b0d6c724cb3b4e404202ca0a13c4
[duplicate-pad-conflict-fixture]: ../tests/fixtures/design_lint/pcb-duplicate-pad-net-conflict/README.md
[lint448-track-angle]: DESIGN_LINT_BACKLOG.md#lint-448--review-project-authored-per-net-track-angle-drc-coverage
[track-angle-fixture]: ../tests/fixtures/design_lint/pcb-track-angle/README.md
[lint625-record]: DESIGN_LINT_BACKLOG.md#lint-625--review-high-capacitance-series-cell-balance-coverage
[lint-667-web]: DESIGN_LINT_BACKLOG.md#lint-667--check-authored-solder-mask-minimum-web-coverage
[lint-668-unconfigured]: DESIGN_LINT_BACKLOG.md#lint-668--prompt-for-an-unconfigured-solder-mask-minimum-web-decision
[series-storage-fixtures]: ../tests/fixtures/design_lint/series-storage-balance-native/README.md

[serial-connector-rail-fixture]:
  ../tests/fixtures/design_lint/serial-connector-signal-named-rail-native/README.md
[arm-jtag-signals]: https://documentation-service.arm.com/static/5f900a61f86e16515cdc0610
[arm-swd-signals]: https://documentation-service.arm.com/static/5f900abff86e16515cdc063b
[arm-coresight-swo]: https://documentation-service.arm.com/static/63a03a981d698c4dc521ca77
[arm-cortex-debug-connector]: https://documentation-service.arm.com/static/5fce6c49e167456a35b36af1
[i2c-spec]: https://www.nxp.com/docs/en/user-guide/UM10204.pdf
[i2c-connector-bridge-fixture]:
  ../tests/fixtures/design_lint/i2c-sda-scl-connector-resistive-bridge/README.md
