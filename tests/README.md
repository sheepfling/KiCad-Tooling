# Tooling regression tests

Install the [development environment](../README.md#development-check) before running these tests.
It uses `python -m pip install -e '.[dev,cad,fabrication_connectivity]'` from
this tooling checkout in an active virtual environment; the project-facing
extras alone do not install Ruff, Pyright or package build tools.
The shared Python regression suite belongs to this repository. Board contracts,
firmware checks, and product integration tests remain in their project repository.
The [Alphus quality checks](../docs/ALPHUS_QUALITY_GATES.md) document the
advisory analysis available alongside the test suite.
Pytest is the canonical test runner. Write new tests as `test_*` functions using
plain `assert`, pytest fixtures, and parametrization where they clarify cases.
Do not add new `unittest.TestCase` tests. Existing `TestCase` tests remain
supported while we migrate the suite incrementally, prioritizing lint and
verification coverage. Convert the touched regression tests to pytest functions
when extending a legacy suite. `unittest.mock` remains useful with pytest.

The exact SPI chip-select resistor-array fault/control topology and source
hashes are recorded in the
[SPI array fixture README](fixtures/design_lint/spi-bias-array-native/README.md).
The reset/enable/boot input array has its own
[control-input array fixture README](fixtures/design_lint/control-input-array-native/README.md).

The schematic-to-PCB pad-net native fault and control are synthetic tooling
fixtures; their source boundary and pinned hashes are recorded in the
[fixture README](fixtures/design_lint/schematic-pcb-pad-net/README.md).
The named connector supply/return pin fault and control are also synthetic
tooling fixtures; their source boundary and pinned hashes are recorded in the
[connector pin fixture README](fixtures/design_lint/unconnected-named-connector-pins/README.md).
Additional synthetic native fixtures record the
[connector power-input comparison](fixtures/design_lint/connector-footprint-same-voltage-power-input-native/README.md),
[differential-pair edge clearance](fixtures/design_lint/differential-pair-edge-clearance/README.md),
[custom-rule text variables](fixtures/design_lint/drc-text-variables/README.md), and
[custom DRC layer references](fixtures/design_lint/pcb-dru-layer-reference/README.md),
[native clearance clamp](fixtures/design_lint/drc-clearance-clamp/README.md).

Select custom DRC layer-name review and its CLI/MCP parity case with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_pcb_dru_layer_reference.py \
  tests/test_design_lint_mcp_parity_pcb_dru_layer_reference.py \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.custom_drc_layer_reference")'
```

Run the exact KiCad 10.0.8 Docker fault/control lane separately with
`KICAD_RUN_NATIVE_PCB_FIXTURES=1` and the same rule selector, adding
`tests/test_pcb_dru_layer_reference_native.py` and the `native_kicad` marker.
The non-connector named supply/return-pin faults and assigned control have a separate
[component pin fixture README](fixtures/design_lint/unconnected-named-component-pins/README.md) and
a focused native lane per rule.
The named peer power-input assignment-divergence fault and control are synthetic tooling
fixtures; their source boundary and pinned hashes are recorded in the
[peer power-input fixture README](fixtures/design_lint/named-peer-power-input-divergence/README.md).
The generic USB data-pair connector review fault and control are tooling-owned synthetic
fixtures, with their source boundary and pinned hashes recorded in the
[USB connector-pair fixture README](fixtures/design_lint/usb-generic-connector-native/README.md).
The generic I2C connector-pair review uses separate tooling-owned synthetic
fault and named-role control schematics, with their source boundary and pinned
hashes recorded in the
[I2C connector-pair fixture README](fixtures/design_lint/i2c-generic-connector-native/README.md).
Mapped supply and signal contacts sharing one schematic net have a focused
review selector and source-hashed native fault/control fixtures:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_supply_signal_share.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_signal_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_supply_signal_share_net")'
```

Mapped supply/return shared-net checks use the same focused native lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_supply_return_share.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_supply_return_share_net")'
```

Mapped supply/shield shared-net review uses the same source-matched coverage and
exact native fixture lane. Select it with
`design_lint_rule(rule_id="connector.mapped_supply_shield_share_net")`.

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_supply_shield_sharing.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_supply_shield_share_net")'
```

Mapped return/shield shared-net review uses complete source-matched coverage
and the exact native connector fixture lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_return_shield_sharing.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_return_shield_share_net")'
```

Run the native Docker exports separately with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`. Fixture source hashes and limitations
are in the
[mapped supply/signal fixture README](fixtures/design_lint/mapped-supply-signal-share/README.md).

Same-domain supply contacts split across two nets on one connector use the
same source-matched coverage and exact native fixture lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_same_domain_supply_split.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_same_domain_supply_split_nets")'
```

Run exact native exports separately with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`.

Same-domain return contacts split across native nets on one connector use the
same source-matched coverage and exact native fixture lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_same_domain_return_split.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_same_domain_return_split_nets")'
```

Run exact native exports with `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`.

Distinct source-mapped return domains assigned to one native net have a
separate review selector and use the same tooling-owned native connector
fault/control lane:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_return_domains_share_net.py \
  tests/test_design_lint_mcp_parity_mapped_contact_sharing.py \
  tests/test_connector_mapped_supply_return_share_native_fixture_lane.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_return_domains_share_net")'
```

Set `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` to execute the exact Docker
exports on the pinned KiCad versions.

Named mapped peer returns can use different meaningful native pin labels and
still share an explicitly reviewed return scope and voltage domain. Select
the scoped rule slice with:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_return_split.py \
  tests/test_design_lint_mcp_parity_mapped_peer_return_split.py \
  tests/test_connector_mapped_named_peer_return_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_named_peer_return_split_nets")'
```

Run its source-hashed native fault and common-net control with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`. Source ownership and limitations are
documented in the
[fixture README](fixtures/design_lint/mapped-named-peer-return-native/README.md).

Named mapped peer supplies with distinct native pin functions use a separate
review rule. It requires a current reviewed supply comparison group for every
mapped supply participant in the voltage domain, and it suppresses contacts
already covered by the generic peer-pin check:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_supply_split.py \
  tests/test_design_lint_mcp_parity_mapped_peer_supply_split.py \
  tests/test_connector_mapped_named_peer_supply_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and power_lint and design_lint_rule(rule_id="connector.mapped_named_peer_supply_split_nets")'
```

Run exact native fault and common-net control exports with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1`. The tooling-owned source boundary,
SHA-256 values, and limitations are in the
[peer-supply fixture README](fixtures/design_lint/mapped-named-peer-supply-native/README.md).

Named mapped peer signals use the corresponding scoped review when complete
connector maps agree on an interface signal, voltage domain, and reviewed peer
group but assign separate native nets. The map labels set review scope only;
they do not require commoning. Its synthetic fault/control, CLI/MCP parity,
and exact-version native checks are:

```sh
.venv/bin/python -I -m pytest -q \
  tests/test_connector_mapped_named_peer_signal_split.py \
  tests/test_design_lint_mcp_parity_reviewed_peer_signal_split.py \
  tests/test_connector_mapped_named_peer_signal_split_native.py \
  -m 'design_lint and connector_lint and interface_lint and design_lint_rule(rule_id="connector.mapped_named_peer_signal_split_nets")'
```

Enable `KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` for KiCad 10.0.0 and 10.0.5
Docker exports. Synthetic source details and hashes are in the
[peer-signal fixture README](fixtures/design_lint/mapped-named-peer-signal-native/README.md).

The low-equivalent I2C resistance rule also has synthetic native fault/control schematics
for an exact 1 kΩ boundary and a 750 Ω finding; source hashes and limits are in the
[fixture README](fixtures/design_lint/i2c-low-equivalent-resistance-native/README.md).
The all-open named peer power-input fault and control are separate synthetic tooling fixtures;
their source boundary and pinned hashes are recorded in the
[all-open peer power-input fixture README](fixtures/design_lint/named-peer-power-input-all-open/README.md).
The schematic wire/body pin-endpoint review candidate and clear control are recorded in the
[body pin-endpoint fixture README](fixtures/design_lint/schematic-body-pin-endpoints/README.md).
Native footprint-alias review fixtures also cover named power-input and power-output pins,
named signal-input and signal-output pins, and named-signal assignment divergence. Their
individual READMEs describe the synthetic fault/control topology and pinned source hashes:
[power input](fixtures/design_lint/connector-footprint-named-power-input-native/README.md),
[power output](fixtures/design_lint/connector-footprint-named-power-output-native/README.md),
[signal input](fixtures/design_lint/connector-footprint-named-signal-input-native/README.md),
[signal output](fixtures/design_lint/connector-footprint-named-signal-output-native/README.md),
and
[signal assignment divergence](fixtures/design_lint/connector-footprint-named-signal-divergence-native/README.md).
Named connector power-output peer tests can be selected independently; the native case uses
tooling-owned aliases and digest-pinned KiCad fixtures:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="connector.peer_power_output_named_all_open")' \
  tests/test_design_lint_connector_named_power_output_peers.py \
  tests/test_design_lint_mcp_parity_connector_named_power_peers.py \
  tests/test_connector_named_power_output_native_fixture_lane.py
```

Fully assigned named power-output aliases on distinct nets have a separate
review selector and synthetic/native regression module:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="connector.peer_power_output_named_assignment_divergence")' \
  tests/test_design_lint_connector_named_power_output_divergence.py \
  tests/test_design_lint_mcp_parity_connector_named_power_peers.py \
  tests/test_connector_named_power_output_native_fixture_lane.py
```

Fully assigned named power-input aliases on distinct nets have a parallel
review selector and synthetic/native regression module:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="connector.peer_power_input_named_assignment_divergence")' \
  tests/test_design_lint_connector_named_power_input_divergence.py \
  tests/test_design_lint_mcp_parity_connector_named_power_peers.py \
  tests/test_connector_named_power_input_native_fixture_lane.py
```

The suite uses a separate public template checkout for its reference examples.
Set `KICAD_TEMPLATE_ROOT` to that checkout, then run from the tooling repository:

```sh
export KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template
python -I -B -m pytest -q
```

For PowerShell, set the variable with
`$env:KICAD_TEMPLATE_ROOT = "C:\path\to\KiCad-Team-Workflow-Template"`.

Pytest collection does not copy or resolve that checkout. A marker-filtered
selection can therefore collect while the variable is unset; selected tests
that use the shared reference root still require the public checkout.
Run one module with `python -I -B -m pytest -q tests/test_product.py`.

Focused runs use registered markers. `tests/design_lint_test_markers.py`
assembles theme-owned marker registries, including the interface registry in
`tests/design_lint_interface_test_markers.py`. Areas can overlap when a fixture
checks more than one concern. Active rule fixture references in the catalog also attach a
`design_lint_rule(rule_id=...)` marker, so one rule's fault, control,
metamorphic, CLI/MCP, and native cases can be selected together. Execution-cost
markers live in `tests/execution_test_markers.py`; mixed modules mark only the
test functions that actually run the exact native tool:

JTAG TDO output sharing has a focused review-rule selector and an opt-in native
Docker lane for repeatable fault/control exports:

```sh
.venv/bin/python -I -m pytest tests/test_jtag_tdo_output_sharing.py \
  tests/test_design_lint_mcp_parity_jtag_tdo_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_tdo_outputs_share_net")'

KICAD_RUN_NATIVE_JTAG_TDO_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_jtag_tdo_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_tdo_outputs_share_net")'
```

JTAG TDI/TDO same-net review has focused synthetic, CLI/MCP parity,
architecture, and exact-version native fault/control selectors:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -m pytest tests/test_jtag_data_same_net.py \
  tests/test_design_lint_mcp_parity_jtag_data_same_net.py \
  tests/test_design_lint_architecture_jtag_data_same_net.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.jtag_tdi_tdo_same_net")'

KICAD_RUN_NATIVE_JTAG_DATA_SAME_NET_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_jtag_data_same_net_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.jtag_tdi_tdo_same_net")'
```

JTAG TCK/TMS same-net review has focused synthetic, CLI/MCP parity,
architecture, and exact-version native fault/control selectors:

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

The BJT base-drive review has synthetic rule/policy tests and an exact-version
native source-export lane. Its native cases use only tooling-owned schematics:
direct NPN/PNP drive faults and a series-resistor control.

USB-C controller CC1/CC2 assignment has focused synthetic fault/control tests
and digest-pinned native exports for KiCad 10.0.0 and 10.0.5. The fixture leaves
U1.1 (CC1) open in the fault case and assigns both CC pins in the control:

```sh
.venv/bin/python -I -m pytest -q tests/test_usb_c_cc_unconnected_pin.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_c_unconnected_cc_pin")'

KICAD_RUN_NATIVE_USB_C_CC_UNCONNECTED_FIXTURES=1 \
  .venv/bin/python -I -m pytest -q tests/test_usb_c_cc_unconnected_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.usb_c_unconnected_cc_pin")'
```

```sh
.venv/bin/python -I -B -m pytest -q tests/test_bjt_base_drive.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.bjt_base_direct_drive")'
KICAD_RUN_NATIVE_COMPONENT_BASE_DRIVE_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q tests/test_bjt_base_drive_native_fixture.py \
  -m 'design_lint and design_lint_rule(rule_id="component.bjt_base_direct_drive")'
```

The repeated signal-pin review is opt-in. Its typed netlist tests cover policy,
fault/control, exclusions, and determinism; its digest-pinned native lane checks
KiCad's extracted pin functions and assignments on 10.0.0 and 10.0.5. Select
the fast cases with:

```sh
.venv/bin/python -I -B -m pytest -q tests/test_component_repeated_signal_pins.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.repeated_signal_pin_assignment_divergence")'
```

Run only its exact native cases with:

```sh
KICAD_RUN_NATIVE_COMPONENT_REPEATED_SIGNAL_PIN_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q tests/test_component_repeated_signal_pins.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.repeated_signal_pin_assignment_divergence")'
```

The adjacent open-member heuristic has a separate focused suite and exact
native fixture switch:

```sh
.venv/bin/python -I -B -m pytest -q tests/test_component_repeated_signal_pin_unassigned.py \
  -m 'design_lint and component_lint and design_lint_rule(rule_id="component.repeated_signal_pin_unassigned")'
```

```sh
KICAD_RUN_NATIVE_COMPONENT_REPEATED_SIGNAL_PIN_UNASSIGNED_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q tests/test_component_repeated_signal_pin_unassigned.py \
  -m 'design_lint and component_lint and native_kicad and design_lint_rule(rule_id="component.repeated_signal_pin_unassigned")'
```

The source-bound contract-coach tests are split by inspection/reporting and
capture/runner behavior. Select them without running unrelated tests with:

```sh
.venv/bin/python -I -B -m pytest -q -m 'design_lint and evidence_lint and slow' \
  tests/test_contract_coach_evidence.py tests/test_contract_coach_capture.py \
  --durations=10
```

```sh
python -I -B -m pytest -q -m \
  "design_lint and not native_kicad and not slow and not template_checkout" \
  --durations=20
python -I -B -m pytest -q -m "schematic_lint and not native_kicad and not slow"
python -I -B -m pytest -q -m "connector_lint and not native_kicad and not slow"
python -I -B -m pytest -q -m "return_path_lint and not native_kicad and not slow"
python -I -B -m pytest -q tests/test_design_lint_numbered_returns.py \
  -m "design_lint and connector_lint and return_path_lint"
python -I -B -m pytest -q -m "design_lint and connector_lint" \
  tests/test_electrical_connector_pin_contracts.py
python -I -B -m pytest -q -m \
  'design_lint_rule(rule_id="power.pin_function_net_role_conflict")'
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and power_lint and component_lint and not slow" \
  tests/test_power_pin_net_roles.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and power_lint and native_kicad" \
  tests/test_power_sequence_native_fixture_lane.py
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and power_lint and parity_lint and slow" \
  tests/test_design_lint_mcp_parity_power_pin_roles.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and power_lint and native_kicad" \
  tests/test_power_pin_net_role_native_fixture_lane.py
python -I -B -m pytest -q -m "design_lint and return_path_lint" \
  tests/test_electrical_return_contracts.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and connector_lint and return_path_lint and native_kicad" \
  tests/test_ci_hosted_connector_returns.py
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="connector.unconnected_supply_pin")' \
  tests/test_ci_hosted_connector_returns.py
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="connector.unconnected_return_pin")' \
  tests/test_ci_hosted_connector_returns.py
KICAD_RUN_NATIVE_COMPONENT_NAMED_SUPPLY_PIN_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.unconnected_supply_pin")' \
  tests/test_component_named_supply_pin_native_fixture_lane.py
KICAD_RUN_NATIVE_COMPONENT_NAMED_RETURN_PIN_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.unconnected_return_pin")' \
  tests/test_component_named_return_pin_native_fixture_lane.py
python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.peer_power_input_assignment_divergence")' \
  tests/test_component_peer_power_input_divergence.py \
  tests/test_component_peer_power_input_native_fixture_lane.py \
  tests/test_peer_power_assignment_cli_mcp.py
python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.peer_power_input_open_assignment")' \
  tests/test_component_peer_power_input_divergence.py \
  tests/test_component_peer_power_input_native_fixture_lane.py \
  tests/test_peer_power_assignment_cli_mcp.py
python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.peer_power_input_named_assignment_divergence")' \
  tests/test_component_named_peer_power_input_divergence.py \
  tests/test_component_peer_power_input_native_fixture_lane.py \
  tests/test_peer_power_assignment_cli_mcp.py
python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="component.peer_power_input_named_all_open")' \
  tests/test_component_named_peer_power_input_all_open.py \
  tests/test_component_named_peer_power_input_all_open_native.py \
  tests/test_peer_power_assignment_cli_mcp.py
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and component_lint and power_lint and slow" \
  tests/test_design_lint_determinism_power_input_peers.py
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="net.numbered_returns")' \
  tests/test_numbered_return_native_fixture_lane.py
KICAD_RUN_NATIVE_DB9_RETURN_CONTRACT_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.repeated_pin_function")' \
  tests/test_native_db9_return_contracts.py
# This lane repeats ERC as well: the split-return fault is lint REVIEW with zero ERC errors.
# DB9 native coverage: pinned KiCad 10.0.0, 10.0.5, and 10.0.8 images.
KICAD_RUN_NATIVE_DB9_RETURN_CONTRACT_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and connector_lint and return_path_lint and design_lint_rule(rule_id="connector.no_connected_return")' \
  tests/test_connector_no_return_native_fixture_lane.py
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and (design_lint_rule(rule_id="connector.repeated_pin_function") or evidence_lint or parity_lint)' \
  tests/test_design_lint_connector_compound_supply.py \
  tests/test_connector_peer_candidate_evidence.py \
  tests/test_design_lint_mcp_parity_connector_compound_supply_evidence.py
python -I -B -m pytest -q -m "pcb_lint and not native_kicad and not slow"
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint" \
  tests/test_pcb_population_mismatch.py tests/test_pcb_component_inventory_mcp_parity.py
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.schematic_pcb_pad_net_mismatch")'
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="pcb.schematic_pcb_dnp_mismatch") and not native_kicad and not slow'
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.board_only_footprint")' \
  tests/test_pcb_board_only_footprints.py tests/test_pcb_component_inventory_mcp_parity.py
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and pcb_lint and design_lint_rule(rule_id="pcb.required_fitted_reference")' \
  tests/test_pcb_required_fitted_reference.py tests/test_pcb_required_fitted_reference_variants.py \
  tests/test_pcb_component_inventory_mcp_parity.py \
  tests/test_pcb_component_inventory_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="pcb.required_fitted_reference") and native_kicad' \
  tests/test_pcb_variant_population_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="pcb.schematic_pcb_dnp_mismatch") and native_kicad' \
  tests/test_pcb_component_inventory_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="pcb.schematic_pcb_dnp_mismatch") and native_kicad' \
  tests/test_pcb_variant_population_native_fixture_lane.py
# The named-variant lane uses fixed synthetic boards and checks both mismatch
# directions, a fitted control, and fail-closed handling when the board variant
# is absent.
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and pcb_lint and native_kicad and design_lint_rule(rule_id="pcb.schematic_pcb_pad_net_mismatch")' \
  tests/test_pcb_schematic_pad_net_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint" \
  tests/test_pcb_access_fixture_lane.py tests/test_ci_hosted_pcb_fixture_schedule.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and native_kicad" \
  tests/test_pcb_access_native_fixture_lane.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_serial_participants.py tests/test_serial_participant_net_labels.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_electrical_i2c_contracts.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q \
  -m "design_lint and interface_lint and parity_lint" \
  tests/test_electrical_usb_c_parity.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_i2c_peer_reference_review.py tests/test_spi_peer_reference_review.py \
  tests/test_can_peer_reference_review.py tests/test_can_peer_reference_architecture.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_rs485_peer_reference_review.py tests/test_rs485_peer_reference_architecture.py
python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.serial_peer_reference_review")' \
  tests/test_serial_peer_reference_multichannel.py
KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.serial_peer_reference_review")' \
  tests/test_ci_hosted_digital_peer_serial.py
python -I -B -m pytest -q -m "architecture and design_lint and interface_lint" \
  tests/test_spi_peer_reference_architecture.py
KICAD_RUN_NATIVE_I2C_PEER_REFERENCE_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.i2c_peer_reference_review")' \
  tests/test_i2c_peer_reference_native_fixture_lane.py
KICAD_RUN_NATIVE_I2C_ADDRESS_MAP_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="bus.i2c_address_collision")' \
  tests/test_i2c_address_map_native_fixture_lane.py
KICAD_RUN_NATIVE_I2C_ADDRESS_MAP_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="bus.i2c_address_mismatch")' \
  tests/test_i2c_address_map_native_fixture_lane.py
KICAD_RUN_NATIVE_I2C_ADDRESS_MAP_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="bus.i2c_unmapped_responder")' \
  tests/test_i2c_address_map_native_fixture_lane.py
KICAD_RUN_NATIVE_SPI_PEER_REFERENCE_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.spi_peer_reference_review")' \
  tests/test_spi_peer_reference_native_fixture_lane.py
KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_can_native_fixture_lanes.py::test_native_can_peer_reference_fault_and_control
KICAD_RUN_NATIVE_RS485_PEER_REFERENCE_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_rs485_peer_reference_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "design_lint and interface_lint and parity_lint" \
  tests/test_design_lint_mcp_parity_i2c.py::test_i2c_peer_reference_review_cli_mcp_parity \
  tests/test_design_lint_mcp_parity_can_reference.py \
  tests/test_design_lint_mcp_parity_rs485_reference.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and parity_lint and design_lint_rule(rule_id="bus.i2c_peer_reference_review")' \
  -k split-reference-review tests/test_design_lint_mcp_parity_i2c.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and parity_lint and design_lint_rule(rule_id="bus.spi_peer_reference_review")' \
  -k split-peer-returns-review tests/test_design_lint_mcp_parity_spi_reference.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_electrical_spi_contracts.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_electrical_serial_contracts.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_electrical_can_termination.py tests/test_electrical_rs485_contract.py
python -I -B -m pytest -q -m "design_lint and power_lint" \
  tests/test_electrical_power_connectivity.py
python -I -B -m pytest -q tests/test_regulator_feedback.py \
  -m 'design_lint and power_lint'
KICAD_RUN_NATIVE_REGULATOR_FEEDBACK_FIXTURES=1 \
  python -I -B -m pytest -q tests/test_regulator_feedback_native_fixture.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.regulator_feedback_mismatch")'
python -I -B -m pytest -q tests/test_power_sequences.py \
  -m 'design_lint and power_lint'
python -I -B -m pytest -q tests/test_power_sequences.py \
  -m 'design_lint and power_lint' -k 'missing_net_identity and open-enable'
python -I -B -m pytest -q tests/test_power_paths.py \
  -m 'design_lint and power_lint'
python -I -B -m pytest -q tests/test_power_paths.py \
  -m 'design_lint and power_lint' -k 'missing_endpoint and open-source'
python -I -B -m pytest -q \
  -m 'design_lint_rule(rule_id="power.regulator_feedback_mismatch")'
KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES=1 \
  python -I -B -m pytest -q tests/test_regulator_required_passives_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.regulator_required_passive_topology_mismatch")'
python -I -B -m pytest -q tests/test_regulator_passive_pin_roles.py \
  tests/test_regulator_required_passives_parity.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.regulator_pin_role_mismatch")'
KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES=1 \
  python -I -B -m pytest -q tests/test_regulator_passive_pin_roles_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.regulator_pin_role_mismatch")'
KICAD_RUN_NATIVE_REGULATOR_SUPPORT_PIN_ROLE_FIXTURES=1 \
  python -I -B -m pytest -q tests/test_regulator_support_pin_roles_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.regulator_support_pin_role_mismatch")'
python -I -B -m pytest -q tests/test_regulator_support_pin_net_map.py \
  -m 'design_lint and power_lint and design_lint_rule(rule_id="power.regulator_support_pin_net_mismatch")'
KICAD_RUN_NATIVE_REGULATOR_SUPPORT_PIN_NET_FIXTURES=1 \
  python -I -B -m pytest -q tests/test_regulator_support_pin_net_native_fixture.py \
  -m 'design_lint and power_lint and native_kicad and design_lint_rule(rule_id="power.regulator_support_pin_net_mismatch")'
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "component_lint and evidence_lint and template_checkout" \
  tests/test_electrical_component_evidence.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "connector_lint and evidence_lint and template_checkout" \
  tests/test_electrical_connector_evidence.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "return_path_lint and evidence_lint and template_checkout" \
  tests/test_electrical_pcb_return_evidence.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "pcb_lint and evidence_lint and template_checkout" \
  tests/test_electrical_test_access_evidence.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Team-Workflow-Template \
  python -I -B -m pytest -q -m "evidence_lint and template_checkout" \
  tests/test_electrical_evidence.py tests/test_electrical_digital_peer_evidence.py
KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_ci_hosted_digital_peer_spi.py tests/test_ci_hosted_digital_peer_serial.py
KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and component_lint and power_lint and native_kicad" \
  tests/test_ci_hosted_component_peer_power.py
python -I -B -m pytest -q -m "design_lint and interface_lint" \
  tests/test_external_protection_contract.py tests/test_external_protection_review.py \
  tests/test_external_protection_capacitance.py
python -I -B -m pytest -q -m "design_lint and power_lint" \
  tests/test_power_sequences.py tests/test_power_sequence_cycles.py
python -I -B -m pytest -q -m architecture
python -I -B -m pytest -q -m "design_lint and template_checkout" --durations=20
python -I -B -m pytest -q -m native_kicad
python -I -B -m pytest -q -m "evidence_lint and native_kicad" \
  tests/test_empty_netlist_evidence_native_fixture_lane.py
KICAD_RUN_NATIVE_I2C_PULLUP_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_i2c_pullup_native_fixture_lane.py
KICAD_RUN_NATIVE_CAN_TERMINATION_FIXTURES=1 \
KICAD_RUN_NATIVE_CAN_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_can_native_fixture_lanes.py
KICAD_RUN_NATIVE_CAN_TERMINATION_FIXTURES=1 python -I -B -m pytest -q \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.can_missing_termination")' \
  tests/test_can_native_fixture_lanes.py -k can_termination_heuristics
KICAD_RUN_NATIVE_SERIAL_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_serial_peer_native_fixture_lane.py
KICAD_RUN_NATIVE_IC_RAIL_CAPACITOR_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and power_lint and native_kicad" \
  tests/test_ic_rail_capacitor_native_fixture_lane.py
KICAD_RUN_NATIVE_SERIAL_PEER_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and return_path_lint and native_kicad" \
  tests/test_serial_reference_bond_native_fixture_lane.py
python -I -B -m pytest -q tests/test_rc_filters.py -k disconnected-capacitor-return
python -I -B -m pytest -q tests/test_power_input_source_paths.py -k jumper
python -I -B -m pytest -q tests/test_digital_peer_spi_voltage_fixture_lane.py -k translator
```

The synthetic design-lint gate in one-command verification can be run with:

```sh
python -I -B -m pytest -q \
  -m "design_lint and connector_lint and template_checkout" \
tests/test_verify_design_lint.py
```

Shared synthetic CLI/MCP report and native-snapshot inputs are documented in
the [parity fixture record](fixtures/design_lint/mcp-parity/README.md).

## Synthetic fixture records

These notes identify the separate fixture inputs used by focused suites:

- [SuperSpeed fixture record](fixtures/design_lint/usb-superspeed-peer-reference-native/README.md)
- [Power-pin net-role native fault and control](fixtures/design_lint/power-pin-net-role-native/README.md)
- [Multi-bus contract parity netlist](fixtures/electrical/multi-bus-contract-parity/README.md)
- [Release-contract evidence netlist](fixtures/electrical/release-contract-evidence/README.md)
- [PCB access probe snapshot](fixtures/pcb-access-probe/README.md)
- [Pinned STM32 cohort parser comparison](fixtures/design_lint/cohort-stm32-pin-checker/README.md)

The first command runs the portable, non-slow design-lint group that is
self-contained. Tests that need the public template checkout carry the
`template_checkout` marker and use the separate command after setting
`KICAD_TEMPLATE_ROOT`. The area
markers select schematic, component, connector, interface, power, evidence,
PCB, return-path, or parity regressions; combine them with `-k` to select a test or
parametrized fault/control case. `native_kicad` selects exact-version fixtures and still
requires each fixture's documented version and environment settings. Markers
narrow local runs; the package acceptance gate continues to run the complete
suite. Add each new lint test module to its corresponding theme registry;
`tests/conftest.py` applies those markers and keeps it in both the focused area
and the portable `design_lint` selection.
External cohort source comparisons use the opt-in `cohort_trial` marker and run
only when their pinned source checkout is supplied through the documented
environment variable.

Hosted PCB geometry acceptance is split by theme; for example, run only the
synthetic decoupling placement or return-via checks with:

```sh
python -I -B -m pytest -q -m "design_lint and pcb_lint" \
  tests/test_pcb_decoupling.py tests/test_pcb_decoupling_return_vias.py
```

The schematic-to-PCB component inventory review checks missing placements and
exact footprint-ID differences. It has a fast synthetic/parity slice and
exact-version native source-bound fixtures:

```sh
.venv/bin/python -I -B -m pytest -q -m "design_lint and pcb_lint" \
  tests/test_pcb_component_inventory.py tests/test_pcb_component_inventory_mcp_parity.py
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and slow" \
  tests/test_design_lint_determinism_pcb_component_inventory.py
KICAD_RUN_NATIVE_PCB_FIXTURES=1 .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and native_kicad" \
  tests/test_pcb_component_inventory_native_fixture_lane.py
```

The authored power-connectivity contract's source/load fault reports have a
separate cross-process determinism slice:

```sh
.venv/bin/python -I -B -m pytest -q \
  -m "design_lint and power_lint and slow" \
  tests/test_design_lint_determinism_power_connectivity.py
```

Shared hash-seed report tests can cover rules from several themes. Their catalog
references make the process-level report selectable with each asserted rule ID;
the module also carries every applicable area marker. Select one rule or one
theme slice without collecting unrelated tests:

```sh
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="connector.peer_pin_assignment_outlier")' \
  --durations=10
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and connector_lint and slow' \
  tests/test_design_lint_determinism_component_peers.py --durations=10
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="connector.jtag_pair_without_return_review")' \
  tests/test_design_lint_determinism_jtag_connector_return.py --durations=10
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="connector.usb_superspeed_pair_without_return_review")' \
  tests/test_design_lint_determinism_connector_returns.py --durations=10
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="net.numbered_returns")' \
  tests/test_design_lint_determinism_returns.py --durations=10
.venv/bin/python -I -B -m pytest -q \
  -m 'design_lint and schematic_lint and design_lint_rule(rule_id="schematic.duplicate_object_uuid")' \
  tests/test_design_lint_determinism_schematic_uuid.py --durations=10
```

The same shared report module covers the serial, I2C, I3C, SWD, CAN, RS-485,
USB 2.0, and SPI connector-return review rules. Replace the rule ID above to
select one of those cases; each compares complete fault/control reports across
independent Python processes.

The marker and collection architecture tests run in the focused `catalog_lint`
gate, so CI checks both catalog reachability and the selectors used to keep
that gate narrow. Active catalog-linked backlog entries are status-checked by
`tests/test_design_lint_backlog_catalog_status.py` in the same selector.

The native decoupling fixture runs separately with:

```sh
python -I -B -m pytest -q -m "design_lint and pcb_lint and native_kicad" \
  tests/test_pcb_decoupling_native_fixture_lane.py
```

Native PCB return evidence is split into focused switching-loop, reference-plane,
and return-path suites. Select one theme without rerunning the other native
geometry lanes:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and return_path_lint and native_kicad" \
  tests/test_pcb_reference_plane_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and native_kicad" \
  tests/test_pcb_switching_loop_native_fixture_lane.py
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test KICAD_RUN_NATIVE_PCB_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and return_path_lint and native_kicad" \
  tests/test_pcb_return_path_native_fixture_lane.py
```

The hosted PCB return lane also has a focused orchestration test. It uses
synthetic connectivity snapshots and the public template only for project
configuration; it does not run native KiCad:

```sh
python -I -B -m pytest -q \
  -m "design_lint and pcb_lint and return_path_lint and template_checkout" \
  tests/test_ci_hosted_pcb_return_paths.py
```

The digest-pinned USB data-path acceptance has its own interface suite. Set
`KICAD_TEMPLATE_ROOT` to the public template and enable its native lane with:

```sh
KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_usb_data_path_native_fixture_lane.py
```

Unmapped multi-stage USB resistor chains have a separate review-only coverage
rule. Its synthetic fault and native control are documented in the
[USB series-chain fixture record](fixtures/design_lint/usb-series-chain-native/README.md).
Run its synthetic selector with:

```sh
.venv/bin/python -I -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="bus.usb_unmapped_series_chain")' \
  tests/test_usb_unmapped_series_chain.py tests/test_usb_unmapped_series_chain_native.py
```

The native lane uses the same digest-pinned Docker export as the USB data-path
acceptance above.

The unmapped multi-pin topology prompt also covers a mixed case with one
directly shared data line and one split line. Its synthetic fault/control
pair, exact-version Docker exports, and limits are in the
[mixed USB topology fixture record](fixtures/design_lint/usb-mixed-multi-pin-topology-native/README.md).
Run the focused typed and native checks with:

```sh
KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 .venv/bin/python -I -m pytest -q \
  tests/test_usb_mixed_multi_pin_topology.py \
  tests/test_usb_mixed_multi_pin_topology_native.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_unmapped_multi_pin_topology")'
```

The existing CLI/MCP parity lane now includes this mixed assignment through
the shared design-lint service.

The mapped USB scan also reviews a fully observed D+/D− pair when exactly one
line has a fitted `Device:R` series component and the other is direct. This is
a configurable REVIEW prompt; it does not establish that either topology is
incorrect. The project can record an intentional choice in its exact USB path
map. Synthetic and native inputs are listed in the
[asymmetric USB series-path fixture record](fixtures/design_lint/usb-asymmetric-series-native/README.md).
Select the focused regression with:

```sh
.venv/bin/python -I -m pytest -q \
  -m 'design_lint and design_lint_rule(rule_id="bus.usb_unmapped_asymmetric_series")' \
  tests/test_usb_unmapped_asymmetric_series.py
```

The value-comparison heuristic separately reviews two fitted USB data-line series resistors with
different parseable nominal values when no current endpoint map records their per-line ranges.
Different values may be intentional; the rule asks for project review and does not declare either
value incorrect. Its tooling-owned fault/control pair and native export boundary are recorded in the
[USB series-value fixture record](fixtures/design_lint/usb-series-value-mismatch-native/README.md).
Select the focused suite with:

```sh
.venv/bin/python -I -m pytest -q \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_unmapped_series_resistor_value_mismatch")' \
  tests/test_usb_unmapped_series_resistor_values.py
```

For the exact-version Docker fault/control export, also select
`tests/test_usb_unmapped_series_resistor_values_native.py` and set
`KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1`.

The bounded USB SuperSpeed peer-reference heuristic has a fast synthetic
fault/control and boundary suite:

```sh
.venv/bin/python -I -m pytest -q \
  -m "design_lint and interface_lint" \
  tests/test_usb_peer_reference_superspeed.py
```

Its full-duplex TX-to-RX and RX-to-TX split-reference fault, common-reference
control, exact pin membership, repeatable netlist exports, exact common and
separate reference maps, and stale-map fault behavior also run against the
digest-pinned KiCad 10.0.0 and 10.0.5 images. The lane uses a synthetic
project-owned toolchain catalog and needs no external project checkout:

```sh
KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_usb_superspeed_peer_reference_native_fixture_lane.py
```

The LED rail/output-path fault and valid series-path controls have a focused
native component suite:

```sh
KICAD_RUN_NATIVE_LED_RAIL_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and component_lint and native_kicad" \
  tests/test_led_rail_native_fixture_lane.py
```

USB SuperSpeed and Ethernet pair acceptance use the exact-version native
interface lane. It also checks lane-indexed USB-C SuperSpeed pairs in addition
to the original unindexed pairs:

```sh
KICAD_RUN_NATIVE_COMPLEMENTARY_PAIR_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and interface_lint and native_kicad" \
  tests/test_complementary_pair_native_fixture_lane.py
```

Ethernet PHY receive-data, receive-clock, receive-status/control, CRS_DV, CRS,
and MII TX_CLK output-sharing heuristics share a digest-pinned native
fault/control lane. Select the receive-status/control slice with:

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_rx_status_output_sharing.py \
  tests/test_design_lint_ethernet_rx_status_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_rx_status_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_rx_status_outputs_share_net")'
```

Select the receive-clock slice with:

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_rx_clock_output_sharing.py \
  tests/test_design_lint_ethernet_rx_clock_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_rx_clock_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_rx_clock_outputs_share_net")'
```

Select the MII transmit-clock slice with:

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_tx_clock_output_sharing.py \
  tests/test_design_lint_ethernet_tx_clock_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_tx_clock_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_tx_clock_outputs_share_net")'
```

Select the MII collision-output slice with:

```sh
.venv/bin/python -I -m pytest tests/test_ethernet_mii_collision_output_sharing.py \
  tests/test_design_lint_ethernet_mii_collision_output_sharing_architecture.py \
  tests/test_design_lint_mcp_parity_ethernet_rx_output_sharing.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.ethernet_mii_collision_outputs_share_net")'

KICAD_RUN_NATIVE_ETHERNET_RX_OUTPUT_SHARING_FIXTURES=1 .venv/bin/python -I -m pytest \
  tests/test_ethernet_rx_output_sharing_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad and design_lint_rule(rule_id="bus.ethernet_mii_collision_outputs_share_net")'
```

Connector/capacitor-only DC-reference review also has a focused exact-version
native fault and valid-control lane:

```sh
KICAD_RUN_NATIVE_NET_DC_REFERENCE_FIXTURES=1 python -I -B -m pytest -q \
  -m "design_lint and power_lint and native_kicad" \
  tests/test_net_dc_reference_native_fixture_lane.py
```

Protection-path and track-width acceptance use corresponding modules with the
same marker selection.

`tests.support.reference_root()` copies the template's public examples, catalogs,
and guidance into a disposable repository. It never copies reusable Python tools
or the shared regression suite into project fixtures. CLI subprocesses load the
same tooling package as the parent test process. Temporary source mutations,
fake native commands, and synthetic release evidence stay in disposable folders.
These fixtures do not establish electrical approval or manufacturing readiness.

Use a normal editable development install. The package gate checks its import
origin before the suite; tests do not prepend source directories to `PYTHONPATH`.
The installed-wheel rehearsal runs separately to prove packaging without editable imports.

Tests must not depend on private designs, hardware, provider credentials, or
network access. The parts assistant HTTP tests use a local loopback server and
skip with an explicit reason when the environment denies local socket binding.
Native acceptance runs separately against the project's approved KiCad toolchain.

The complete package gate also checks source and wheel distributions, the CLI/MCP
surface declarations, and an installed wheel against external project layouts:

```sh
python scripts/ci.py --project-root "$KICAD_TEMPLATE_ROOT"
```

See [configuration](../docs/CONFIGURATION.md) for layout adapters and
[packaging](../docs/PACKAGING.md) for version and distribution checks.
