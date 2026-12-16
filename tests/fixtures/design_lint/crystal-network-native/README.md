# Synthetic crystal load network

The control maps two 18 pF capacitors to opposite oscillator nodes and
the common reference. The value fault changes C2 to 47 pF; the node fault
moves its signal pin to the input node. The bridge fault adds an unlisted
capacitor between the two oscillator nodes. These are synthetic tooling fixtures,
not a validated oscillator design.

The native lane pins each source hash and compares repeated KiCad netlist and
ERC exports on both supported versions. The authored map supplies the target
load and stray range independently of the schematic.

The unknown-bridge fault retains the fitted C3 bridge with an unsupported
value. Coverage must remain incomplete with the same observed pin nets.

The custom-reference fault retains the unknown-value capacitor bridge under X3.
