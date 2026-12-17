# Synthetic thermal-spoke minimum fixtures

The board edge cuts one of four thermal spokes at J1. The starved board
moves the zone boundary through the pad. Native DRC refills zones before
checking. The settings independently exercise counts 0, 2, 3, 4 and the
absent-setting default of 2 on KiCad 10.0.0 and 10.0.5.

Other diagnostics on these minimal boards are outside this fixture. The
setting comparison does not prove actual spoke geometry or current capacity.

SHA-256

- `board.kicad_pcb`: `737e7245aa8a2b9646a9e0eec776593bcb4d0be0b3b122eac9682ab9ec1c56cd`
- `boundary.kicad_pro`: `c8c485375f4379f629390b53822d89e50f1bf42b3eda7a0c256151431ef3904b`
- `default.kicad_pro`: `c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3`
- `disabled.kicad_pro`: `524ffd30c8c016e4b27e4ec5505eb22cf9c9d1a3f90eb174a11a6b8d17dcfda4`
- `enforced.kicad_pro`: `902e2107a17fd316e07268a3822a4b6a8b10490a820fb2f526954a55725f4365`
- `starved.kicad_pcb`: `71893d93efff2f505b07e8e4e9bbfcc741e07a13dbd487919b77be3d5d33c871`
- `underconfigured.kicad_pro`: `b99fbe6cfc222853d9ee981fef54e49886ea2b2c28535e61f7a1900d35f23769`
