# Synthetic passive return peer divergence fixtures

These three tooling-owned schematics exercise passive return-pin assignments
on matching connector aliases. They use the same embedded synthetic symbols.
The anchored fault assigns the `GND` pin on each connector to a different,
non-numbered net while another pin is common. The unanchored fault splits both
pins across neutral net names. The control assigns both `GND` pins to one net.

The anchored-return prompt adds exact connector-peer, passive pin-type, and
common-anchor context. It defaults off because repeated-pin and return-name
checks can already prompt on related patterns. The unanchored case confirms
that the existing repeated-pin rule still reports the split when no shared
anchor or numbered return label exists; the return-specific rule stays quiet.
The native synthetic project also reports missing peer-scope review coverage,
which is a separate coverage prompt. Neither finding says that returns must
be bonded. The project pinout and grounding contract remain authoritative, and
intentionally isolated return domains are valid.

The source schematics are synthetic regression fixtures, not copies or
reconstructions of any product board. Exact KiCad 10.0.0 and 10.0.5 exports
must preserve the assignments and produce repeatable normalized netlists.
