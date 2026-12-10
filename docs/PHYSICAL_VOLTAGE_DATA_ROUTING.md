# Physical voltage review data routing

`physical-voltage` compares a retained measured-series receipt with a selected
project-owned capture record and an optional project-authored requirement. It
reports exact sample comparisons; it does not authenticate the physical origin
or authorize a build, release, or safety decision.

## Route

1. The CLI and MCP adapters select the project, measured receipt, capture
   record, optional requirement, and ignored `build/` destination. Both call
   `build_physical_voltage_review`.
2. `load_voltage_inputs` captures the typed measured-series report and retained
   measurement artifacts, the exact capture bytes, the selected requirement
   bytes or its explicit missing/invalid/not-selected state, typed source
   freshness, and the selected channel's exact decimal samples. Required capture
   records use `ProjectModelCapture`; optional requirements use
   `OptionalProjectModelRead`, which carries path, captured bytes, digest,
   state, parsed model, and issues together. The capture records verify that
   their digests match the exact bytes parsed.
3. `evaluate_voltage_inputs` applies a limit only when the measured source and
   receipt are current, the capture and requirement identify the same test and
   channel, units are `V`, and condition maps match exactly. Missing limits,
   stale evidence, unsupported kinds, and incompatible conditions remain
   separate report states.
4. `PhysicalVoltageFreshnessEvidence` owns the selected paths and captured
   `VoltageInputs`. It reloads them before publication and after serialization;
   any change rejects publication.
5. The service writes captured capture/requirement bytes and copies eligible
   retained measurement artifacts under the shared source-bound staging
   directory, then writes `index.html` and `physical-voltage.json`. The report
   records the final receipt path. The shared publisher atomically publishes
only after the final freshness check. `PhysicalVoltageReviewReport` owns a
frozen `SerializedPathDigestInventory`; model construction copies caller maps,
while the publication copy explicitly freezes the final staged-artifact map.
The existing path-keyed JSON object remains unchanged.

A stale measured source and an omitted, missing, or invalid optional requirement remain explicit
report states if they remain unchanged during export. Source freshness distinguishes `CURRENT`,
`CHANGED`, `MISSING`, and `UNAVAILABLE`; changed files retain both expected and observed digests.
New report receipts use schema version 2 and validate the existing `source_current` projection
against the typed record. Schema version 1 receipts remain readable without invented freshness
details. A missing required measured receipt or capture record still fails input admission. If an
admitted input changes during export or serialization fails, staging and the reserved output are
removed. The report's artifact hashes cover the retained copies and HTML, not the report itself.

## Authority and surfaces

MCP export permission is enforced by the adapter; CLI and MCP use the same
typed service and report. Capture records preserve the project's claimed
instrument, conditions, and origin. Those declarations are not authenticated
physical observations. This route does not convert units or infer electrical
approval.
