# Review a measured temperature envelope

Import one project-owned temperature CSV with `kicad-team measured-series`
first. Thermal review reads that saved receipt, a project-owned capture record,
and an optional authored temperature requirement. It writes a source-linked
offline plot and structured result under ignored `build/thermal-review/`.

The capture record binds the channel to the exact source CSV bytes and records
the project's test conditions, capture time, instrument label, and origin
claim:

```json
{
  "schema_version": "1",
  "kind": "temperature_envelope",
  "project_id": "controller",
  "test_id": "regulator-load",
  "source_csv": "examples/projects/controller/docs/thermal.csv",
  "source_sha256": "<64-character SHA-256 of thermal.csv>",
  "channel": "temp_case",
  "unit": "degC",
  "conditions": {"load": "300 mA", "ambient": "25 degC", "location": "U1 case"},
  "captured_at": "2026-11-11T10:00:00Z",
  "instrument": "Thermocouple logger",
  "recorded_origin": "bench"
}
```

An authored requirement must select the same project, test, channel, unit, and
condition values. Bounds are inclusive; any sample below the minimum or above
the maximum fails:

```json
{
  "schema_version": "1",
  "kind": "temperature_envelope",
  "project_id": "controller",
  "test_id": "regulator-load",
  "channel": "temp_case",
  "unit": "degC",
  "conditions": {"load": "300 mA", "ambient": "25 degC", "location": "U1 case"},
  "limit": {"minimum_deg_c": "0", "maximum_deg_c": "80"},
  "basis": "Project-owned temperature requirement"
}
```

Both records must be regular, non-executable JSON source files in the selected
project island. The CLI selects exact inputs:

```sh
kicad-team thermal-review --root /path/to/project-checkout \
  --project controller \
  --measured-receipt build/measured-series/run-1/measured-series.json \
  --capture examples/projects/controller/docs/thermal-capture.json \
  --requirement examples/projects/controller/docs/thermal-limit.json
```

MCP `export_thermal_review` uses the same service and takes `project_id`,
`view_id`, `measured_receipt`, `capture`, and optional `requirement` when
exports are enabled. Open the returned `index.html` for the measured trace,
applicable limit guides, source identity, conditions, issues, and links to the
copied evidence. `thermal-review.json` contains the structured result.

This first thermal slice accepts only exact `degC` units; it does not convert
units. It compares every retained sample without interpolation. Missing
requirements, unsupported measurement kinds, unit or condition mismatches, and
stale source bytes are separate states and never produce a passing limit result.
Capture origin and instrument labels are project-authored claims. A case or
board sensor reading is not inferred to be semiconductor junction temperature,
and this review does not certify thermal margin, derating, or product approval.
