# Via drill and SMD pad overlap

These tooling-owned boards exercise exact native shape collision on a two-layer
synthetic PCB. `fault.kicad_pcb` places a through via drill at the center of a
fitted front-side SMD pad. `control.kicad_pcb` moves the same via clear of the
pad. Both objects use the same synthetic net so the geometry check is isolated
from a net mismatch.

The finding is opt-in and has REVIEW semantics by default when enabled. The
fixture does not model via filling, capping, solder-mask process capability,
assembly instructions, or a fabrication outcome; a collision is a prompt to
review those details, not an assertion that the board is defective.
