"""Guard journal receipt commit markers across partial and terminal writes."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo import diagnostic_journal
from kicad_tooling.hwrepo.diagnostic_journal import DiagnosticJournal


class _ReceiptResult(BaseModel):
    status: str


def test_report_write_failure_leaves_run_metadata_nonterminal() -> None:
    with TemporaryDirectory(prefix="diagnostic-finalize-report-") as temporary:
        journal = DiagnosticJournal(Path(temporary), "controller")
        result = _ReceiptResult(status="PASS")
        original_write = diagnostic_journal._atomic_write_bytes

        def fail_text(path: Path, content: bytes) -> None:
            if path.name == "diagnosis.txt":
                raise OSError("receipt text storage failed")
            original_write(path, content)

        with (
            patch(
                "kicad_tooling.hwrepo.diagnostic_journal._atomic_write_bytes",
                side_effect=fail_text,
            ),
            pytest.raises(OSError, match="receipt text storage failed"),
        ):
            journal.finish(result, "All checks passed.", "PASS")

        metadata = json.loads((journal.directory / "run.json").read_text(encoding="utf-8"))
        assert metadata["status"] == "RUNNING"
        assert (journal.directory / "diagnosis.json").is_file()
        assert not (journal.directory / "diagnosis.txt").exists()
        assert "[run] DONE" not in (journal.directory / "events.log").read_text(encoding="utf-8")


def test_done_event_failure_does_not_revoke_committed_run_metadata() -> None:
    with TemporaryDirectory(prefix="diagnostic-finalize-event-") as temporary:
        journal = DiagnosticJournal(Path(temporary), "controller")
        result = _ReceiptResult(status="PASS")
        original_event = journal.event

        def fail_done_event(stage: str, status: str, detail: str) -> None:
            if stage == "run" and status == "DONE":
                raise OSError("events log unavailable")
            original_event(stage, status, detail)

        with patch.object(journal, "event", side_effect=fail_done_event):
            journal.finish(result, "All checks passed.", "PASS")

        metadata = json.loads((journal.directory / "run.json").read_text(encoding="utf-8"))
        assert metadata["status"] == "PASS"
        assert (journal.directory / "diagnosis.json").is_file()
        assert (journal.directory / "diagnosis.txt").is_file()
