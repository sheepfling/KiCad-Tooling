# Custom named connector power-input fixtures

These are tooling-owned synthetic KiCad schematics. The custom `USB_VBUS`
function and `Lint:NamedPowerInputPort` symbol exist only to exercise native
pin metadata. No product-board source, project contract, or private design is
included.

| File                | Case                                                                                                      | Expected result                                                           |
| ------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| `fault.kicad_sch`   | Fitted J1 has an exported two-pin inventory and an open native `power_in` pin named `USB_VBUS`; J2 is DNP | Default-review `connector.unconnected_named_power_input` finding for J1.1 |
| `control.kicad_sch` | Fitted J1 assigns the same contact to `+5V`; J2 is DNP                                                    | No finding for the new rule                                               |

SHA-256 values:

| File                | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `3de183b920219bd04c59871b3c28b02be5375ed9e124bba6bc135e7a4d4a562a` |
| `control.kicad_sch` | `e8af50813f72d4352121824072bb248bc3405916f149bf8abc51c8756a0c1b43` |

The native regression exports both schematics twice using digest-pinned KiCad
10.0.0 and 10.0.5 Docker images. It checks the exported function, electrical
type, fitted state, pin inventory, assignments, and finding evidence. The
synthetic fault demonstrates an open power input with a meaningful function
that existing exact supply and generic power-input rules do not classify.
The rule still does not decide whether the contact must be connected.
