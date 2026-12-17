# Synthetic hierarchical-label ERC control

The root sheet has a SIGNAL sheet pin and the child has a SIGNAL
hierarchical label. The native regression changes the child label to OTHER
for the fault and varies only the project ERC severity. The minimal sheets
also produce unrelated dangling diagnostics. The test compares only the
hierarchical mismatch diagnostics. These fixtures are not a circuit design.
