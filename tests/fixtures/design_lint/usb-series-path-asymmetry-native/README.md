# Synthetic USB series-path asymmetry fixtures

These tooling-owned schematics contain a single synthetic USB 2.0 connector-to-PHY pair.
They do not represent a product board and do not establish a required resistor, PHY behavior,
signal integrity, or PCB routing.

| Case    | Schematic                                                       | Topology                                      | Expected lint result                                                                      |
| ------- | --------------------------------------------------------------- | --------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Fault   | `one-sided-series-path-fault.kicad_sch`                         | One fitted 27R `Device:R` on D+; D- is direct | One `bus.usb_data_pair_series_path_asymmetry` REVIEW with exact pins, nets, and component |
| Control | `../usb-data-path-native/external-phy-series-control.kicad_sch` | One fitted 27R resistor on each data line     | No series-path asymmetry finding                                                          |

The fault is derived only from the tooling-owned synthetic external-PHY control. It removes R2 and
joins the connector-side and PHY-side D- labels. No external project source or candidate-tool code
is copied into these fixtures.

| Schematic                               | SHA-256                                                            |
| --------------------------------------- | ------------------------------------------------------------------ |
| `one-sided-series-path-fault.kicad_sch` | `120183ee20e736f20f85ef49e57f2c43c7d94cc59364b2d2221b32db65ce4ccc` |
| Control source                          | `87e43a85255a91490cec5e1f8b101a9c408a45c855b9700a099cdc49ce27f01f` |

The native lane exports each source twice with the exact selected KiCad image, parses both XML
netlists through the shared native adapter, checks the normalized contracts for repeatability,
and evaluates each report against the XML digest. The reviewed versions are KiCad 10.0.0 and
10.0.5 using the image pins in the public template toolchain catalog.

| Normalized native netlist     | SHA-256 on KiCad 10.0.0 and 10.0.5                                 |
| ----------------------------- | ------------------------------------------------------------------ |
| One-sided series-path fault   | `0b57e2378a6c99ed724159b07bea5f2850713877c06b273b5d3871e0d64b2695` |
| Two-sided series-path control | `7c0d218af14fbaeac493684b4bf85ff06d9b0185f6b8db1cd55c54f41669aef7` |

KiCad 10.0.0 produced different raw XML bytes across repeats; both exports parsed to the same
normalized contract. Each native version emits one REVIEW for the fault and none for the control.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCad-Test \
KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 \
.venv/bin/python -I -m pytest -q \
  tests/test_usb_series_path_balance_native_fixture_lane.py \
  -m 'design_lint and interface_lint and native_kicad'
```

Generated XML, command receipts, and reports remain under ignored `build/` directories.
