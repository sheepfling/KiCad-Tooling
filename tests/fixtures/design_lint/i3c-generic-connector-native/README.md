# Generic I3C connector review fixtures

These schematics are synthetic tooling regressions, adapted from the
tooling-owned synthetic I2C connector fixtures. They contain no external board
or project data.

`fault.kicad_sch` assigns generic contacts J1.1 and J1.2 to the exact I3C1
SDA/SCL nets of fitted U1. The heuristic should request pinout review.
`control.kicad_sch` gives contacts explicit I3C1_SDA and I3C1_SCL functions on
the same nets; the generic-pin heuristic should stay quiet. Both fixtures
include a ground contact only to keep the test topology realistic. This rule
does not define a common-ground or power requirement.

The digest-pinned KiCad 10.0.0 and 10.0.5 lane exports each source twice, then
compares normalized netlists and lint findings. Source hashes are registered in
`kicad_tooling/ci_hosted_i3c_generic_connector_cases.py`.
