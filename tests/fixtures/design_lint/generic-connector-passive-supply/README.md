# Passive named-supply connector lint fixtures

These tooling-owned schematics exercise pinout coverage when a connector
library declares a supply contact as `passive`. The fault pin is assigned to
`+5V`, uses native function `VBUS`, and has no project-authored pinout role.
The control keeps the same passive type and assignment but names the function
`VBUS_SENSE`, which the bounded supply recognizer excludes as a mode-qualified
signal. A second passive `GND` pin controls return-role separation.

The fault and control are source-hashed, exported twice, and compared using
digest-pinned KiCad 10.0.0 and 10.0.5 images. These are synthetic regression
fixtures only; they do not establish that any product pin must connect to a
particular rail.

| Fixture             | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `c08e9d0d85f63e02cc7850fe428ebf29b700469abfe508d417dadbd338ccc245` |
| `control.kicad_sch` | `fa172481b9a031b3f4fda8afd749e1d8fac45c5f8510ac654a64be76cd042966` |
