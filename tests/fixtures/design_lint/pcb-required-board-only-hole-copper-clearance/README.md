# Synthetic board-only NPTH copper-clearance fixtures

These source-owned KiCad boards contain one synthetic 3.2 mm H1 NPTH and an
unconnected U1 fixture. A custom `physical_hole_clearance` rule requires at
least 0.5 mm from H1 to every copper layer using the `*.Cu` layer wildcard.
The front and back fault boards put a 0.2 mm track centerline 0.55 mm from
the hole's outer wall, leaving 0.45 mm copper clearance. The 0.2 mm track
width meets KiCad's default minimum width; the control places both tracks
farther away.
All three boards remain above the default 0.25 mm hole clearance, so native
default DRC alone does not report this requirement.

The native regression runs against digest-pinned KiCad 10.0.0 and 10.0.5
images. KiCad 10.0.5 reports the authored named-rule fault on both F.Cu and
B.Cu and produces no named-rule violation for the control. KiCad 10.0.0 does
not apply the conditional rule to the faults and is recorded as unsupported
for this gate. This lane checks the named clearance result only; it does not
claim that the deliberately minimal boards are free of unrelated DRC findings.

Every name, coordinate, footprint, and rule here is synthetic. No external
project board or proprietary source was used.
