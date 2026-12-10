# Review saved supplier offer history

`supplier-timeline` displays manually captured `SourcingSnapshot` receipts for one
saved, source-bound BOM. Select three to thirty-two distinct snapshots inside
the checkout's generated `build/` tree. The view preserves the order supplied
by the CLI or MCP tool; it does not infer chronology from labels, timestamps,
or Git commits.

Each row is scoped to one catalog part, supplier, SKU, quantity break, and
currency. A change of currency begins a separate series. The chart plots the
package-adjusted extended cost in currency minor units only when the BOM
quantity, unit price, and both explicit packaging terms support that estimate.
Missing offers remain gaps; missing prices and packaging terms remain
unavailable. The adjacent table shows every point's captured fields, including
the requested and order quantities.

Snapshot freshness is calculated from the explicit `--as-of` date and
`--max-age-days` limit. Future and stale snapshots remain visible and produce
review issues. Local catalog identity checks are reported for each selected
snapshot. The parts receipt, all snapshots, source identities, and hashes are
retained with the offline `index.html` and `supplier-timeline.json` report.
Report schema version 2 preserves parts-source freshness as `CURRENT`, `STALE`,
or `UNAVAILABLE`, including its reason and path. The legacy
`parts_source_current` boolean remains consistency-checked.

```sh
kicad-team supplier-timeline --root /path/to/project-checkout \
  --project controller \
  --parts-receipt build/parts/review/report.json \
  --snapshot early=build/sourcing/early.json \
  --snapshot middle=build/sourcing/middle.json \
  --snapshot recent=build/sourcing/recent.json \
  --as-of 2026-11-01 --max-age-days 30 --format json
```

MCP `export_supplier_timeline` accepts the same project, parts receipt,
as-of date, age limit, and an ordered `points` array of `{ "label": "...",
"snapshot": "build/sourcing/...json" }` objects. Both surfaces call the same
typed service and write a fresh ignored `build/supplier-timeline/` receipt.

Captured availability and lead times are historical supplier claims, not live
stock checks. The report never converts currencies, chooses a supplier,
substitutes a part, places an order, or grants purchase, build, release, or
engineering approval.
