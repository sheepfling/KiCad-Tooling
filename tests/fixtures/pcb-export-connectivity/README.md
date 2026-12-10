# Synthetic X2 feature-overlap fixture

This fixture was written for KiCad-Tooling and contains no board or source
material from a product project. `nettie-synthetic.kicad_pcb` has two return
nets joined only at the explicitly net-tied `NT1` pads. Its F.Cu X2 export was
generated with KiCad 10.0.5 from the digest-pinned image shown in the
regeneration command below.

- `nettie-baseline-fcu.gtl`: valid net-tie overlap; expected one cross-net
  intersection, between `NT1.1` and `NT1.2`.
- `nettie-extra-bridge-fcu.gtl`: the same file with an extra copied-output
  bridge beyond the allowed pad overlap; expected two additional, unapproved
  cross-net feature intersections.
- `nettie-no-x2-fcu.gtl`: export without per-object X2 attributes; it must be
  incomplete evidence rather than a pass.
- `curved-region-x2-net.gtl`: synthetic circular Gerber region with a
  preceding `.TO.N` attribute. Gerbonara 1.5.0 omits the region's feature
  attribute map, so the checker recovers its net from the same bounded source
  snapshot.
- `cut-in-hole-x2.gtl`: hand-authored positive copper region with a square
  shell and a diamond hole joined by one exactly coincident horizontal cut-in.
  The expected copper area is 82 mm², with no copper at the diamond center.
- `cut-in-multiple-horizontal-holes-x2.gtl`: hand-authored positive copper
  region with two non-overlapping diamond holes, each joined by an exactly
  coincident horizontal cut-in. The expected copper area is 364 mm².
- `ordered-clear-composition-x2.gtl`: hand-authored positive copper with a
  dark `RETURN_A` shell, an unattributed clear region, and a later dark
  `RETURN_B` island inside the cleared area. Expected areas are 84 mm² and
  4 mm²; the later dark object must refill its region.

The copied-export fault changes only the Gerber. The board and baseline remain
unchanged. SHA-256 values are checked by the fixture tests and recorded in
`docs/DESIGN_LINT_COHORT_TRIALS.md` under the LINT-354 Gerbyx/X2 trials.

To regenerate a native semantic control into ignored `build/` output:

```sh
mkdir -p build/pcb-export-connectivity
docker run --rm --platform linux/amd64 --network none \
  -v "$PWD/tests/fixtures/pcb-export-connectivity:/input:ro" \
  -v "$PWD/build/pcb-export-connectivity:/output" \
  ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c \
  kicad-cli pcb export gerbers --layers F.Cu --output /output \
  /input/nettie-synthetic.kicad_pcb
```

KiCad writes a generation timestamp and project UUID into the Gerber header, so
re-exported files are not byte-identical. Compare the parsed feature identities
and geometries instead. The checked-in baseline byte hash remains useful for
pinning the exact fixture input used by the parser regressions.
