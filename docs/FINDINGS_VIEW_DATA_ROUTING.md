# Findings-view data route

## Purpose and boundary

The findings view presents findings already recorded in a saved native
validation summary and, optionally, a saved design-lint report. It does not
rerun KiCad or design lint, decide project policy, or approve an electrical
design. CLI and MCP use the same `build_findings_view` operation.

## Route

| Stage                  | Owner and input                                                                                                                     | Contract and boundary                                                                                                                                                                                                                                                                         |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project capture        | `capture_project_configuration_by_id`; selected project registry entry, project manifest, checks policy, and toolchain catalog      | `ProjectConfigurationSources` binds the project configuration and exact catalog sources. Project source roots are hashed from the captured config.                                                                                                                                            |
| Native evidence        | `findings_view._artifact`, `NativeArtifacts`, `validate_native_summary_binding`; selected `summary.json` and its declared artifacts | The summary must match the selected project, current source hashes, captured toolchain catalog, and exact summary bytes. `NativeArtifacts` reads only summary-listed files and checks their digests.                                                                                          |
| Optional lint evidence | `findings_view._lint_snapshot`; saved `DesignLintReport`                                                                            | The report must refer to this project and native summary and match current source, netlist, manifest, and policy identities. A missing report remains `NOT_SUPPLIED`; a blocked report keeps its blocked status and issues. Stale or mismatched evidence stops export.                        |
| Projection             | `findings_view_native`, `findings_view_sheets`, and `findings_view_mapping`                                                         | Each `ReviewDrawingCapture` binds the parsed SVG bytes to the matching `ReviewDrawing.sha256`. `SchematicDrawingBindingResult` names the drawings, source bindings, tree digest, and issues returned by the binder. Unsupported coordinates stay unmapped and are explained in report issues. |
| Freshness              | `FindingsViewFreshnessEvidence.verify`                                                                                              | Rechecks the captured project configuration, consumed native artifacts, native summary digest, project source hashes, manifest and checks-policy digests, and the optional lint-report digest.                                                                                                |
| Publication            | `source_bound_receipt_publication.staged_source_bound_receipt`                                                                      | Drawings, `index.html`, and `review.json` are written under a same-filesystem staging directory. The final evidence check runs after all writes; success atomically renames the stage. Failure removes both staging and reserved final output.                                                |

## Result semantics

`FindingsViewReport` keeps schema version `1`, native PASS/FAIL, the optional
lint status, source hashes, retained findings, drawing identities, and the
final output directory. Its source and published-artifact digests use the
shared `SerializedPathDigestInventory`; model construction copies and freezes
both maps, and the post-render artifact map is frozen before it is installed.
Their JSON form remains path-keyed objects. `build_authorized` remains false.
Missing drawings may produce an issue in an otherwise valid review receipt; a
stale native, project, policy, or lint input fails the export rather than
becoming a clean review.

Each retained finding uses the shared immutable `FindingEvidence` contract.
Design-lint findings keep their existing candidate fingerprint when projected
into the view; native ERC/DRC fallback fingerprints include the serialized
evidence. The map remains a JSON object whose values are arrays. See the
[finding evidence route](FINDING_EVIDENCE_DATA_ROUTING.md) for the candidate,
ignore, and review identity path.

The current regression changes a retained PCB drawing while HTML is rendered.
It proves that the freshness check fails and leaves neither the final receipt
nor a staging directory. The architecture regression guards the typed
freshness owner and its use of the shared publisher. No report schema, output
layout, CLI/MCP mapping, or design-lint disposition changes.
