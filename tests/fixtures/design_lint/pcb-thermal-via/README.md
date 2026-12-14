# Synthetic thermal-via coverage fixtures

These tooling-owned KiCad boards exercise exact native connectivity evidence
for one synthetic thermal pad. They contain no product design source.

| Board               | Expected connected through-vias at `U1.2` | SHA-256                                                            |
| ------------------- | ----------------------------------------: | ------------------------------------------------------------------ |
| `fault.kicad_pcb`   |                                         1 | `adbec8134e1bce77a91642ac610e70c2ff23d6dca9dc7ac9fa97853e0251a445` |
| `control.kicad_pcb` |                                         2 | `298d9200247413ef33aa799125ab250d722779b26e744d0ffc6097330217b476` |

The requirement is defined in `tests/test_pcb_thermal_via_native.py`: exact
synthetic footprint `Synthetic:IC_QFN`, pad `U1.2`, net `GND`, two connected
through-vias within 2 mm, and the `F.Cu` to `B.Cu` copper stack. Only the fault
board misses the authored minimum. The check does not infer a thermal minimum.

The native lane uses digest-pinned KiCad 10.0.0 and 10.0.5 containers. The
probe runs with Docker networking disabled and reads each board from a temporary
synthetic project checkout.
