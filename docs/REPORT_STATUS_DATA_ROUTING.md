# Project report status data route

This route keeps a saved `PASS` or `FAIL` reproducible from facts retained in
the same report when the producer already defines that exact relation. Some
reports derive status from retained issues; composite reports derive it from
retained child-stage outcomes. Status does not stand in for electrical
acceptance, native validation, or approval.

## Shared invariant and owners

`hwrepo/report_status.py` owns the small shared invariant
`require_pass_fail_status_matches_issues`. It requires `PASS` when the issue
collection is empty and `FAIL` when at least one issue is retained. The helper
is generic over issue item types and only checks whether the collection is
empty; each report keeps its own issue model and source semantics.

| Report                      | Producer                                    | Retained issue type  | Regression route                                                                                                                                                             | Meaning of `PASS`                                                                                                    |
| --------------------------- | ------------------------------------------- | -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `ProjectScaffoldReport`     | `scaffold.new_project`                      | `str`                | `tests/test_project_models_architecture.py`                                                                                                                                  | The scaffold transaction completed without a recorded error.                                                         |
| `ProjectImportReport`       | `importing.import_project`                  | `str`                | `tests/test_project_models_architecture.py` and import review tests                                                                                                          | The source-bound preview completed without an issue; the receipt still requires review.                              |
| `TemplateInventoryReport`   | `inventory.inventory`                       | `PolicyIssue`        | `tests/test_project_inventory_models_architecture.py`                                                                                                                        | The configured inventory inputs were readable; this says nothing about project validation.                           |
| `GovernanceLintReport`      | `governance_lint.lint`                      | `NonEmptyText`       | `tests/test_project_static_pipeline_model_architecture.py`                                                                                                                   | The selected project and catalog governance checks retained no issues; this is not engineering acceptance.           |
| `GenerationReport`          | `project_static_pipeline.generation_report` | `NonEmptyText`       | `tests/test_project_static_pipeline_model_architecture.py` and `tests/test_project_static_pipeline_source_routing.py`                                                        | The generation checks retained no issues; this does not establish native KiCad validation or engineering approval.   |
| `ProductPolicyReport`       | `product.check`                             | `PolicyIssue`        | `tests/test_product_models_architecture.py` and `tests/test_product.py`                                                                                                      | Repository and product-policy issues are absent; `open_items` remain review guidance and may be non-empty on `PASS`. |
| `SourcingSnapshotReport`    | `sourcing.check`                            | `PolicyIssue`        | `tests/test_sourcing_report_status.py`, `tests/test_sourcing_models_architecture.py`, `tests/test_sourcing.py`, and the sourcing parity case in `tests/test_mcp_planning.py` | Local part-catalog references validated without issues; this never authorizes purchasing or a build.                 |
| `RepositoryPolicyReport`    | `repository.check_repository`               | `NonEmptyText`       | `tests/test_repository_policy_report_status.py` and `tests/test_checkout_input_inventory.py`                                                                                 | Repository source and hygiene policy checks retained no issues.                                                      |
| `DocumentationPolicyReport` | `documentation.check`                       | `DocumentationIssue` | `tests/test_documentation_model_architecture.py` and `tests/test_docs_policy.py`                                                                                             | The configured documentation graph and policy checks retained no issues.                                             |

These nine report models validate this relation when constructed, including
when loading a saved report. The wire fields and JSON shapes are unchanged.
Import receipts continue to freeze source digests and excluded-path reasons,
and `review_required` remains true.

`SourcingSnapshotReport` keeps its existing schema and non-authorizing meaning.
Its producer sets `FAIL` for catalog-read errors, duplicate supplier/SKU/
quantity-break keys, or unknown part references; otherwise it sets `PASS`.
The model now enforces that same relation when a report is constructed or
replayed from JSON. A passing sourcing report still does not validate prices,
availability, supplier claims, purchasing policy, or build authorization.

## Boundaries and next route

Apply the invariant only where the producer's status is already defined by
whether issues were retained. Reports with `PARTIAL`, `BLOCKED`, independent
child statuses, warning severity, or distinct findings need their own
replayable status basis; do not infer this relation from the field names alone.
`ForeignPcbReport` is one such composite contract: schema 2 `PASS` closes over
captured digests, a retained toolchain record, successful command evidence,
native import findings, and the dry-run preview. Its evidence requirements are documented in the
[foreign-PCB route](FOREIGN_PCB_CONVERSION_DATA_ROUTING.md).

`GovernanceLintReport` was audited across its producer, the project-static
pipeline capture-failure path, and native-summary fixtures before adding the
validator. One intentionally failed synthetic summary now retains an issue so
the child report itself remains internally valid.

`GenerationReport` was audited across its producer and direct constructors.
Successful paths retain no issues; failure paths retain the generation reason.
Its model enforces the same relation through `report_status.py`, with
regressions in the existing model-architecture and source-routing suites.

`ProjectStaticPipelineReport` has its own composite status contract rather than
the issue-only invariant. For source-bound reports, `PASS` is equivalent to
all five child stages passing and the checkout comparison being `STABLE`. The
model rejects both a `PASS` with incomplete evidence and a `FAIL` when that
complete passing evidence is retained. Its stage and capture facts remain
separate; `ProjectTestsReport.status=PASS` with `execution_state=NOT_RUN` is
still allowed by current policy.

The optional capture field remains for saved-report compatibility. An older
unbound report can still be read, but its aggregate status cannot establish
checkout stability. The current producer holds typed child-stage results until
the before/after comparison exists, then assembles the source-bound report.

The repository-wide `StaticPipelineReport` has a separate full-scope basis.
For reports with `scope="repository_static"` and a retained source comparison,
`PASS` requires passing registry, repository, documentation, product,
generation, and project-test reports; successful `rumdl` and `mdrepo`
commands; and a `STABLE` comparison. `FAIL` requires at least one of those
conditions to fail. A stable report's `source` must equal the source identity
from the comparison's before capture. Reports without a comparison remain
readable for compatibility but do not gain a replayable stability claim;
`static_only` reports keep their existing tooling-boundary contract. The
existing model-architecture and source-capture suites cover the producer and
saved-report behavior, and `quality-gates.toml` maps the model to both suites.

## Composite status route — template adoption

`adoption.adopt` retains the preflight, initialization, and portable acceptance
outcomes in `TemplateAdoptReport`. A successful report has `PASS` for all three
stages. The producer emits four stopping/failure sequences: preflight failure;
preflight pass followed by an environment stop before initialization;
initialization failure; or portable acceptance failure. Each has top-level
`FAIL`. The model rejects out-of-order stage combinations and enforces this
producer relation on construction and JSON replay.

The model keeps schema version 1 and all existing fields. `build_authorized`
remains `false`; passing adoption reports portable onboarding checks only and
does not approve a KiCad design or authorize a build. The repository-lifecycle
surface remains the existing explicit CLI-only exception in
`tool-surfaces.json`. `tests/test_template_adoption_report_status.py` covers
contradictory and replayed stage combinations; `tests/test_adoption_usability.py`
covers the producer paths.

## Policy report closure — product, repository, and documentation

`product.check` retains repository and product-policy failures as
`PolicyIssue` records and sets `FAIL` exactly when that issue tuple is
non-empty. `ProductPolicyReport` now enforces the relation on construction and
saved-report parsing. Its `open_items` map remains independent: review notes
can be present with `PASS`, and they do not change build authorization, which
remains false.

`repository.check_repository` appends a retained issue for each repository
policy violation and converts load or scan exceptions into a
`REPOSITORY_LOAD` issue. It sets `FAIL` exactly when the final issue tuple is
non-empty. `RepositoryPolicyReport` now enforces that same relation on
construction and saved-report parsing through `report_status.py`.

`documentation.check` first applies the configured, active exceptions, then
orders the remaining `DocumentationIssue` records. It sets `FAIL` exactly
when that retained tuple is non-empty. `DocumentationPolicyReport` now
enforces the producer's relation on construction and saved-report parsing.
Both owners keep their existing fields and JSON shapes; neither passing
status grants engineering approval or release authority. Direct status
controls live in `tests/test_repository_policy_report_status.py` and
`tests/test_documentation_model_architecture.py`; producer paths remain
covered by `tests/test_checkout_input_inventory.py` and
`tests/test_docs_policy.py`.
