# Board-only NPTH geometry fixtures

This synthetic PCB pair keeps the exact `H1` reference and
`Synthetic:Mount_Hole` footprint identity. The control has one 3.2 mm circular
non-plated drill at (40 mm, 30 mm); the fault shifts its center by 0.2 mm while
keeping the drill diameter and footprint identity fixed. The matching schematic
is the tooling-owned U1-only `component-inventory-footprint-identity/control.kicad_sch`
fixture.

These files test only authored board-coordinate center and drill-diameter
requirements. They contain no customer project or cohort design data and do
not establish mechanical fit or fabrication approval.

Pinned fixture SHA-256 values:

- `control.kicad_pcb`: `a20d12920d97583a4eb62136746909f6ad87f1d0f71246810c327f12ff4460e3`
- `fault.kicad_pcb`: `577a4ea855585ac8bacd9e6533b6bf73eaa96191a250d5d84bd6338cb91f381c`
