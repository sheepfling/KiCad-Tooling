# Project verification data routing

## User decision

Project verification answers whether one selected project passed at the
requested `portable`, `native`, or `electrical` depth. A `PASS` must be backed
by stable checkout inputs and every stage required by that depth. It does not
authorize a build, approve electrical safety, or establish manufacturing
readiness.

## Evidence route and owners

- **Project selection:** `project_configuration_sources.capture_project_configuration_by_id`
  captures the selected manifest, checks contract, toolchain catalog, and
  role-tagged project configuration identity.
- **Portable checks:** `project_static_pipeline.run_project_static_pipeline_capture`
  and `ProjectStaticPipelineReport` own governance, repository, product,
  generation, and project-test outcomes plus before/after checkout-input
  inventories. A portable `PASS` requires every stage to pass and the current
  checkout capture to be `STABLE`.
- **Native readiness and execution:**
  `project_verification_native.run_native_verification_stage` owns
  `TemplateDoctorReport`, the selected `local` or `container` runner, container
  command evidence, and the source-bound native summary.
- **Per-project native result:** `native_project_validation.validate_project`
  and `ValidationSummary` retain versioned check outcomes, exact
  project/configuration identity, source capture, and artifact digests.
  Schema-v2 `PASS` requires stable source evidence and passing required
  baseline checks.
- **Native aggregate:** `CheckAllSummary` in
  `native_project_check_models.py` rejects schema-v2 `PASS` unless project rows
  are present and governance, repository, product-policy, and every project
  row pass. Schema-v1 stays readable under its historical contract.
- **Electrical analysis:** `electrical_runner.analyze_request` runs only at
  electrical depth. An electrical `PASS` requires a passing electrical report.
- **Public result:** `project_verification.verify_request` and
  `ProjectVerificationReport` carry the requested depth, runner, stage reports,
  command receipts, failures, and next actions into the shared CLI/MCP result.

## Pass contract and compatibility

Current verification writes report schema 2. Its aggregate status replays in
both directions from the selected-depth evidence: `PASS` requires a passing
portable report with a `STABLE` checkout-input comparison, and `FAIL` cannot
be stored when that complete selected-depth evidence passes. A failed run may
omit stages that it did not reach; that missing required evidence is itself a
valid failure basis. Native and electrical depths also require a passing
native doctor and native summary, passing selected project rows, and a
selected runner. Container depth requires successful dependency and native
command receipts; local depth does not carry container command receipts.
Electrical depth additionally requires `doctor.electrical_requested` and a
passing electrical report. `ERROR` requires non-empty error detail, and a
schema-v2 `FAIL` cannot carry that error field.

Schema-1 verification receipts remain readable. Their optional stages cannot
be treated as evidence that a current `PASS` met the newer depth contract;
review and playtest consumers retain the distinction between parsing an old
receipt and validating a current run. A failed current run may legitimately
omit stages that were not reached; their absence remains visible as `NOT_RUN`
in the human summary and as `null` in the typed report.

`ProjectStaticPipelineReport`, schema-v2 `CheckAllSummary`, schema-v2
`ValidationSummary`, and schema-v2 `ProjectVerificationReport` validate their
own aggregate status bases. The selected project operation remains the owner
of required/optional policy; the shared models validate reported outcomes
without deciding which checks a project must run. Schema-v1 verification
receipts remain under their historical compatibility contract.

## Surfaces and regressions

CLI `kicad_tooling.verify` and MCP `check_project` call the same
`verify_request` operation and serialize the same typed schema-v2 report. The
surface registry describes that additive versioned output contract. Tests
cover stage aggregation, schema-v1 readability, per-depth schema-v2 evidence,
command outcomes, and existing CLI/MCP parity. Source/test ownership is
recorded in `quality-gates.toml`.
