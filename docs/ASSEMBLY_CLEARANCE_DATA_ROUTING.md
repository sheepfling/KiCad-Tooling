# Assembly clearance data route

## Operation, intent, and evidence

The CLI wrapper and MCP visualization export call the shared
`hwrepo.assembly_clearance.build_assembly_clearance` service. It captures one
`ProjectConfigurationSources`, the declared project-source inventory, the
selected board 3D receipt and retained board GLB, and the project-owned
placement and clearance contracts. The clearance contract binds the exact
placement contract digest and supplies the authored free-space box and minimum
margin. Each contract is retained as `AssemblyContractCapture`, pairing its
portable repository path and stable file read with its digest.

The service passes the same configuration capture to
`build_assembly_review`. That review retains the observed board and enclosure
models and their identities. The clearance service checks that the nested
review report names the same placement path and digest as its captured input.
Clearance measurement uses those retained models and the authored placement and
free-space data. Missing or unusable geometry remains unassessed in the report;
no model is treated as evidence of physical fit.

## Publication and freshness

The nested assembly review is first published inside a private temporary
directory below `build/assembly-clearance`, using its own staged publisher.
Before outer publication, its report is adjusted to name the eventual final
nested path. The outer report binds the serialized child report by SHA-256 and
names the same final receipt location.

`AssemblyClearanceFreshnessEvidence` retains the project/configuration and
source identities, selected receipt and typed contract captures, the
expected nested and outer reports, and the `StagedReceiptDirectory`. Its final
check revalidates current inputs and verifies both staged receipt levels:
artifact inventories, child artifact hashes, exact child JSON, child digest in
the outer report, rendered outer HTML, and exact outer JSON. The shared
source-bound publisher atomically publishes the completed directory; failures
remove the stage, the reserved destination, and temporary preparation data.

The final layout, schema, artifact names, and CLI/MCP operation are unchanged:
`assembly/assembly-review.json`, the retained assembly assets, `index.html`,
and `assembly-clearance.json`. Existing incomplete and unassessed outcomes are
preserved. Neither report certifies fit, interference clearance, manufacturing
readiness, or approval; the clearance guide describes the measurement limits.
