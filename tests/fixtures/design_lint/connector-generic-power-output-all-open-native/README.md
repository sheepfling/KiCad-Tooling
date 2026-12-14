# Generic connector power-output all-open fixture

These tooling-owned synthetic schematics contain two connector aliases with
distinct native symbols and matching `PART_ID`, value, footprint, pin inventory,
function names, and electrical types. Pin 1 is a generic `power_out` contact;
pin 2 is a passive `SIGNAL` anchor shared by both peers.

`fault.kicad_sch` leaves pin 1 open on both peers. `control.kicad_sch` assigns
pin 1 to the same exact net on both peers. The files were derived only from the
tooling repository's synthetic generic power-input fixture by changing the
native electrical type from `power_in` to `power_out`. They contain no project
or customer board source.

Native exports establish the KiCad symbol metadata and schematic assignments
used by the heuristic. They do not establish connector requirements, PCB
copper continuity, or whether the open contact is a defect.
