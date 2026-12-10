# Electrical transient timing checks

Add a `delay_measures` entry to a project-authored transient case when a reviewed
requirement specifies how long one modeled signal may take to reach a threshold
after another. The check measures two explicit ngspice waveform expressions;
it does not discover rails or infer sequencing from component or pin names.

```json
"delay_measures": [
  {
    "id": "rail-b-after-rail-a",
    "basis": "Reviewed power-good timing requirement, source section and conditions",
    "trigger": {
      "expression": "V(RAIL_A)",
      "threshold": 4.5,
      "unit": "V",
      "edge": "rise",
      "occurrence": 1,
      "after_s": 0.0
    },
    "target": {
      "expression": "V(RAIL_B)",
      "threshold": 3.0,
      "unit": "V",
      "edge": "rise",
      "occurrence": 1,
      "after_s": 0.0
    },
    "minimum_s": 0.0001,
    "maximum_s": 0.01
  }
]
```

`expression` selects a voltage or current vector in that case's model. Each
crossing independently declares its threshold, unit, direction (`rise`, `fall`,
or either-direction `cross`), one-based occurrence, and absolute simulation
search start. The project author must match the declared unit to the selected
vector; the tooling does not infer vector units. The simulator measures the
interval from the selected trigger event to the selected target event. Delay
limits are inclusive and expressed in seconds. A negative interval, missing or
repeated result, non-finite result, or out-of-range interval fails the check.
At least one delay limit is required.

The case remains bound to its reviewed source hashes, model hashes, and exact
ngspice version. The generated `meas tran ... TRIG ... TARG ...` command follows
the [ngspice 47 measurement syntax](https://ngspice.sourceforge.io/docs/ngspice-47-manual.pdf).

Use this as simulation evidence for the named model and conditions. It does not
establish that a board requires sequencing, that the model matches silicon or
the PCB, or that physical startup meets the requirement. In particular, the
existing `power_sequence_map` lint checks exact schematic endpoint assignments
and topology; it does not yet bind map endpoints to simulator vectors or timing
requirements.
