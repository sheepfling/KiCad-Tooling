# Synthetic USB data-pair project-gate fixture

This fixture gives one synthetic USB-A connector a complete, project-authored
pin inventory so connector coverage does not obscure the crossed-pair gate
case. The fixture deliberately omits an authored connector-to-PHY data-path
map: the lint remains a review prompt, not an electrical requirement.

`tests/verify_design_lint_support.py` writes source-bound native-netlist-shaped
evidence for two cases:

| Case                            | J1-to-U1 assignment            | Expected gate result                    |
| ------------------------------- | ------------------------------ | --------------------------------------- |
| `usb-data-pair-crossed-fault`   | J1 D+ to U1 D−; J1 D− to U1 D+ | Open REVIEW; verify and CI fail         |
| `usb-data-pair-crossed-control` | J1 D+ to U1 D+; J1 D− to U1 D− | No crossing finding; verify and CI pass |

The synthetic pinout and connector inventory are entirely tooling-owned. The
separate exact-version native export cases remain in the
[USB data-pair crossing native fixture record](../usb-data-pair-crossing-native/README.md).

| Input                    | SHA-256                                                            |
| ------------------------ | ------------------------------------------------------------------ |
| `interfaces.json`        | `2e41157b9288ace5f2944a1ab690a3049585ef8073cd34bc8420f5e817cd9c41` |
| `connector-reviews.json` | `65c4180c506cc804f29e99476a8a9787dfec94fbc97cce0a881c3df1b79952d8` |
