# Product and harness visual review

Select a product and one authored variant from the configured product index:

```sh
kicad-team product-visual --product <product-id> --variant <variant-id>
```

To inspect observed board endpoints, select one retained electrical receipt for
each related PCB project explicitly:

```sh
kicad-team product-visual --product <product-id> --variant <variant-id> \
  --electrical-receipt <project-id>=build/electrical/<run-id>
```

Repeat `--electrical-receipt` for additional boards. MCP accepts the equivalent
`electrical_receipts` object mapping project IDs to receipt paths. The view does
not discover or choose a latest run implicitly.

The MCP `export_product_visual` tool accepts `product_id`, `variant_id`, and a
fresh `view_id` when exports are enabled. Both surfaces use the same typed
service and write an ignored `build/product-visual/` receipt without running a
native KiCad command.

The offline page shows the variant's expanded assembly hierarchy, including
omitted instances, and one card per authored electrical, functional,
mechanical, or protocol relation. Cards preserve terminal ID, instance path,
pin, interface identity, harness ID, assurance, and evidence IDs. A search box
filters instances and relations. Omitted relations and broken references stay
visible; they are not silently treated as connected.

The interactive electrical trace starts at a selected terminal and follows only
included electrical relations that share exact authored terminal IDs. It shows
every reachable branch, preserves each relation's authored direction, and
highlights the matching harness schedule row. Functional, mechanical, protocol,
and omitted relations remain visible but are not traversed. An unresolved
endpoint is shown as the end of that branch. If board receipts were selected,
their endpoint rows are highlighted with project-scoped pad and net evidence,
including missing, stale, ambiguous, and external states. This is an authored
relationship explorer, not evidence of cable construction or end-to-end
continuity.

When the selected product passes its existing typed policy checks, the receipt
includes the canonical `system.json` and `harness-schedule.json` projections.
The page shows their selected-variant harness rows and links to both records.
If a part, terminal, harness, project, or assembly reference is invalid, the
page remains a review of the authored source and reports issues, while those
canonical projections are unavailable. The exact authored `product.json` and
selected `product-index.json` are retained beside the page.

`product-visual.json` records the product and variant revisions, hashes of the
product record, configured catalogs, each related project manifest, and its
current source inventory. Missing project IDs and unavailable source scopes
are shown separately. Inputs are rechecked before the receipt is committed.

Relationship arrows are **authored product claims**. When explicit current
electrical receipts are selected, the board endpoint table can show exact
project-local reference/pin matches and their native snapshot net names. Each
net stays scoped to its own PCB project; equal labels across two boards are not
joined. Missing receipts, stale evidence, missing pads, and external cable
terminals remain visible with distinct statuses. These observations do not
establish a wire through the harness, cable construction, product-level
continuity, or mechanical fit. Product open items remain visible. This view is
not build or release approval.

## Native receipt acceptance

The opt-in native acceptance lane copies the public template into temporary
test storage, captures both status-indicator boards with their digest-pinned
KiCad 10.0.5 toolchain, and passes those receipts through the CLI and MCP
exports. The offline pages and typed reports must match. The native board
observations retain KiCad's exact root-qualified net names: `UNO.J1.1` maps to
`/D13_STATUS` and `UNO.J1.2` maps to `/GND`; the cable-side terminals remain
`EXTERNAL`.

The fixture does not define an electrical analysis contract. Its native receipt
therefore records `analysis_status=NOT_CONFIGURED`; `CURRENT` describes only
the retained board snapshot and its source/tool identity. This acceptance does
not claim that electrical checks passed or establish continuity through a
harness.

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCAD-Test \
KICAD_PRODUCT_VISUAL_NATIVE_ACCEPTANCE=1 \
python -I -m pytest tests/test_product_visual_native.py -q
```
