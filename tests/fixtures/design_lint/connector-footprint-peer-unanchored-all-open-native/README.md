# Synthetic unanchored connector all-open fixtures

These tooling-owned KiCad schematics test generic contacts left open on every
metadata-matched, footprint-similar connector alias when the remaining pins
have different assignments and therefore provide no shared-net anchor.

| Fixture             | Pin 1 assignments            | Pin 2 assignments  | Expected result                                                             |
| ------------------- | ---------------------------- | ------------------ | --------------------------------------------------------------------------- |
| `fault.kicad_sch`   | J1 and J2 have distinct nets | open on both peers | `connector.footprint_peer_pin_all_open_unanchored` candidate, default `off` |
| `control.kicad_sch` | common net on both peers     | open on both peers | no unanchored candidate; the anchored rule remains independently applicable |

The exact-version lane checks native exports, normalized net assignments,
ERC, repeatability, and the source digest on KiCad 10.0.0 and 10.0.5. The
heuristic only prompts review. The fixtures do not assert that connector pins
should be connected, isolated, or routed together. The open target pins carry
no-connect markers so native ERC stays clear while the heuristic still checks
the assigned-net evidence. They contain no project or cohort source material.

SHA-256 source digests:

- `fault.kicad_sch`: `fe07ab1c374d2b388b4e848c149f0d577011e3f060d9e56685ab3086b372c7f5`
- `control.kicad_sch`: `03b03a2e6af62741df3fc5fcba10a2440bbc2652a67606390a4f53e1b630d366`
