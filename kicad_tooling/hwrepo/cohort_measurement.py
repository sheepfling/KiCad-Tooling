"""Summarize a reviewed cohort record with python -I -m."""

import argparse
import json
from pathlib import Path

from .cohort_artifact_verification import verify_cohort_artifacts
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
    parser.add_argument(
        "--artifacts",
        type=Path,
        help="Local JSON mapping source and export IDs to files, with optional native_report",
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
    summary = summarize_cohort_measurement(record)
    if args.artifacts is not None:
        if record.run_identity is None:
            parser.error("Local artifact verification requires a recorded run identity")
        from .cohort_artifact_manifest import read_cohort_artifact_manifest

        try:
            sources, exports, native_report = read_cohort_artifact_manifest(args.artifacts)
            summary["local_artifacts_verified"] = verify_cohort_artifacts(
                record.run_identity, sources, exports, native_report
            )
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
