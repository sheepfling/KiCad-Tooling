# Synthetic passive connector supply divergence fixtures

These tooling-owned schematics isolate a named supply function (`VCC`) on
native `passive` connector pin 2. Pin 1 is a generic common-net anchor. The
fault assigns the VCC contacts to separate nets; the control assigns both VCC
contacts to one net. Both aliases have complete matching native pin metadata
and no `PART_ID`.

The source SHA-256 digests are:

| Case    | SHA-256                                                            |
| ------- | ------------------------------------------------------------------ |
| Fault   | `8fd71bb07b9bb6a9b8e312b18e482477f638fc73d2592f19a1d9e1e193238736` |
| Control | `52fe1fee0412c8186c0169e88c0dae4b2c9f5c7e1c054aeab1b78c126cd132c3` |

The native lane uses the repository's digest-pinned KiCad 10.0.0 and 10.0.5
images. It checks that the exported function, assignments, and normalized
netlist remain stable across repeated exports. It does not establish that
separately named supply nets are electrically wrong or should be joined.
