# Synthetic PART_ID scoped connector peer fixtures

These KiCad schematics exercise the missing-metadata partial-open review when
matching connector aliases have no common-net anchor. Both symbols have the
same synthetic `PART_ID`, value, footprint, and complete two-pin inventory.
Pin 1 has one assigned peer and one explicit no-connect; J2's pin function is
unnamed. Pin 2 is assigned to a different net on each connector, so it cannot
serve as a common anchor.

| Fixture             | Pin 1                                       | Pin 2                                     | Expected result                                  |
| ------------------- | ------------------------------------------- | ----------------------------------------- | ------------------------------------------------ |
| `fault.kicad_sch`   | J1 on `UART_RX_NET`; J2 explicit no-connect | Separate `ANCHOR_J1` and `ANCHOR_J2` nets | REVIEW for pin 1, scoped by exact shared PART_ID |
| `control.kicad_sch` | Both peers on `SHARED_PORT`                 | Separate `ANCHOR_J1` and `ANCHOR_J2` nets | No finding                                       |

The identifier is only a similarity clue for review. It does not prove the
connectors have the same electrical role, require the same connection, or have
continuous PCB copper. These fixtures are synthetic and not for manufacture.

SHA-256 source digests:

- `fault.kicad_sch`: `b729d6717979ab61a961fe1080313315f0383c3c000fcdf07cb3bcbf4fcf8aec`
- `control.kicad_sch`: `594d33a94fe7dacf71dab1b91d753925270b5691259c984a1b6bda3776db9942`

The exact-version native regression runs through:

```sh
KICAD_RUN_NATIVE_CONNECTOR_FIXTURES=1 \
  .venv/bin/python -I -B -m pytest -q \
  tests/test_connector_footprint_peer_missing_metadata_open_native_fixture_lane.py \
  -m 'design_lint and native_kicad and design_lint_rule(rule_id="connector.footprint_peer_pin_missing_metadata_open_outlier")'
```
