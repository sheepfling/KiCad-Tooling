# Synthetic thermal-pad via fixture

This board is a tooling-owned KiCad fixture. It contains one 3 mm square SMD
pad on `GND` and five through vias on the same net: two well inside the pad,
one with its outer copper diameter exactly tangent to the pad edge, one centered
on the edge, and one outside the pad. All five are electrically connected. The
native regression checks pad-component membership, layer transition, count,
center distance, center containment, full-diameter containment, and via-copper
edge margin against the effective pad-copper polygon. The two interior vias
have 700 um of edge margin, the tangent via has zero margin, and the edge-
centered and outside vias are not fully contained. An authored 700 um boundary
passes while 701 um fails. The fixture does not represent a product board,
model fabrication registration tolerance, or certify thermal performance.
