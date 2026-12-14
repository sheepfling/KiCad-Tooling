# Synthetic four-peer, two-return-pin fixture

These tooling-owned KiCad schematics model four DB9-like connector peers with
two explicit passive `GND` contacts (pins 7 and 9), seven consistently mapped
signal contacts, a matching nonempty synthetic footprint, and complete native
pin inventories. J1/J2 and J3/J4 use two distinct embedded symbol identities
with otherwise matching peer metadata. The fault assigns pins 7 and 9 on each
connector to the corresponding numbered `0V PWM` net. The control assigns all
eight return contacts to one `0V PWM` net.

The fixture exercises `connector.footprint_named_return_assignment_divergence`
for two return-pin groups across four peers and distinct symbol aliases. The
rule defaults to `off`; the native regression explicitly enables `REVIEW`.
Similarity does not prove a required bond. The control only verifies that this
heuristic stays quiet when every peer uses the same net. Neither case models a
board or verifies PCB copper continuity.

| Source                                  | SHA-256                                                            | Expected result                                     |
| --------------------------------------- | ------------------------------------------------------------------ | --------------------------------------------------- |
| `four-peer-multi-pin-fault.kicad_sch`   | `c70c51d9fc09cac9bb582f74c10d8f7fef51dc1b24031913085d914d8c61a734` | Two REVIEW candidates: pin 7 and pin 9 across J1–J4 |
| `four-peer-multi-pin-control.kicad_sch` | `9f0f577fc87bc51908548d0cc338ae9dd88ff63d97c769b2df893683d8c9ed87` | No finding from the named-return divergence rule    |

The focused native test repeats netlist exports with digest-pinned KiCad
10.0.0 and 10.0.5 Docker images, compares normalized typed contracts, and
checks exact references, symbols, values, footprints, pin metadata, and return
assignments. Inputs are copied into a temporary fixture directory and marked
read-only before native export.
