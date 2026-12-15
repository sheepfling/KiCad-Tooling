# Silkscreen text-height minimum fixture

This tooling-owned synthetic board has one 0.3 mm text object on the front
silkscreen. Its paired `.kicad_pro` files set `board.design_settings.rules.min_text_height`
to 0.2 mm, 0.3 mm, or 0.4 mm, or leave the setting absent. Pinned KiCad 10.0.0
and 10.0.5 report `text_height` for the 0.4 mm floor and absent setting. The
boundary and weaker floor do not report that check. The rule does not infer a
numeric default from the absent-setting observation.

Native DRC also reports `text_thickness` for this fixture's baseline stroke
width. The regression asserts only the independent `text_height` diagnostic.
The contract-backed lint compares the exact source-hashed `.kicad_pro` floor
with an independently authored manufacturer requirement. If the setting is
absent, it asks for review without guessing KiCad's default. It does not
inspect every text object, measure font glyphs, choose a manufacturer limit,
verify `text_height` severity, or establish label legibility or fabrication
acceptance.

| File                        | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `board.kicad_pcb`           | `3fc65c4c797671051ca318dfd7bcb766660141121b2c41708f0a19025a291e68` |
| `boundary.kicad_pro`        | `5d6c751226e13bfcbe1c0f147c9c7a1afc2666e45a3ba07c7c2707964d37db68` |
| `default.kicad_pro`         | `c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3` |
| `fault.kicad_pro`           | `ff4383884bca2b6dc89a8b4353b20ae17b7748cbd5f0cf22b4f8ef833e3e692b` |
| `underconfigured.kicad_pro` | `8e55e51a7a43b80ac09e70266075a6b7e4f47c1337a3a8bc18cda7c0e2ede3f6` |
