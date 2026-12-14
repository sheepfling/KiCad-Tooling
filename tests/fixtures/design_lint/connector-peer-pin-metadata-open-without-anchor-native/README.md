# Exact-part connector metadata-open fixture without an anchor

These are tooling-owned synthetic KiCad schematics for
`connector.footprint_peer_pin_metadata_open_part_id_without_anchor`. They
contain no customer or production project data and are marked not for
manufacture in the title block.

- `fault.kicad_sch`: two distinct connector symbols share the same synthetic
  `PART_ID`, value, footprint, and two-pin inventory. Pin 1 is assigned to
  different synthetic nets on the peers, so it cannot anchor the comparison.
  J1 pin 2 is `VCC/power_in` on a synthetic supply net; J2 pin 2 is
  `Pin_2/passive` and open. This is a lower-confidence cue and is disabled by
  default; the native test explicitly enables REVIEW.
- `control.kicad_sch`: the same pin-1 split and pin-2 open topology, but both
  symbols label pin 2 `Pin_2/passive`. The metadata match must stay quiet for
  the new rule.

Both sources are digest-pinned in the hosted fixture registry and exported
twice with the exact configured KiCad 10.0.0 and 10.0.5 Docker images. A
review prompt does not establish a missing connection or approved pinout.

| Source              | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `ac768f280d35819f6ef142f9b83097cf17a9f05bb4002f6aa9eff0bfcd617454` |
| `control.kicad_sch` | `0dd07bbab998a4fc5f29cd608e04ed2534a077350b35c78e6446bbf81a9ba53d` |
