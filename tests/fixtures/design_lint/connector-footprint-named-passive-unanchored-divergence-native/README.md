# Synthetic unanchored passive connector divergence fixtures

These tooling-owned schematics exercise
`connector.footprint_named_passive_assignment_divergence_unanchored`. The
fault assigns the same explicitly named passive contact to two different
exact nets across complete footprint-similar connector peers. Every assigned
pin differs between peers, so no common-net anchor exists. The control puts
the named passive contact on one common net. Both schematics are synthetic and
are not derived from any product project.

The rule is default-off because connector similarity cannot establish that
the contacts have one electrical role. A project may opt into REVIEW or BLOCK
after reviewing its connector pinout. The finding does not recommend joining
nets and does not prove PCB copper continuity.

| Fixture             | Pin 1 assignment                | Pin 2 assignment                  | Expected result         |
| ------------------- | ------------------------------- | --------------------------------- | ----------------------- |
| `fault.kicad_sch`   | `AUX_DETECT_A` / `AUX_DETECT_B` | `PORT_RETURN_A` / `PORT_RETURN_B` | review candidate        |
| `control.kicad_sch` | common `AUX_DETECT`             | common `COMMON_ANCHOR`            | no unanchored candidate |

SHA-256 source digests:

- `control.kicad_sch`: `0c8a06ee56f2e058cb58b3515ff7f65f95c8df457dfc4ab9d87bdb40ff501aa7`
- `fault.kicad_sch`: `d07e638d5b8e5b012a84a04da457a189adddf998e8b25d409f587e4276cc8e29`

The native fixture lane exports the source repeatedly with the pinned KiCad
10.0.0 and 10.0.5 images. Generated receipts stay under ignored `build/`
directories.
