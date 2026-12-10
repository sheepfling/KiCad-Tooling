# Review simulation waveforms

Install the optional `charts` extra, then export plots from a saved electrical
analysis receipt in the project checkout:

```sh
kicad-team electrical-charts --receipt build/electrical/<run>/electrical.json
```

The exporter checks retained inputs against the analysis receipt and writes a
fresh chart receipt under `build/`. Open its `index.html` to choose a case. Each
available transient or AC case has an offline interactive page, PNG, SVG, and
CSV containing the complete retained samples. The page groups traces by unit,
lets you show or hide traces, links value and phase cursors, supports horizontal
drag zoom and reset, and moves the cursor with arrow keys when a plot is focused.
Trace controls identify the measurement ID and its exact authored simulator
expression so the plotted quantity is visible during review.
AC frequency is logarithmic and derived phase is unwrapped in degrees. A phase
panel appears only when the saved vectors support it. The page keeps at most
4,000 display points per trace, including endpoints and value/phase extrema;
the CSV retains every native sample. Comparable scalar minimum/maximum limits
appear as dashed guides clipped to the authored measurement window and visible
zoom range. They are guides for the saved window statistic, not pointwise tests.
Peak-to-peak limits are differences and derived complex magnitudes do not get
absolute-value guides. Each case page also lists the exact saved measurement,
delay, and waveform-coverage checks, including observed values, units, details,
and explicitly absent expected checks; chart export does not recompute their
status. Its evidence table lists each case's exact design-source and model-input
paths with their recorded SHA-256 values, alongside the analysis, requirements,
and waveform hashes and the authored case basis. It compares those files with
the saved analysis input inventory and reports each as `CURRENT`, `CHANGED`,
`MISSING`, or `UNAVAILABLE` at chart-export time; changed files include the
observed digest. This is a freshness observation for the page, not a guarantee
that files remain unchanged after export. The viewer uses no network resources
and does not rerun the simulator. MCP `export_electrical_charts` uses the same
service when exports are enabled.

High-frequency case pages also show the contract's authored basis, reference
frequency, and rise time. These shared settings are read from the exact retained
requirements file named by the page's hash; they describe the reviewed model
contract and do not validate its stimulus or physical fidelity.

The structured chart receipt retains the requirements-file SHA-256 and the
authored grounding and power requirement modes. Their CSV files are emitted only
for `required` sections; `pending` and `not_applicable` remain distinguishable in
the receipt and CLI text even though neither produces a CSV. Older chart receipts
without this source context remain readable and are treated as legacy.

For transient delay checks, the interactive page also plots the retained
trigger and target vectors and shows each project-authored threshold as a dashed
guide over its search interval. Each guide labels its trigger/target role, edge
direction, and selected occurrence. The page includes the requirements-file
hash. Guides do not identify a crossing time or recompute the delay; the
displayed status and observed interval remain the values saved in the analysis
receipt.

When a transient case includes an average or RMS measurement, each trace has
two panels: a full-run overview, including startup, and a detail of that
measurement's own window. Their axes scale independently so a startup spike
does not hide small steady-state variations. The shaded region identifies the
authored measurement window; average and RMS limits apply to that window's
statistic, not to every individual sample. Other transient cases show the full
run. AC charts retain their frequency scale and applicable phase displays.

## Compare two saved AC runs

Select one matching case and measurement from two distinct electrical analysis
receipts in the same project:

```sh
kicad-team electrical-ac-comparison --root /path/to/project-checkout \
  --project controller \
  --baseline build/electrical/baseline/electrical.json \
  --candidate build/electrical/candidate/electrical.json \
  --case passband --measure gain --format json
```

MCP `compare_electrical_ac_runs` takes `project_id`, `baseline`, `candidate`,
`case_id`, `measure_id`, and a fresh `view_id` when exports are enabled. Both
surfaces use the same typed service. The comparison checks each saved report,
requirements file, and waveform against its retained hash. It requires the
same measurement expression, statistic, unit, and scalar or derived-magnitude
meaning; different source revisions and frequency grids can be shown together.
The offline overlay uses each run's own frequency samples without interpolation,
marks disjoint ranges, and retains full CSV and requirements copies. The report
records both source input hash inventories and original analysis statuses.
It does not claim that either historical run applies to today's checkout.

These plots represent saved ngspice model output and declared measurements.
Their cursors show nearest **displayed** samples; consult the full CSV for exact
numeric review. They do not import arbitrary measurement files or establish
physical behavior, bandwidth, stability margin, or acceptance across runs.
For project-owned CSV measurements, use the separate
[measured-series importer](MEASURED_SERIES.md) with explicit time and unit mappings.
