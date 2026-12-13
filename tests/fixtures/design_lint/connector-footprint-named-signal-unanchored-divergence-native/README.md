# Synthetic unanchored named-signal connector split

These tooling-owned native schematic fixtures exercise
`connector.footprint_named_signal_assignment_divergence_unanchored`. Distinct
fitted connector symbols share the same value, footprint, complete pin
inventory, and native pin metadata. `CHANNEL_ALPHA` and `CHANNEL_BETA` are each
assigned to separate exact nets across the peers, so neither pin is a
common-net anchor. The neutral names isolate this signal heuristic from
protocol-specific checks.

The rule defaults to `off` because separate serial or USB ports can legitimately
use matching connector pin names while remaining electrically separate. An
explicit project override can request REVIEW or BLOCK. The check does not infer
that these nets should be joined or establish PCB copper continuity.

The control assigns both signals to common nets on both connector peers.

SHA-256 source digests:

- `fault.kicad_sch`: `da46996cf9b7b0ebff605264ee0493fcf3038c024fa80c003fc7283a13dab762`
- `control.kicad_sch`: `7b9ad85fb7847e3beb0517a7fbdf127a2cdd7174dbae65a18062cf6b61bdbd7f`
