# Synthetic hole-to-hole clearance fixtures

These files are tooling-owned synthetic inputs. The board contains two
non-plated round mounting holes with 0.8 mm drills and 1.1 mm center spacing,
so their edge-to-edge hole gap is 0.3 mm. The fixtures exercise KiCad's
project-level `board.design_settings.rules.min_hole_to_hole` setting; they do
not reproduce any customer or production board.

SHA-256 digests:

- `board.kicad_pcb`: `b70dac3959f22c7fabda70249bafa755bc7328798aedbc7f941f9040b1fbf649`
- `boundary.kicad_pro`: `b74bd4fba6543275d3746d646c3d8eed4d2960e8e6dd9dd8e74a7a0d703c343e`
- `enforced.kicad_pro`: `4864c05fb63f7f8a5ece7c2b279e45ca3fc8a89a663b657079fdacd88cd5012c`
- `not-explicit.kicad_pro`: `9dcd9002c17cb78ed447b5f19d9e5f6337fcbbcacd0b9a71a11b31d2d358746a`
- `weaker.kicad_pro`: `95b3be8905d1417a1e7eec2a3189d1d33d7aee1dad72e358ff345aea3e880bcd`

`enforced` sets a 0.4 mm floor and must report `hole_to_hole`. `boundary`
sets exactly 0.3 mm and `weaker` sets 0.2 mm; neither should report that
violation for the synthetic board. `not-explicit` omits the setting so tooling
can verify that no KiCad default is assumed. The project settings fixtures use
metadata version 2, which the full design-lint DRC-exclusion reader currently
accepts.
