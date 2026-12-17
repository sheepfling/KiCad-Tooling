# Synthetic bus-member ERC control

A DATA[0..3] bus connects graphically through a bus entry to DATA0.
The native test changes the member label to OTHER for the fault and
compares default and ignored ERC settings. An unrelated dangling-label
diagnostic remains in all cases.

The bus-to-net control removes the entry and attaches the net wire directly
to the bus. The native test compares Error, Warning and Ignore with the
proper bus-entry control.
