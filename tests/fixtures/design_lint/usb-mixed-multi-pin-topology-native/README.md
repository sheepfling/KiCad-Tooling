# Mixed USB multi-pin topology fixture

This tooling-owned synthetic source pair exercises the existing configurable
`bus.usb_unmapped_multi_pin_topology` REVIEW rule. The fault starts from the
synthetic inline-protection control and joins only D+ endpoint-side labels.
The native netlist then has one shared D+ net, separate D− endpoint nets, and
U2 pins uniquely assigned on all three. The netlist does not prove that U2
passes data or identify its function.

The valid control is the synthetic direct USB schematic
[`integrated-phy-direct.kicad_sch`](../usb-data-path-native/integrated-phy-direct.kicad_sch).
It has a complete direct D+/D− pair without a multi-pin attachment. Both
sources are exported twice with digest-pinned KiCad 10.0.0 and 10.0.5 images;
the normalized native contracts must repeat exactly.

| Source                                                    | SHA-256                                                            |
| --------------------------------------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`                                         | `1e4045153eb31450c0721e8531d739e6a777fe0d5f772e86e603eb1d41440a8a` |
| `../usb-data-path-native/integrated-phy-direct.kicad_sch` | `e93371b78de2ba8c473ccde0579e551d0da0b44b5d9ed417473ab1dd63781d27` |

The native regression requires no external project checkout:

```sh
KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES=1 \
  .venv/bin/python -I -m pytest \
  tests/test_usb_mixed_multi_pin_topology.py \
  tests/test_usb_mixed_multi_pin_topology_native.py \
  -m 'design_lint and interface_lint and design_lint_rule(rule_id="bus.usb_unmapped_multi_pin_topology")'
```

The rule asks for exact project-authored path coverage when the three-net
pattern is unmapped. It does not claim a confirmed path, electrical defect,
protection function, common reference, or manufacturing decision. No cohort or
product project source is included.
