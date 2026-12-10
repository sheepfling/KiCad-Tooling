# Assembly review data route

## Operation and captured inputs

The CLI and MCP visualization-export paths call
`hwrepo.assembly_review.build_assembly_review`. The operation captures one
`ProjectConfigurationSources`, the declared project-source inventory, the
selected board 3D receipt, the retained board GLB, the project-owned placement
contract, and the enclosure model state. `AssemblyReviewReport` retains the
receipt and contract identities, board and enclosure hashes, coordinate
frames, units, transform, and source hashes. Its `model_status` is typed from
the 3D inventory's closed `READY`/`REVIEW`/`FAIL` state and uses
`NOT_RECORDED` only when the selected receipt has no model inventory. Unknown
serialized values are rejected at the report boundary.

The project-owned placement contract is represented by
`AssemblyContractCapture`, which keeps its portable repository path, stable
file read, and digest together. The older tuple-returning selector remains a
compatibility adapter for existing callers.

The board and enclosure GLB checks use `AssemblyGlbCapture`: a stable file
read, its digest, and `GlbInfo` parsed from those exact retained bytes. The
shared `three_d_glb.inspect_glb_bytes` entry point uses the same structural
parser as the path-based inspector, so the review does not hash one file state
and inspect a later reopen of that path.

The board and viewer asset bytes used by the receipt are captured together in
`AssemblyReviewArtifactBytes`. Missing placement or enclosure evidence remains
`INCOMPLETE`; an authored but invalid or hash-mismatched enclosure remains
unavailable for the combined overlay. Existing review issues and status
semantics are unchanged.

## Publication and freshness

`AssemblyReviewFreshnessEvidence` owns the typed project/configuration and
source identities, selected receipt and contract digests, captured model and
viewer bytes, expected report, and `StagedReceiptDirectory`. The builder
resolves the final path before serialization so the report names its eventual
destination, then writes the models, viewer assets, HTML, and exact JSON beneath
the staging directory.

Before publication, the evidence owner rechecks project configuration and
sources, the selected receipt and placement contract, retained board and
enclosure files against the captured GLB digests. It checks the exact artifact
inventory and hashes, reconstructs the HTML, and compares the serialized
report bytes. A late source change, altered staged artifact, or incomplete
inventory removes the staging directory and reserved final path. Assembly
clearance uses the same service inside a private preparation directory before
publishing its nested child report.

The report schema, final output path, artifact names, and CLI/MCP operation are
unchanged. The viewer remains a visual overlay only; it does not assess
interference, clearance, tolerances, mating features, physical fit, or
manufacturing approval. See the
[assembly review user guide](ASSEMBLY_REVIEW.md) and
[assembly clearance route](ASSEMBLY_CLEARANCE_DATA_ROUTING.md).
