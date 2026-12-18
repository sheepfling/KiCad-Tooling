"""Verify local cohort artifacts against the identities recorded for a trial."""

from pathlib import Path

from .cohort_measurement_identity import CohortRunIdentity
from .evidence import digest


def verify_cohort_artifacts(
    identity: CohortRunIdentity,
    sources: dict[str, Path],
    exports: dict[str, Path],
    native_report: Path | None,
) -> dict[str, int]:
    """Require complete local coverage of recorded source and native artifacts."""
    expected_sources = {item.id: item.sha256 for item in identity.sources}
    expected_exports = (
        {item.id: item.sha256 for item in identity.native.exports} if identity.native else {}
    )
    for label, expected, supplied in (
        ("source", expected_sources, sources),
        ("export", expected_exports, exports),
    ):
        if expected.keys() != supplied.keys():
            raise ValueError(f"Local {label} IDs must exactly match the recorded identities")
        for artifact_id, path in sorted(supplied.items()):
            if digest(path) != expected[artifact_id]:
                raise ValueError(f"Local {label} hash mismatch for {artifact_id}")
    if identity.native is None:
        if native_report is not None:
            raise ValueError("A native report was supplied without a recorded native identity")
    elif native_report is None or digest(native_report) != identity.native.report_sha256:
        raise ValueError("Local native report is missing or its hash does not match")
    return {
        "sources": len(sources),
        "exports": len(exports),
        "native_reports": int(native_report is not None),
    }
