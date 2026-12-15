# Board-wide track-width minimum fixtures

These are tooling-owned synthetic inputs. `board.kicad_pcb` contains four
0.3 mm track segments. The KiCad project settings set the board-wide
`min_track_width` to 0.4 mm (`enforced`), 0.3 mm (`boundary`), 0.2 mm
(`underconfigured`), or omit the setting (`default`). Native DRC should report
`track_width` for the enforced case, accept the inclusive 0.3 mm boundary, and
miss the 0.3 mm tracks with the lower or absent setting. Other DRC violations
on this deliberately minimal board are ignored by the regression.

The board geometry is synthetic and locally owned by this tooling repository;
it contains no project, customer, or product source. Native settings and
requirement maps are independently authored test inputs. A matching setting
does not prove every route is wide enough or establish copper ampacity.

SHA-256:

- `board.kicad_pcb`: `33b4a81dc913665c68e24329bd51c19f4fe06594e3b7b9adcc3325c8557d4a64`
- `boundary.kicad_pro`: `0ad39cd535770f716eb3ba636e8e6a51aff7e18362181cf30317ec7fe2055f46`
- `default.kicad_pro`: `289c5d03b70dd3fec39369a06583ed9c43c822b7e6ecacf86704b9ff746707f0`
- `enforced.kicad_pro`: `48105239cb519204c3622b002d2b64c8b64fb8dd8c5a5a57aec796ba48d76146`
- `underconfigured.kicad_pro`: `278462028fa6c4bbd2f45663cfe15abd16bc085e6868421e095d64e3150b5ab2`
