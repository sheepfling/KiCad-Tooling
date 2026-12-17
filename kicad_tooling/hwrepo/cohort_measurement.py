"""Summarize a reviewed cohort record with python -I -m."""

import argparse
import json
from pathlib import Path

from .cohort_measurement_models import CohortMeasurement
from .cohort_measurement_summary import summarize_cohort_measurement
from .cohort_review_evidence import CohortReviewEvidence
from .contracts import parse_model_text, read_regular_bytes
from .evidence import digest_bytes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="Reviewed measurement JSON")
    parser.add_argument("--evidence", type=Path, required=True, help="Local reviewed evidence file")
    parser.add_argument(
        "--structured-evidence",
        action="store_true",
        help="Verify identity and rows against typed evidence",
    )
    args = parser.parse_args()
    record_content, _ = read_regular_bytes(args.record, maximum=32 * 1024 * 1024)
    record = parse_model_text(record_content.decode("utf-8"), CohortMeasurement)
    content, _ = read_regular_bytes(args.evidence, maximum=32 * 1024 * 1024)
    if digest_bytes(content) != record.evidence_sha256:
        parser.error("Evidence file does not match the recorded SHA-256")
    if args.structured_evidence:
        evidence = parse_model_text(content.decode("utf-8"), CohortReviewEvidence)
        if not evidence.matches(record):
            parser.error("Structured evidence does not match the measurement identity and rows")
    print(json.dumps(summarize_cohort_measurement(record), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
