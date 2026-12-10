"""Explicit hosted setup of an exact simulator from a verified public source archive."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Protocol
from urllib.parse import urlsplit

from .command_evidence_models import CommandEvidence, command_evidence_for_timeout
from .spice import observed_versions

# Reviewed upstream archive pin already used by the template's electrical lane.
SOURCE_PINS = MappingProxyType(
    {"47": "894e649651f1838a14095e5a5439e7d3aa63e87ede14d283173fda4fcdef675f"}
)


class SetupLog(Protocol):
    def event(self, stage: str, status: str, **details: str | float) -> None: ...

    def command(self, stage: str, evidence: CommandEvidence) -> None: ...

    def run(self, stage: str, argv: tuple[str, ...], *, cwd: Path) -> Path: ...


class ExactExecutableProbeStatus(StrEnum):
    NOT_FOUND = "NOT_FOUND"
    MATCHED = "MATCHED"
    VERSION_MISMATCH = "VERSION_MISMATCH"
    COMMAND_FAILED = "COMMAND_FAILED"
    TIMED_OUT = "TIMED_OUT"
    STARTUP_FAILED = "STARTUP_FAILED"


@dataclass(frozen=True, slots=True)
class ExactExecutableProbe:
    """Typed result of checking one installed simulator against its exact version."""

    status: ExactExecutableProbeStatus
    requested_version: str
    candidate_path: str | None
    command: CommandEvidence | None

    def __post_init__(self) -> None:
        if self.status is ExactExecutableProbeStatus.NOT_FOUND:
            if self.candidate_path is not None or self.command is not None:
                raise ValueError("NOT_FOUND probe cannot contain an executable or command")
            return
        if self.candidate_path is None or self.command is None:
            raise ValueError(f"{self.status} probe requires its executable and command")
        if self.status is ExactExecutableProbeStatus.MATCHED:
            if self.command.returncode != 0 or self.requested_version not in observed_versions(
                self.command
            ):
                raise ValueError("MATCHED probe must report the requested version successfully")
        elif self.status is ExactExecutableProbeStatus.VERSION_MISMATCH:
            if self.command.returncode != 0 or self.requested_version in observed_versions(
                self.command
            ):
                raise ValueError(
                    "VERSION_MISMATCH probe must be successful and report another version"
                )
        elif self.status is ExactExecutableProbeStatus.TIMED_OUT:
            if self.command.returncode != 124 or self.command.error is None:
                raise ValueError("TIMED_OUT probe must retain timeout code and detail")
        elif self.status is ExactExecutableProbeStatus.STARTUP_FAILED:
            if self.command.returncode != 127 or self.command.error is None:
                raise ValueError("STARTUP_FAILED probe must retain startup code and detail")
        elif self.command.returncode == 0:
            raise ValueError("COMMAND_FAILED probe must retain a nonzero process result")


def probe_exact_executable(executable: str, version: str) -> ExactExecutableProbe:
    """Retain the command outcome and distinguish every reason for source fallback."""
    path = shutil.which(executable)
    if path is None:
        return ExactExecutableProbe(
            ExactExecutableProbeStatus.NOT_FOUND,
            version,
            None,
            None,
        )
    argv = (path, "--version")
    started = datetime.now(UTC).isoformat()
    try:
        process = subprocess.run(argv, text=True, capture_output=True, check=False, timeout=30)
    except subprocess.TimeoutExpired as exc:
        command = command_evidence_for_timeout(
            argv,
            started,
            stdout=exc.stdout,
            stderr=exc.stderr,
            error="Simulator version probe timed out after 30 seconds",
        )
        return ExactExecutableProbe(
            ExactExecutableProbeStatus.TIMED_OUT,
            version,
            path,
            command,
        )
    except OSError as exc:
        command = CommandEvidence(
            argv=argv,
            started_utc=started,
            returncode=127,
            error=str(exc),
        )
        return ExactExecutableProbe(
            ExactExecutableProbeStatus.STARTUP_FAILED,
            version,
            path,
            command,
        )
    command = CommandEvidence(
        argv=argv,
        started_utc=started,
        returncode=process.returncode,
        stdout=process.stdout,
        stderr=process.stderr,
    )
    if process.returncode:
        status = ExactExecutableProbeStatus.COMMAND_FAILED
        selected_path = None
    elif version not in observed_versions(command):
        status = ExactExecutableProbeStatus.VERSION_MISMATCH
        selected_path = None
    else:
        status = ExactExecutableProbeStatus.MATCHED
        selected_path = str(Path(path).resolve())
    return ExactExecutableProbe(
        status,
        version,
        selected_path if selected_path is not None else path,
        command,
    )


def exact_executable(executable: str, version: str) -> str | None:
    """Compatibility projection for callers that need only an exact path or None."""
    probe = probe_exact_executable(executable, version)
    return probe.candidate_path if probe.status is ExactExecutableProbeStatus.MATCHED else None


def _log_executable_probe(log: SetupLog, probe: ExactExecutableProbe) -> None:
    details: dict[str, str | float] = {
        "probe_status": probe.status.value,
        "requested_version": probe.requested_version,
    }
    command = probe.command
    if probe.candidate_path is not None:
        details["executable"] = probe.candidate_path
    if command is not None:
        log.command("simulator-version-probe", command)
    log.event(
        "simulator-probe",
        "PASS" if probe.status is ExactExecutableProbeStatus.MATCHED else "FALLBACK",
        **details,
    )


def unpack(archive: Path, destination: Path, version: str) -> Path:
    """Reject links and escaping members even after the archive hash was verified."""
    prefix = f"ngspice-{version}"
    with tarfile.open(archive) as bundle:
        members = bundle.getmembers()
        if len(members) > 50000 or sum(m.size for m in members) > 512 * 1024**2:
            raise ValueError("Simulator archive exceeds supported size")
        names: set[str] = set()
        for member in members:
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or not path.parts
                or path.parts[0] != prefix
                or "\\" in member.name
                or not (member.isfile() or member.isdir())
                or member.name in names
            ):
                raise ValueError(f"Unsafe simulator archive member: {member.name}")
            names.add(member.name)
        bundle.extractall(destination, members=members, filter="data")
    return destination / prefix


def ensure(
    root: Path,
    version: str,
    expected_sha256: str | None,
    log: SetupLog,
    executable: str = "ngspice",
) -> str:
    """Use the exact installed tool, or build in a fresh ignored directory with full logs."""
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version) is None:
        raise ValueError("Review the exact ngspice version before hosted setup")
    probe = probe_exact_executable(executable, version)
    _log_executable_probe(log, probe)
    if probe.status is ExactExecutableProbeStatus.MATCHED:
        installed = probe.candidate_path
        assert installed is not None
        log.event("simulator", "PASS", executable=installed, version=version)
        return installed
    expected = expected_sha256 or SOURCE_PINS.get(version)
    if expected is None or re.fullmatch(r"[a-f0-9]{64}", expected) is None:
        raise ValueError(
            f"ngspice {version} is unavailable; install it or review ngspice_source_sha256"
        )
    missing = [name for name in ("make", "cc", "bison", "flex") if shutil.which(name) is None]
    if missing:
        raise ValueError(
            f"Simulator build prerequisites missing: {missing}; install build-essential, bison and flex"
        )
    parent = root / "build/ngspice-build"
    parent.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=f"{version}-", dir=parent))
    archive = output / f"ngspice-{version}.tar.gz"
    url = f"https://downloads.sourceforge.net/project/ngspice/ng-spice-rework/{version}/{archive.name}"
    log.event("simulator-download", "START", url=url, expected_sha256=expected)
    hasher = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(url, timeout=120) as response, archive.open("xb") as stream:
        if urlsplit(str(response.url)).scheme != "https":
            raise ValueError("Simulator download redirected away from HTTPS")
        while chunk := response.read(1024 * 1024):
            total += len(chunk)
            if total > 64 * 1024**2:
                raise ValueError("Simulator download exceeds supported size")
            hasher.update(chunk)
            stream.write(chunk)
    if hasher.hexdigest() != expected:
        raise ValueError("Simulator archive SHA-256 mismatch; no source was executed")
    log.event("simulator-download", "PASS", sha256=expected, archive=str(archive))
    source = unpack(archive, output, version)
    prefix = output / "installed"
    log.run(
        "simulator-configure",
        (
            str(source / "configure"),
            f"--prefix={prefix}",
            "--without-x",
            "--disable-debug",
            "--with-readline=no",
            "--disable-openmp",
        ),
        cwd=source,
    )
    log.run("simulator-make", ("make", "-j2"), cwd=source)
    log.run("simulator-install", ("make", "install"), cwd=source)
    probe = probe_exact_executable(str(prefix / "bin/ngspice"), version)
    _log_executable_probe(log, probe)
    if probe.status is not ExactExecutableProbeStatus.MATCHED:
        raise ValueError("Built simulator did not report the approved version")
    installed = probe.candidate_path
    assert installed is not None
    log.event("simulator", "PASS", executable=installed, version=version)
    return installed
