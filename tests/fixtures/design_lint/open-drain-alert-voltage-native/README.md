# Open-collector alert pull-up voltage fixtures

These tooling-owned synthetic schematics test the alert/interrupt extension of
the open-collector pull-up voltage review. The control has U1 and U2 supplied
from `+3V3` with a fitted 10 kΩ pull-up to `+3V3`. The fault changes only the
pull-up rail to `+5V`. Both carry the exact native input function `ALERT_N` and
signal net `ALERT_SIGNAL`; neither fixture represents a product design.

The exact-version lane exports these files twice with the digest-pinned KiCad
10.0.0 and 10.0.5 images. The matching control must remain quiet and the fault
must report one source-bound review with the expected pin, rail, and resistor
evidence. The shared lane also retests the existing reset-control pair. This
fixture does not establish device voltage limits, electrical incompatibility,
or a requirement to translate the signal.

| Fixture                   | SHA-256                                                            |
| ------------------------- | ------------------------------------------------------------------ |
| `alert_control.kicad_sch` | `91d5b162bfe7ea0b8b4dc596742708b04135257634edd2d1999d672890835ab7` |
| `alert_fault.kicad_sch`   | `97369191a60aca867e380e57bfe921640e1ca814efbcc6c6a76a14ab77806d27` |

The exact Docker images and normalized alert-netlist digests from the native
lane are:

| KiCad  | Image reference                                                                                      | Control netlist SHA-256                                            | Fault netlist SHA-256                                              |
| ------ | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------ |
| 10.0.0 | `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3` | `ddd6c9473414a0dcd0629610128340545740459d6d1cb8816df58bdfac829037` | `d1cdebb0b476b4f8156faff1b63435639132098d14e1ed611907f921b178ec46` |
| 10.0.5 | `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c` | `ddd6c9473414a0dcd0629610128340545740459d6d1cb8816df58bdfac829037` | `d1cdebb0b476b4f8156faff1b63435639132098d14e1ed611907f921b178ec46` |

Each digest is for the normalized typed netlist; repeated exports matched for
every fixture and version.

The lane is selected by `KICAD_RUN_NATIVE_OPEN_DRAIN_CONTROL_VOLTAGE_FIXTURES=1`; its native pytest
cases carry both open-drain voltage rule IDs so rule-scoped acceptance runs the same fault/control
evidence. See the [shared lane notes](../open-drain-control-voltage-native/README.md) for the exact
command and KiCad image digests.
