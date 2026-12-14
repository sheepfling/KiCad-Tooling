# Three-peer open-return verification gate fixtures

These small normalized KiCad XML netlists exercise the existing
`connector.repeated_pin_function` finding through both `verify` and project CI.
They are synthetic test inputs and contain no project-derived data.

The fault assigns J1.1 and J2.1 to `GND`, leaves the matching passive GND pin
on J3 open, and keeps pin 2 on a common anchor across all three peers. The
control assigns all three GND pins to one net. The expected result is one
grouped REVIEW finding for the fault and no finding for this rule in the
control. Both reports retain the fixture netlist digest. The control can still
be blocked by undeclared connector coverage; this verifies the rule result
without treating missing project review as approval.

The exact KiCad schematic fault/control pair and pinned 10.0.0/10.0.5 export
evidence are maintained separately in the
[native fixture record](../connector-footprint-named-return-divergence-native/README.md).

SHA-256:

- `fault-netlist.xml`: `a566a78c6109e5e5905dfa145dca5d5c0bd0dc16aba26b57f94ca03b7d7d570f`
- `control-netlist.xml`: `e2075a49a68c66d4875cfbc6071eee869e93fff4e1ad468548fd344f02a5db91`
