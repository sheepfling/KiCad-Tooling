# Connector return-distribution gate inputs

These project-authored role and connector-review fixtures apply to the
tooling-owned three-port USB schematics in
`../usb-threeport-peer-reference-native/`. Both sources have two signal
contacts and one return contact on each USB connector. The gate tests a 1:1
maximum signal-to-return threshold as a fault and the exact 2:1 boundary as a
quiet control. It runs against both the split-return fault and shared-return
control. The contact ratio is independent of the schematic net names: it
neither requires nor infers a shared return net.

The role map is deliberately stored outside the schematic so it acts as an
independent project-authored expectation. The fixture is synthetic and not for
manufacture. It provides no evidence of current capacity, copper continuity,
shield termination, or isolation intent.

| Input                                                             | SHA-256                                                            |
| ----------------------------------------------------------------- | ------------------------------------------------------------------ |
| `interfaces.json`                                                 | `e3e1c81d8f62fdf4b35bba6c334a0c34e11cd67ca77fc872e8357b519005be79` |
| `connector-reviews.json`                                          | `2713fdedff91b074c817ee3072eec760348c55e3efc9954cad766edaf48f1ac5` |
| reused `../usb-threeport-peer-reference-native/fault.kicad_sch`   | `2a4f7e61d8e3da0fa3be3c9717b7d04dcf3faf86778c11b7265653e32425cba5` |
| reused `../usb-threeport-peer-reference-native/control.kicad_sch` | `d2d5760a775c59fc8ab2ce10d9d765bea9620a7ec5c472fb9b0c6b4190d981d5` |
