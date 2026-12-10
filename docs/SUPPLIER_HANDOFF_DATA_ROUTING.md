# Supplier handoff data routing

## Capability ownership

`hwrepo/supplier_handoff.py` owns review preparation and the single-attempt
DigiKey submission workflow. `hwrepo/supplier_handoff_models.py` owns the
serialized handoff plan/report and the internal `SupplierPartsReviewCapture`.
The parts CLI and MCP adapter use these same operations.

## Selected parts review capture

The source handoff begins with an explicitly selected generated parts-review
receipt. `_capture_parts_review()` reads its exact bytes once, validates them
as a `PurchasingReport`, and checks the selected project, current source
hashes, required policy inputs, netlist digest, and recomputed purchasing plan.
It returns one immutable internal value:

```text
SupplierPartsReviewCapture
├── source_path: RepositoryPath
├── report: PurchasingReport
└── sha256: Digest
```

Both preparation and submission consume this named capture. Preparation uses
its path and digest in the handoff plan and precondition inventory. Submission
compares the recaptured path and digest with the saved plan before rebuilding
the outgoing payload. A stale, mismatched, or unavailable review blocks the
handoff.

The persisted `SupplierHandoffPlan` owns two distinct typed indexes:
`source_hashes` records authored project-source bytes, while `preconditions`
also records required policy and generated-receipt inputs and explicit absence.
The model copies and freezes both indexes with the shared source-state owners;
their JSON representation remains path-to-digest objects.

## Preparation and submission route

```text
selected parts-review receipt
  → stable bytes + digest
  → validated PurchasingReport
  → current source/policy/netlist/catalog reconciliation
  → SupplierPartsReviewCapture(path, report, sha256)
  → DigiKey payload + payload digest
  → SupplierHandoffPlan and PREPARED receipt
  → explicit submit request with handoff digest
  → one durable UNCERTAIN attempt receipt
  → single external request, then SENT / UNCERTAIN / BLOCKED outcome
```

Preparation is local and does not contact DigiKey. Submission verifies the
plan and parts review again, reserves the durable attempt receipt before the
external request, and does not retry an uncertain delivery. The serialized
plan/report schemas, CLI/MCP contract, purchase authorization, and build
authorization remain unchanged and false.

## Attempt outcome evidence

`SupplierHandoffReport` validates each outcome against its evidence:

| Status       | Attempt receipt | Supplier URL | Issues   |
| ------------ | --------------- | ------------ | -------- |
| `PREPARED`   | Absent          | Absent       | Empty    |
| `SENT`       | Required        | Required     | Empty    |
| `UNCERTAIN`  | Required        | Absent       | Required |
| `BLOCKED`    | Required        | Optional     | Required |

`BLOCKED` may retain a URL when the supplier returned one but the final local
freshness check then failed. The receipt preserves possible external delivery
evidence while marking the handoff unusable for another submission. Attempt
transitions reconstruct the report through its validator; they do not use
unvalidated Pydantic `model_copy(update=...)` changes. The JSON fields and
schema version stay the same.

The separate `payload.json` review copy is reread as a regular bounded file
before each submission check and compared byte-for-byte with the canonical
payload embedded in `handoff.json`. A missing or changed copy blocks the
external request, so the disclosure the operator inspected remains the
payload represented by the submitted plan.
