"""Ignored, per-run evidence for the human-facing diagnostic command."""

from __future__ import annotations

import json
import os
import platform
import re
import stat
import sys
import tempfile
import time
import traceback
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from .diagnostic_journal_models import DiagnosticJournalMetadata


def _atomic_write_bytes(path: Path, content: bytes) -> None:
    """Replace one journal file without exposing a truncated intermediate value."""
    descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.chmod(staged, stat.S_IMODE(path.stat().st_mode))
        except FileNotFoundError:
            pass
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


class DiagnosticJournal:
    """Record stage progress and raw typed results without copying design sources."""

    def __init__(
        self,
        root: Path,
        project_id: str,
        output: Path | None = None,
        label: str = "diagnose",
    ) -> None:
        root = root.resolve()
        self.root = root
        self.project_id = project_id
        if output is None:
            parent = root / "build/diagnostics"
            parent.mkdir(parents=True, exist_ok=True)
            safe_id = re.sub(r"[^a-zA-Z0-9-]", "-", project_id)[:40] or "project"
            directory = Path(tempfile.mkdtemp(prefix=f"{safe_id}-", dir=parent))
        else:
            directory = output.resolve()
            if directory.is_relative_to(root) and not directory.is_relative_to(root / "build"):
                raise ValueError("In-repository diagnostic output must be under ignored build/")
            directory.mkdir(parents=True, exist_ok=False)
        self.directory = directory
        self._label = label
        self._started = time.monotonic()
        self._metadata = DiagnosticJournalMetadata(
            project_id=project_id,
            root=root,
            started_utc=datetime.now(UTC),
            python=platform.python_version(),
            executable=sys.executable,
            platform=platform.platform(),
        )
        self._write_metadata()
        self.event("run", "START", f"diagnostic receipt: {directory}")

    def require_scope(self, root: Path, project_id: str) -> None:
        """Reject attempts to attach a run receipt to another checkout or project."""
        if root.resolve() != self.root or project_id != self.project_id:
            raise ValueError("Diagnostic receipt scope does not match the operation")

    def _write_metadata(self) -> None:
        metadata = json.dumps(
            self._metadata.model_dump(mode="json", exclude_none=True),
            indent=2,
            sort_keys=True,
        )
        _atomic_write_bytes(
            self.directory / "run.json",
            (metadata + "\n").encode("utf-8"),
        )

    def event(self, stage: str, status: str, detail: str) -> None:
        timestamp = datetime.now(UTC).isoformat()
        with (self.directory / "events.log").open("a", encoding="utf-8") as stream:
            stream.write(f"{timestamp} [{stage}] {status}: {detail}\n")

    @contextmanager
    def stage(self, name: str) -> Generator[None, None, None]:
        started = time.monotonic()
        self.event(name, "START", "running")
        print(f"{self._label}: {name}...", file=sys.stderr, flush=True)
        try:
            yield
        except BaseException as exc:
            self.event(name, "ERROR", f"{type(exc).__name__}: {exc}")
            raise
        else:
            elapsed = time.monotonic() - started
            self.event(name, "DONE", f"{elapsed:.2f}s")
            print(f"{self._label}: {name} done ({elapsed:.1f}s)", file=sys.stderr, flush=True)

    def save_model(self, name: str, model: BaseModel) -> None:
        (self.directory / f"{name}.json").write_text(
            model.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        self.event(name, "SAVED", f"{name}.json")

    def finish(self, result: BaseModel, human_text: str, status: str) -> None:
        self.finish_named("diagnosis", result, human_text, status)

    def finish_named(self, name: str, result: BaseModel, human_text: str, status: str) -> None:
        """Commit a completed receipt; terminal run metadata is the commit marker.

        Report files are atomically replaced first. ``run.json`` stays RUNNING if
        either report write fails, so consumers cannot mistake a partial receipt
        for a completed operation.
        """
        report = result.model_dump_json(indent=2) + "\n"
        _atomic_write_bytes(
            self.directory / f"{name}.json",
            report.encode("utf-8"),
        )
        _atomic_write_bytes(
            self.directory / f"{name}.txt",
            (human_text + "\n").encode("utf-8"),
        )
        self._metadata.status = status
        self._metadata.elapsed_seconds = round(time.monotonic() - self._started, 3)
        # This atomic metadata replacement is the receipt's terminal commit marker.
        self._write_metadata()
        try:
            self.event("run", "DONE", f"{status}; {name}.txt and {name}.json saved")
        except OSError:
            # The completed report and run.json are authoritative; events are supplemental.
            pass

    def fail(self, exc: BaseException) -> None:
        _atomic_write_bytes(
            self.directory / "error.txt",
            "".join(traceback.format_exception(exc)).encode("utf-8"),
        )
        self._metadata.status = "ERROR"
        self._metadata.elapsed_seconds = round(time.monotonic() - self._started, 3)
        self._write_metadata()
        try:
            self.event("run", "ERROR", f"{type(exc).__name__}: {exc}; see error.txt")
        except OSError:
            pass
