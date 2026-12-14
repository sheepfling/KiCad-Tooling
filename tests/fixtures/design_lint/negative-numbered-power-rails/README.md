# Numbered negative supply rail fixtures

These tooling-owned synthetic schematics isolate the numbered negative-rail
case. Only the J1.3/J2.3 net labels differ between the fault and control.
They contain no product or customer source.

| Case    | J1.3    | J2.3      | Expected result                                     |
| ------- | ------- | --------- | --------------------------------------------------- |
| Fault   | `-5V_1` | `-5.0V-2` | One `REVIEW` with both exact net-to-pin assignments |
| Control | `-5V_1` | `-5V_1`   | No numbered-rail finding                            |

The label similarity is a review clue only. It does not prove that the rails
have the labeled voltage or that separate domains should be joined. The check
does not inspect PCB copper or physical continuity.

## Source hashes

| Source              | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `efd12982e8dfb4ee93cbb6888dae821ba0a26a9a3bfa3411a3f8c1b5c93bf16e` |
| `control.kicad_sch` | `73b371ae8c83e505c7e58ae946a4cf2b448e20c4d022b1c4927ec734c481d103` |

The exact native lane exports both cases twice with the pinned KiCad 10.0.0
and 10.0.5 images. Select it with
`KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1` and the `net.numbered_power_rails`
rule marker. Native receipts remain under ignored `build/` directories.
