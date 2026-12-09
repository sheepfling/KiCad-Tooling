# Synthetic I3C peer-reference fixtures

These standalone KiCad schematics are synthetic regression inputs marked not
for manufacture. They contain no product or contributor project data.

- `control.kicad_sch`: two distinct IC symbols on one exact I3C SDA/SCL pair
  with a common assigned reference net.
- `fault.kicad_sch`: the same signal topology with separate reference nets.

The exact-native regression verifies each source hash, exports both schematics
twice through the digest-pinned KiCad 10.0.0 and 10.0.5 images, checks repeatable
normalized netlists, and exercises the common-reference control and split-reference
review. The synthetic selector is `tests/test_i3c_peer_reference_review.py`;
the native selector is `tests/test_i3c_peer_reference_native_fixture_lane.py`.

These fixtures validate native schematic topology and deterministic lint
classification. Separate references prompt review only; they do not establish a
grounding defect, required bond, PCB connectivity, or physical continuity.

Source SHA-256:

- Control: `91f829858020d0a55b0c77edf06044066dbf2ab3e9b7c0dc87472c7ebd5ae32b`
- Fault: `0974ee8d0033a2eb523dd87302414f987ffc9bde88b6c3f466df58d8dbefc44d`
