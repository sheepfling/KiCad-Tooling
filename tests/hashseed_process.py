"""Shared isolated-process runner for hash-seed determinism probes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from tests.json_types import JsonObject


def run_hashseed_probe(
    *,
    probe_file: Path,
    output_prefix: str,
    environment_updates: Mapping[str, str | None] | None = None,
) -> tuple[JsonObject, ...]:
    """Run a pytest worker under three randomized hash secrets and compare payloads."""
    repository = Path(__file__).resolve().parents[1]
    probe = probe_file.resolve()
    command = [
        sys.executable,
        "-I",
        "-m",
        "pytest",
        "-q",
        "-s",
        f"--override-ini=python_files={probe.name}",
        str(probe),
    ]
    payloads: list[JsonObject] = []
    hash_markers: set[int] = set()
    for _process_index in range(3):
        environment = os.environ.copy()
        environment.pop("PYTHONHASHSEED", None)
        for name, value in (environment_updates or {}).items():
            if value is None:
                environment.pop(name, None)
            else:
                environment[name] = value
        result = subprocess.run(
            command,
            cwd=repository,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, f"hash-seed probe failed:\n{result.stdout}\n{result.stderr}"
        encoded_payloads = [
            line.removeprefix(output_prefix)
            for line in result.stdout.splitlines()
            if line.startswith(output_prefix)
        ]
        assert len(encoded_payloads) == 1, result.stdout
        decoded = json.loads(encoded_payloads[0])
        assert isinstance(decoded, dict), "hash-seed probe payload must be a JSON object"
        assert decoded.get("hash_randomization") == 1
        marker = decoded.get("hash_marker")
        assert isinstance(marker, int), "hash-seed probe must emit an integer hash marker"
        hash_markers.add(marker)
        payloads.append(decoded)

    assert len(hash_markers) == 3, "probe processes did not use distinct hash secrets"
    reports = tuple(_stable_payload(payload) for payload in payloads)
    assert reports[0] == reports[1], "probe JSON changed across hash seeds"
    assert reports[1] == reports[2], "probe JSON changed across hash seeds"
    return tuple(payloads)


def _stable_payload(payload: JsonObject) -> str:
    """Serialize the worker payload without per-process hash markers."""
    stable = {
        key: value
        for key, value in payload.items()
        if key not in {"hash_marker", "hash_randomization"}
    }
    return json.dumps(stable, ensure_ascii=False, separators=(",", ":"))
