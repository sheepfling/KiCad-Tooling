# Open untyped connector contact fixtures

These four small schematics are synthetic tooling regressions copied from the
minimal connector-contact fixture and changed only in the native electrical
type of pin J1.1. The two open cases use `free` and `unspecified` respectively;
the matching controls assign that pin to `UART_TX_BUS`. J1.2 remains a passive
`GND` contact in every case.

The regression asks for a project-reviewed pinout disposition when a named,
open contact remains unaccounted for. It does not infer the pin's electrical
role, required connectivity, or PCB continuity. Each source is digest-checked
and exported twice using pinned KiCad 10.0.0 and 10.0.5 images. No product
project sources or requirements are included.
