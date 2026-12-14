# Exact-part connector metadata-open fixture

These are tooling-owned synthetic KiCad schematics for
`connector.footprint_peer_pin_metadata_open_part_id`. They contain no customer
or production project data and are marked not for manufacture in the title
block.

- `fault.kicad_sch`: two distinct connector symbols share the same synthetic
  `PART_ID`, value, footprint, and two-pin inventory. Pin 1 is assigned to the
  same reference net. J1 pin 2 is `VCC/power_in` on a synthetic supply net;
  J2 pin 2 is `Pin_2/passive` and open.
- `control.kicad_sch`: both peers use matching `VCC/power_in` pin metadata and
  pin 2 is assigned to the same synthetic net.

The fault should produce one default REVIEW prompt. The prompt asks for pinout
and requirement review; the identity and assignment clues do not prove the open
pin must be connected. The control should be quiet for this rule.

Both sources are digest-pinned in the hosted fixture registry and exported twice
with the exact configured KiCad 10.0.0 and 10.0.5 Docker images.
