# Import measured time series

Install the optional chart dependency and place a UTF-8 CSV inside the selected
project island. Select the exact header used for time and declare its input
format: `s`, `ms`, `us`, `ns`, or `iso8601`. ISO 8601 timestamps need a UTC offset.
Declare each plotted channel as `COLUMN=UNIT`; up to eight channels are accepted.

```sh
python -m pip install -e '.[charts]'
kicad-team measured-series --root /path/to/project-checkout \
  --project controller \
  --source examples/projects/controller/docs/measurement.csv \
  --time-column timestamp --time-unit iso8601 \
  --channel voltage=V --channel current=A --format json
```

The importer accepts one CSV up to 8 MiB and 100,000 strictly ordered samples.
It writes a fresh ignored `build/measured-series/` receipt containing the
original `source.csv`, a `data.csv` with full precision seconds and channel
values, a PNG and SVG plot, and `measured-series.json`. The report records the
selected columns and units, source path and SHA-256, artifact hashes, sample
count, and any parse or plot error. A malformed file still gets a failure
receipt with the original bytes. Source paths must belong to the selected
project island and cannot be linked, executable, hidden, or generated files.
The receipt is published atomically after its staged files and source identity
are rechecked. A failure observed during import can produce an explicit `FAIL`
receipt; a late source or artifact change aborts publication and leaves no
partial receipt. See the [measured-series data route](MEASURED_SERIES_DATA_ROUTING.md)
for the ownership and freshness contract.

MCP `import_measured_time_series` uses the same mappings and service when
exports are enabled; `channels` is an array of `COLUMN=UNIT` strings. Its
`view_id` names a fresh receipt. The plot uses elapsed seconds, grouping
channels by the declared unit, while the retained CSV keeps absolute seconds
(UTC seconds for ISO 8601 input). `source.csv` preserves every original byte;
`data.csv` retains exact decimal channel values and converted time. The plot
uses floating-point coordinates only for display.

## Compare two saved runs

Select two successful receipts for the same project and one exact channel name.
Declare whether their timestamps should be shown as absolute seconds or elapsed
seconds from each run's first sample:

```sh
kicad-team measured-comparison --root /path/to/project-checkout \
  --project controller \
  --baseline build/measured-series/baseline/measured-series.json \
  --candidate build/measured-series/candidate/measured-series.json \
  --channel voltage --alignment elapsed --format json
```

MCP `compare_measured_runs` takes `project_id`, `baseline`, `candidate`,
`channel`, `alignment`, and a fresh `view_id` when exports are enabled. The
shared service verifies both saved reports, all recorded measurement artifacts,
sample counts, and exact channel units before plotting. A changed or missing
project source is labeled historical; the saved source CSV remains hash-checked.
The offline page overlays both traces, lets reviewers show or hide a run, and
reports the nearest displayed values on hover. It retains both full original
CSVs. For large runs, the display preserves endpoints and per-bucket extrema;
the saved CSVs remain the full-precision evidence. It shows whether the selected
time windows overlap. By default it does not interpolate, infer matching test
conditions, or apply acceptance limits.

Comparison receipts are staged privately and revalidated against both captured
runs before publication. If a selected receipt, source, optional voltage input,
or staged artifact changes during the operation, it leaves no partial final
receipt. See the [measured-comparison data route](MEASURED_COMPARISON_DATA_ROUTING.md)
for the source, evidence, and publication contract.

### Compare runs with an explicit interpolation policy

When sample grids differ, an optional descriptive difference layer can use a
linear policy with a required maximum adjacent-sample gap:

```sh
kicad-team measured-comparison --root /path/to/project-checkout \
  --project controller \
  --baseline build/measured-series/baseline/measured-series.json \
  --candidate build/measured-series/candidate/measured-series.json \
  --channel voltage --alignment elapsed \
  --interpolation linear --max-gap-s 0.01 --format json
```

MCP `compare_measured_runs` accepts the same `interpolation: "linear"` and
`max_gap_s` inputs together. The service evaluates the union of original sample
times only inside the two runs' shared interval. A value is interpolated only
between its adjacent original samples and only when that bracket is no wider
than `max_gap_s`; it never extrapolates. The page adds a candidate-minus-baseline
plot with a hover cursor and keyboard stepping over the bounded displayed
comparable points. Excluded gaps remain breaks in the curve; the cursor snaps
only to a displayed comparable point and never estimates an excluded grid value.
A full `aligned-difference.csv` labels exact, interpolated, and
gap-excluded points. Derived values use 50-digit decimal precision; original
sample CSVs remain unchanged and hash-verified. The difference layer is
descriptive and does not change voltage acceptance, which checks each run's
exact retained samples independently.

### Compare two voltage runs against one requirement

When both runs have project-owned capture records and share one authored voltage
requirement, add the three explicit inputs to the comparison:

```sh
kicad-team measured-comparison --root /path/to/project-checkout \
  --project controller \
  --baseline build/measured-series/baseline/measured-series.json \
  --candidate build/measured-series/candidate/measured-series.json \
  --channel vout --alignment elapsed \
  --baseline-capture examples/projects/controller/docs/baseline-capture.json \
  --candidate-capture examples/projects/controller/docs/candidate-capture.json \
  --requirement examples/projects/controller/docs/voltage-requirement.json \
  --format json
```

MCP `compare_measured_runs` accepts the matching `baseline_capture`,
`candidate_capture`, and `requirement` paths together. Each capture must bind to
the selected receipt's exact CSV and select the compared channel. Both runs use
the one selected requirement; its test/channel scope, exact `V` units, and
condition map must match each capture before limits apply. The report shows
separate saved statuses, observed ranges, violation counts, capture conditions,
source freshness, and retained input copies. It checks every retained sample
with exact decimal values; equality at a bound passes. Dashed limits appear
only when both run contexts make the same envelope applicable. A mismatch or
stale source stays visible as review and does not receive a passing result.

Time alignment remains explicitly absolute or elapsed. Optional difference
interpolation is a display policy only and does not make the two captures
equivalent. The comparison does not verify instruments, physical origin,
procedures, or release approval.

The importer and comparison do not establish that data came from physical
hardware. Record capture conditions in project source when they matter for
review. Treating numerical differences as pass/fail requires an explicit,
project-authored comparison contract.
