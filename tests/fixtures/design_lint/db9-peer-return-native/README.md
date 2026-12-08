# Synthetic repeated DB9 return-pin fixture

This fixture isolates one review question: four comparable connector peers
have different schematic net assignments on contacts numbered 7 and 9. The
control assigns each numbered contact to one shared net across all four peers.

The symbol is a tooling-owned two-contact abstraction. It models only the
contacts numbered 7 and 9; it does not reproduce a complete DB9 connector, any
product design, or a board layout. The pin functions are deliberately unnamed,
so this fixture verifies that `connector.peer_pin_assignment_divergence` can
still review distinct assignments while the pin roles are unknown.

| Source              | SHA-256                                                            | Expected result                                          |
| ------------------- | ------------------------------------------------------------------ | -------------------------------------------------------- |
| `fault.kicad_sch`   | `5f65d36bb6b3c8bc3e7f249087b2b8e9f536484dd85ec2e8c6e4468b442fd2de` | Review pins 7 and 9 because each splits across four nets |
| `control.kicad_sch` | `56cd4503bead691b5f44ff540130942117ecb6402680f65ba02185dec1032005` | Pass this rule because each pin uses one common net      |

The native test exports each source twice with digest-pinned KiCad 10.0.0 and
10.0.5 images, computes each XML digest, then compares normalized typed
netlist contracts. Raw XML digests are not required to match between repeated
exports because serialization may include run-specific metadata.

This is a deterministic review heuristic, not a connectivity requirement.
Matching connector symbols and pin numbers do not prove that returns should be
bonded. The rule does not establish PCB copper connectivity or off-board
wiring, and the quiet control only means this particular heuristic has no
finding.
