# Synthetic four-layer exported-copper topology fixture

This fixture is tooling-owned synthetic data with no product or external
project source. KiCad CLI 10.0.5 generated the board exports in the pinned
`linux/amd64` image:

```text
ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c
```

The copper stack is `F.Cu`, `In1.Cu`, `In2.Cu`, and `B.Cu`. The `RETURN_A`
route between its two via contacts exists only on `In1.Cu`; through vias and
plated connector contacts exercise joins across the declared stack.
`fault-In1_Cu-open.gbr` removes that route from the copied export while leaving
the source board, D356 contacts, other layers, and drill file unchanged.

To regenerate the native controls into ignored `build/` output:

```sh
mkdir -p build/pcb-gerber-topology-4layer/gerbers build/pcb-gerber-topology-4layer/drill build/pcb-gerber-topology-4layer/netlist
docker run --rm --platform linux/amd64 --network none \
  -v "$PWD/tests/fixtures/pcb-gerber-topology-4layer:/input:ro" \
  -v "$PWD/build/pcb-gerber-topology-4layer:/output" \
  ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c \
  kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu \
  --output /output/gerbers /input/synthetic.kicad_pcb
docker run --rm --platform linux/amd64 --network none \
  -v "$PWD/tests/fixtures/pcb-gerber-topology-4layer:/input:ro" \
  -v "$PWD/build/pcb-gerber-topology-4layer:/output" \
  ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c \
  kicad-cli pcb export drill --output /output/drill --excellon-separate-th \
  /input/synthetic.kicad_pcb
docker run --rm --platform linux/amd64 --network none \
  -v "$PWD/tests/fixtures/pcb-gerber-topology-4layer:/input:ro" \
  -v "$PWD/build/pcb-gerber-topology-4layer:/output" \
  ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c \
  kicad-cli pcb export ipcd356 --output /output/netlist/board.d356 \
  /input/synthetic.kicad_pcb
```

KiCad includes generation metadata in fabrication exports, so the regenerated
files can differ byte-for-byte. The bounded parsers compare feature geometry,
drill hits, and D356 contacts against the checked-in controls.

The board SHA-256 is
`af15659df1d4eafa1bc3a375bd7b9e85e471016227141449346d2c43a6c396c7`.
The D356 SHA-256 matches the two-layer synthetic fixture because its contact
assignments are unchanged. Tests hash each exact artifact they parse.
