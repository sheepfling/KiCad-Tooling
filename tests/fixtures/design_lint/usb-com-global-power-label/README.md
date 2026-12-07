# Synthetic USB COM global power-symbol fixture

This fixture is tooling-authored and contains no user or vendor project data.
It isolates a contextual name clue for `bus.usb_signal_on_named_rail`.

- `fault.kicad_sch` (`4b4ef9e478063eb37042ffbc8a788cd3dc7aa37c3681f71ee15fd713e2bf257a`):
  J1.1 and U1.1 carry USB data functions on `COM`, and a placed global power
  symbol has the exact value `COM`; request REVIEW.
- `control.kicad_sch` (`409e3a80f947002a388ab613963bdd3a734717347916acf4d62ad9057297aecf`):
  the same named signal assignment has no placed global power symbol; stay
  quiet.

The native lane exports each schematic twice with digest-pinned KiCad 10.0.0
and 10.0.5, checks normalized assignments and ERC errors, then evaluates the
source-bound context against the digest of each current netlist. Both fault
and control have zero ERC errors; warnings do not decide the lint outcome.

- KiCad 10.0.0:
  `ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3`
- KiCad 10.0.5:
  `ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c`

The rule is a review prompt. A global `COM` symbol is only a name clue; it does
not prove board ground, a shared electrical domain, PCB copper continuity, or
physical return continuity. Bare `COM`, `com`, `COM1`, and `USB_COM` remain
unclassified by this context.
