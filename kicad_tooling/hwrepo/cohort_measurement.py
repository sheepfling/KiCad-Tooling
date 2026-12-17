"""Summarize a reviewed cohort record with python -I -m."""

import argparse
import json
from pathlib import Path

from .cohort_measurement_models import CohortMeasurement
from .cohort_measurement_summary import summarize_cohort_measurement
from .contracts import read_model
from .evidence import digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="Reviewed measurement JSON")
    parser.add_argument("--evidence", type=Path, required=True, help="Local reviewed evidence file")
    args = parser.parse_args()
    record = read_model(args.record, CohortMeasurement)
    if digest(args.evidence) != record.evidence_sha256:
        parser.error("Evidence file does not match the recorded SHA-256")
    print(json.dumps(summarize_cohort_measurement(record), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
