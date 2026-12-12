# Synthetic connector power-input project-gate fixture

This fixture supplies a complete, tooling-owned connector pinout and inventory
for two synthetic two-contact connectors. The project review maps pin numbers
and covers both references, but does not declare that the separate `BIAS_IN`
assignments must be electrically common.

`tests/verify_peer_power_pin_support.py` serializes the fault and control as
source-bound native-netlist-shaped evidence for project gates:

| Case                                                  | Pin 2 assignments            | Expected gate result                             |
| ----------------------------------------------------- | ---------------------------- | ------------------------------------------------ |
| `connector-footprint-named-input-divergence`, fault   | `J1.2=BIAS_A`, `J2.2=BIAS_B` | Open REVIEW; verify and check-all fail           |
| `connector-footprint-named-input-divergence`, control | `J1.2=BIAS`, `J2.2=BIAS`     | No divergence finding; verify and check-all pass |

Both cases share one assigned pin-1 anchor and complete native pin metadata.
The heuristic only prompts review. Different power inputs can be intentional
separate sources, switched rails, or isolated domains. The focused test turns
off the unrelated protection-applicability rule and supplies a complete
connector inventory so neither affects this measurement.

This fixture contains only synthetic project-authored review records. It does
not use project schematics, PCB sources, or cohort-tool fixtures. Exact native
serialization remains tested by the LINT-156 KiCad 10 fixture lane.

| Input                    | SHA-256                                                            |
| ------------------------ | ------------------------------------------------------------------ |
| `interfaces.json`        | `01ea56e73c6b8b0210373b3aaa19febc06a4bfe77fe03a2459615c628b906ea6` |
| `connector-reviews.json` | `1f78760d72518e8115f292d75257de3dcf1e4da70e1fa123914f8d995b6fb330` |
