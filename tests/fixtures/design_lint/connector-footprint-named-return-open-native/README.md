# Named passive return open on a peer

Synthetic KiCad 10 fault and control for
`connector.footprint_named_return_open_outlier`. The fault leaves one
SIGNAL_GND contact open while the other peer is assigned. Pin 2 supplies
a common anchor. The control assigns both contacts.

Review the approved pinout before connecting returns. Peer similarity
cannot establish whether isolation is intentional.

SHA-256

- `fault.kicad_sch`: `7b1672bc6f5b4022e9dbe750222b0b403ed28a0a85535f4256805270d9705ecc`
- `control.kicad_sch`: `25dad68236f016a8f19d68fd35d65b8226733f6accd6a7467e38fb24016cc527`
