# Named-variant parts review data route

This route derives review quantities from one declared native assembly
variant. It requires current project sources, a current parts receipt, current
findings evidence, a source-bound parts catalog, and complete retained native
variant artifacts. Historical parts/BOM comparison remains a separate route.

## Route and owners

| Stage                     | Owner                              | Data responsibility                                                                                                                                                          |
| ------------------------- | ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Admission                 | `variant_parts_review.py`          | Resolve the project, capture current source identity, admit selected parts and findings receipts, validate the native summary and catalog, and assemble typed inputs.        |
| Native observation        | `cross_probe_variant.py`           | Capture nine retained artifact identities and bytes; verify declared commands and parse the named netlist, component identity, and PCB position exports from those captures. |
| Population reconciliation | `variant_parts_population.py`      | Match case-insensitive schematic references, part ID, value, footprint, DNP state, and fitted PCB positions; return accepted components and unresolved references.           |
| Purchasing plan           | `purchasing.py`                    | Apply the existing catalog, preference, and part-ID policy to the reconciled components.                                                                                     |
| CSV artifacts             | `purchasing_review_csv.py`         | Render formula-safe review CSV and, only for a ready plan, the supplier CSV.                                                                                                 |
| Freshness and publication | `variant_parts_review_evidence.py` | Reopen and reproduce captured inputs, build the nested cross-probe receipt in a private stage, verify every staged byte and inventory, then publish atomically.              |
| Presentation              | `variant_parts_review_html.py`     | Render the report and its variant-bound navigation links.                                                                                                                    |

The native observation represents each of its nine artifacts as a typed
`VariantArtifactCapture` containing the portable repository path, resolved
absolute path, digest, and captured bytes. It parses command evidence, the
netlist, purchasing component identity, and both position exports from those
retained bytes. Before returning, it revalidates each captured path and digest
against the current project tree. This keeps the population used for planning
tied to the exact native artifacts recorded by the receipt while detecting
changes during the observation.

## Freshness and publication boundary

`VariantPartsReviewInputs` freezes the current source-hash inventory and
retains the project configuration, selected report receipts, summary and
catalog identities, native observation, purchasing plan, and unresolved
population. Verification runs before rendering and again inside the shared
source-bound publisher. It checks that configuration and project sources are
current, selected receipts are byte-identical, both reports describe the
current source inventory, native summary and catalog digests still match, the
named variant observation reproduces, and the purchasing plan remains the
canonical result of that observation.

The complete receipt is written under a private same-filesystem staging
directory. The nested navigation report is first created in that stage, then
rebound to its final `navigation/` path before the parent report is serialized.
The final verifier checks report identities, rendered HTML, CSV bytes, nested
navigation JSON and page, digest indexes, and the exact top-level and nested
file inventories. Any changed input or output removes both the stage and the
reserved final directory. Only a verified stage is atomically published.

## State and authority

Only fitted schematic components with a matching fitted PCB position and a
usable value, footprint, and `PART_ID` contribute quantities. DNP and
BOM-excluded components remain visible but contribute no order quantity.
Unmatched fitted references remain in `unresolved.csv`, add the existing
`VARIANT_POPULATION_MISMATCH` finding, and keep the plan at `NEEDS_PARTS`, so
the supplier CSV is omitted. The standard purchasing planner still owns
catalog identity and part approval checks.

The report remains a review artifact. It does not authorize purchasing,
assembly, electrical approval, or release. The public report schema, artifact
names, CLI/MCP operation, and current-source versus historical-source
distinction are unchanged.

## Verification

Prior to the incremental capture change, the variant review, named-variant
observation, cross-probe, purchasing, parts-workflow, and report-architecture
selection passed 68 tests, including CLI/MCP parity and a late source mutation
that leaves no partial receipt. The `VariantArtifactCapture` changes described
above were not test-run. Ruff check/format, project-aware Pyright with the
checkout interpreter, `py_compile`, and scoped `git diff --check` passed for
the changed Python and route-document files. Full CI and exact native KiCad
were not run.
