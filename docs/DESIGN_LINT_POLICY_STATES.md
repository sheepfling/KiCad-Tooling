# Design-lint policy and evidence states

This note keeps six independent questions separate: what the tool catalog
claims about a rule, what project policy requests, whether its evidence is
usable, how a finding is disposed, what the lint report summarizes, and what
reconciliation can conclude. These state names have different owners; do not
collapse them into a single severity or Boolean.

## State owners and authority

### Rule maturity

`DesignLintRuleMetadata` owns `synthetic_validated`, `cohort_candidate`, and
`field_validated`. Field validation requires repository-relative reviewed
evidence paths and digests. Maturity describes the evidence behind the
predicate; it does not set a project's rule mode or authorize a block.

### Project rule decision

The catalog owns each rule's `default_mode`. A reasoned project
`DesignLintRuleOverride` may select `review`, `block`, or `off` and takes
precedence over that catalog default. `block` is not a requirement by itself;
`off` is not evidence of a clean measurement.

### Evidence applicability and freshness

Each evidence or coverage owner has its own state vocabulary. Common examples
include `NOT_REQUESTED`, `UNAVAILABLE`, `OBSERVED`, `COMPLETE`, `INCOMPLETE`,
`DISABLED`, and `BLOCKED`, but there is no universal coverage enum. An absent
or stale required input cannot be normalized to a positive result.

### Candidate disposition

`DesignLintFinding` records `OPEN`, `IGNORED`, or `RULE_OFF`. An exact
fingerprint ignore applies only to that finding. Rule-off mode takes
precedence when the same candidate is also ignored. Ignored and rule-off
findings remain in the report and reconciliation; neither changes the source
observation.

### Lint report summary

`DesignLintReport` can be returned as `BLOCKED` during preparation when a
required source/evidence binding fails. During final assembly, explicitly
blocking coverage or identity issues take priority, followed by `FAIL` for an
open block-mode finding, `REVIEW` for open findings, stale ignores, or
reviewable coverage, then `PASS`. This is not native ERC/DRC status,
electrical approval, manufacturing readiness, or build authorization.
`native_status` is separate and `build_authorized` is always false.

### Reconciliation result

`DesignLintReconciliationReport` is `BLOCKED` when the comparison is not
trustworthy, `REVIEW` when findings or source/evidence context changed, and
`UNCHANGED` otherwise. `UNCHANGED` does not accept findings or authorize a
build. A disappeared finding is a review transition, not an automatic
dismissal.

## Precedence and interpretation

1. **Evidence admission precedes rule policy.** A configured requirement with
   missing, stale, cross-project, unsupported, or internally contradictory
   evidence is resolved by its owner. Where that source is required to make the
   requested comparison, the owner blocks or withholds the affected rows; it
   must not convert stale evidence into a positive match. Whether that
   capability also blocks the overall report is explicit in its preparation
   or report policy. Optional heuristic coverage can remain review context
   while the independent heuristic scan continues.
2. **Maturity and mode are independent.** Catalog maturity describes the
   evidence behind the predicate. The default mode is a separate catalog
   choice, and a project override is a project-owned decision. Synthetic
   validation alone does not authorize a default blocking rule.
3. **Disposition applies only to emitted candidates.** An open `review`
   candidate contributes `REVIEW`; an open `block` candidate contributes
   `FAIL`; an exact ignore yields `IGNORED`; an `off` mode yields `RULE_OFF`.
   Exact ignores do not satisfy coverage. An ignore whose fingerprint is no
   longer present is stale and prompts review.
4. **Summary precedence is `BLOCKED` > `FAIL` > `REVIEW` > `PASS` once a
   condition participates in the overall report.** An early preparation
   failure or an explicitly report-gating blocked condition cannot be masked
   by a blocking finding, a review, an ignore, or a disabled rule. Not every
   field named `coverage` contributes directly to the top-level status;
   optional heuristic coverage and report-gating coverage have different
   owners and consequences. Incomplete states are interpreted by their owning
   family rather than collapsed into one global enum.
5. **Reconciliation is a separate operation.** It retains both reports'
   findings and source context. A source change can prompt review even if
   fingerprints are unchanged; an unbound or incompatible comparison blocks
   transitions rather than treating findings as removed.

`DesignLintReport.status` summarizes design-lint findings and its coverage
checks. The separately retained native status may be `PASS` or `FAIL`; neither
field should be substituted for the other. Every report remains
non-authorizing.

## Regression anchors

The current behavior is exercised across focused suites rather than by one
global state-machine test:

- [`test_design_lint_policy.py`](../tests/test_design_lint_policy.py) covers
  project `block` and `off` overrides, exact-ignore precedence, and report-gating
  `BLOCKED` coverage competing with an open block-mode finding.
- [`test_design_lint_catalog.py`](../tests/test_design_lint_catalog.py) guards
  rule ownership, maturity, fixture requirements, and current default modes.
- [`test_design_lint_candidate_catalog_boundary.py`](../tests/test_design_lint_candidate_catalog_boundary.py)
  and the project-source freshness and coverage-routing suites guard blocking
  catalog, source, and coverage failures.
- [`test_design_lint_reconciliation.py`](../tests/test_design_lint_reconciliation.py)
  covers unchanged, changed, reclassified, removed, and blocked comparisons.
- [`test_design_lint_return_label_groups.py`](../tests/test_design_lint_return_label_groups.py)
  and [`test_design_lint_schematic_coverage.py`](../tests/test_design_lint_schematic_coverage.py)
  cover exact ignores becoming stale when source changes.
- CLI/MCP parity suites guard equivalent public report and failure states.

The SA-04 focused state cases cover exact-ignore suppression of a block-mode
candidate, rule-off precedence when an exact ignore also exists,
report-gating `BLOCKED` coverage outranking an open block-mode finding, and a
source change making an exact ignore stale. Preserve the current serialized
report and fingerprint contracts unless a separately reviewed schema
migration requires a change.
