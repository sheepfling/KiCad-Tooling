# Synthetic RC filter fixtures

The control contains a 1 kΩ series resistor and 100 nF shunt capacitor.
The value fault changes the capacitor to 220 nF; the split fault moves the
capacitor signal pin to `OTHER`. The unknown-capacitor fault adds a fitted
unparsed capacitor across the output and reference. The native lane checks source hashes,
repeatable netlist/ERC exports and the mapped rule on KiCad 10.0.0 and 10.0.5.
These are tooling fixtures, not a validated analog design.

The custom-reference fault uses X2 for a fitted Device:C symbol on the
filtered node and reference. Its unsupported value must retain incomplete coverage.

The custom-resistor fault adds an unsupported Device:R value under reference
X2 across the mapped resistor. The native export must retain the branch.

The custom-known-resistor fault uses a parsed 10 kΩ value for the same X2 branch.

The external-capacitor fault connects C2 from the output to AUX. Its source
SHA-256 is `8b3632eef3515a232c6c3c6c110a0716cf9e414e9cefd6a8d1c587761e5bd869`.

Receiver-load control and fault add a synthetic input pin on FILTER_OUT and OTHER respectively.
Source SHA-256 values are `661f304bdfd3c72e577ed44e7e2c82252edeed4e66f382c2020516ae7b8929a8` and `a90261a333d8a33c97acebc9bc4fb34fb9f62928578d7adbf1f224f81a6a6550`.
