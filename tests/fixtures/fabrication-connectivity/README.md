# Exported fabrication connectivity fixtures

These tooling-owned board files are small two-layer inputs for evaluating
Gerber/Excellon connectivity against KiCad's IPC-D-356 output. The
`multilayer/` subdirectory contains four-layer fault/control boards with an
inner-copper route and a blind-via unsupported case. They were derived from
synthetic tooling fixtures; no customer or product project was used.

| Board                              | Expected artifact result         | Controlled change                                                     |
| ---------------------------------- | -------------------------------- | --------------------------------------------------------------------- |
| `clean.kicad_pcb`                  | No open or short                 | Two pads share `SIGNAL` and have a connecting top-copper track.       |
| `open.kicad_pcb`                   | One open                         | Same `SIGNAL` pad assignments with the connecting track removed.      |
| `short.kicad_pcb`                  | One short                        | Pad 2 is assigned to `RETURN` while the track still carries `SIGNAL`. |
| `isolated.kicad_pcb`               | No open or short                 | The two pads remain on separate nets with no bridge.                  |
| `via.kicad_pcb`                    | No open, short, or missing drill | A plated through via is placed on the connected `SIGNAL` track.       |
| `bottom-pad-access-code.kicad_pcb` | Access-code control              | A bottom-side SMD pad exports access code `A02` on a two-layer board. |

The missing-drill case is an artifact mutation: remove the exported PTH drill
file from the `via` output while retaining its Gerbers and IPC-D-356 file. Do
not alter the source board for this case.

SHA-256 of each board source:

| Board                              | SHA-256                                                            |
| ---------------------------------- | ------------------------------------------------------------------ |
| `clean.kicad_pcb`                  | `30fefa4885b430de40bd3b225fbc503fd57028ed318cedc21e066b44013451ef` |
| `isolated.kicad_pcb`               | `46d64d96d1b0020141aef2ce129916d93f710ae1315b07544a7b5fb9daf1531c` |
| `open.kicad_pcb`                   | `44cc75701ff0c15c2cea412af6111c9265a6e3b4c21cd2fabdd2bc4e4acb05d9` |
| `short.kicad_pcb`                  | `bc69bce2cb1c86c07c547293e0dd4611e76cb4ecfe981073f0ca3c7015ddc81d` |
| `via.kicad_pcb`                    | `e91b7b2ad41a4500ef2a8d74ae2fbd707487abf1978b6f88f942ca77997012f2` |
| `bottom-pad-access-code.kicad_pcb` | `5f060b2f3182a54220d72d5542f2e3d38247b266789f8e02a2d9fdb9c4cb5dd6` |

The fixtures exercise artifact connectivity only. They do not encode a product
pinout, require unrelated nets to be common, or establish manufacturing
approval.

## Four-layer fixtures

| Board                                                     | Expected result      | Controlled case                                                                                |
| --------------------------------------------------------- | -------------------- | ---------------------------------------------------------------------------------------------- |
| `multilayer/four-layer-clean.kicad_pcb`                   | PASS                 | Two full-stack through-hole pads connect through an In1.Cu route.                              |
| `multilayer/four-layer-land-flash.kicad_pcb`              | PASS                 | Same-layer In2.Cu route remains if both source D03 flashes are removed.                        |
| `multilayer/four-layer-shaped-land-flash.kicad_pcb`       | PASS                 | Oval and rectangular lands use 0°/90° orientations over retained inner routes.                 |
| `multilayer/four-layer-smd-land-flash.kicad_pcb`          | PASS                 | Top circle/rectangle and bottom quarter-turn oval lands are crossed by outer-layer routes.     |
| `multilayer/four-layer-smd-paste-aperture.kicad_pcb`      | PASS                 | Same source pads declare outer paste layers in both pad assignments and the board layer table. |
| `multilayer/four-layer-trapezoid-land-coverage.kicad_pcb` | UNSUPPORTED + REVIEW | Trapezoid source geometry is reported; KiCad's Gerber aperture macro remains unsupported.      |
| `multilayer/four-layer-via.kicad_pcb`                     | PASS                 | A full-stack via shares the In1.Cu route between the through-hole pads.                        |
| `multilayer/four-layer-bottom-pad-access-code.kicad_pcb`  | Access-code control  | A bottom-side SMD pad exports access code `A04` on a four-layer board.                         |
| `multilayer/four-layer-open.kicad_pcb`                    | REVIEW / `OPEN`      | Removes only the In1.Cu route.                                                                 |
| `multilayer/four-layer-short.kicad_pcb`                   | REVIEW / `SHORT`     | Assigns the second through-hole pad to `RETURN` while retaining the `SIGNAL` route.            |
| `multilayer/four-layer-blind-via.kicad_pcb`               | UNSUPPORTED          | Adds a plated via spanning only F.Cu to In1.Cu.                                                |

The native lane exports all four copper layers, drills, and IPC-D-356 twice
with each digest-pinned KiCad version. The `four-layer-via` native control is
also mutated by removing only the via flash from `In2.Cu`; the other layer lands,
plated drill, source via, and routed connectivity remain present.

| Board                                                     | SHA-256                                                            |
| --------------------------------------------------------- | ------------------------------------------------------------------ |
| `multilayer/four-layer-clean.kicad_pcb`                   | `c1a066ec478600c8fc9031c53e8d7f4a827e11ce770c9d8086917c986d9db719` |
| `multilayer/four-layer-land-flash.kicad_pcb`              | `ac1800f5dd50c4b7f51d6d0516c29aa840444f05d4849c35561efa821bfebcae` |
| `multilayer/four-layer-shaped-land-flash.kicad_pcb`       | `cc6335a99b211579a8f1c9a135a1f1d9ca87c42476f8c82f3d33af3fbd012d41` |
| `multilayer/four-layer-smd-land-flash.kicad_pcb`          | `8256500dfc397f9ecaeaa3c5adf2b05b77c13a288c4fb9e402da16d10cb1a334` |
| `multilayer/four-layer-smd-paste-aperture.kicad_pcb`      | `f86a23a0f919ca2ec7d5c81ae3cb1da29e36ab36c42cc4ace4c3823da26fefd0` |
| `multilayer/four-layer-trapezoid-land-coverage.kicad_pcb` | `eb4d9ca332687e5bb8206e1a3cfd3ad00597aeb97ca51e18cee5fa9e1b8e8e98` |
| `multilayer/four-layer-via.kicad_pcb`                     | `7917df50c740bbcaa831f7ce05acbc65da6e526e5f1e6dec9768cc9907dc877b` |
| `multilayer/four-layer-bottom-pad-access-code.kicad_pcb`  | `d1d5890475438afc01d34fcbf5c9c6b78d9543c4b57edd28ee01e413c59d7990` |
| `multilayer/four-layer-open.kicad_pcb`                    | `6fde51d4e7ac915465987032dadf4d3a174409bd35d5a9d9e2dceacbcc94dc81` |
| `multilayer/four-layer-short.kicad_pcb`                   | `77ae0433992abbe43323e79727b5fc25dc2c1478564d5543c65eaf961c387397` |
| `multilayer/four-layer-blind-via.kicad_pcb`               | `a8ee8f8f89ab06dd2d75b80522e87956d2ceee13a0ca5a264998f5caed1f34ba` |

The native source-land fault removes only the `In2.Cu` circular D03 flashes
from `four-layer-land-flash.kicad_pcb`; both inner-layer routes remain. Raster
connectivity and per-layer contact-presence checks therefore remain satisfied,
while the source-shaped land check reports the two missing round flashes.

The shaped-land control includes an oval pad at 90 degrees, a rectangular pad
at 0 degrees, and a rectangular pad at 90 degrees. Its native fault removes
only those three `In2.Cu` D03 flashes; routed copper and the other copper-layer
lands remain. A 45-degree oval or rectangle exports a Gerber aperture macro
outside the current parser subset and must remain `UNSUPPORTED`.

The SMD land control connects a full-stack through contact to top-side circular
and rectangular pads and a bottom-side 90-degree oval pad. Its native fault
removes only the two top `F.Cu` SMD flashes and the bottom `B.Cu` SMD flash;
outer-layer routes still cross each pad center. The source-land check reports
only the assigned outer copper layer for each SMD pad and does not require SMD
lands on inner copper layers.

The paste-aperture control declares the KiCad `F.Paste` and `B.Paste` layers at
board level as well as on the top-side circle/rectangle and bottom-side oval
pads. This declaration is required for the pinned KiCad versions to emit paste
Gerbers. Its native fault removes only the top paste flash at J2; the remaining
paste artwork and source connectivity are preserved.

## Gerber macro fixture

`outline-8p-aperture.gbr` is a minimal synthetic aperture fixture. It preserves
the bounded `Outline5P` through `Outline8P` macro templates emitted by the
pinned KiCad versions and an eight-vertex polygon aperture; it is used to test
the strict parser without storing another generated board project.
