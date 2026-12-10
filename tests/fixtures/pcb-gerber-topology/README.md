# Synthetic exported-copper topology fixture

This fixture is tooling-owned synthetic data. It contains no product, customer,
or external project source. The board and its release artifacts were generated
with KiCad CLI 10.0.5 in this digest-pinned image:

```text
ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c
```

`synthetic.kicad_pcb`, the two positive-polarity Gerber X2 copper layers, the
plated and nonplated Excellon files, and `board.d356` form the valid control.
`synthetic-unconnected.kicad_pcb` is an additional native-test source variant
with one netless J7.1 pad placed away from every routed segment; KiCad omits it
from IPC-D-356. The pin-relationship native test checks that authored
`unconnected` requirements accept this control and review a copied export that
adds a J7.1 contact. Its SHA-256 is
`619a356d58331c7dcaadc36bcf7d0a4cab1f7130d0f405acf54c7d9389924085`.
The `fault-*` artifacts are deliberate single-change mutations:

- `fault-B_Cu-open.gbr` removes the lower-layer return segment.
- `fault-F_Cu-cross-net-bridge.gbr` joins the two named nets on the front layer.
- `fault-PTH-missing-via.drl` removes one plated via drill hit while retaining
  its IPC-D-356 contact.
- `fault-PTH-missing-connector-pad.drl` removes the plated barrel from one
  through-hole connector pin while retaining both copper lands and its contact.

The fixture board SHA-256 is
`0476efb5d4bdabd8bdd0ce0c32f22f25942d94138b7bf7c82ccb0bf4e97578bf`.
The board includes both vias and plated through-hole connector contacts so
tests exercise both barrel types. Every test re-hashes the exact artifact bytes
it parses; timestamps inside KiCad-generated fabrication files are retained as
part of those fixtures.
