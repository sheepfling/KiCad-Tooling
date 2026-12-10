"""Strict JSON request admission for native PCB probes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import ModuleType
from typing import Literal, Protocol, TypedDict, cast

import pytest

from tests.native_pcb_probe_support import native_probe_helpers

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


class _SpanRequest(TypedDict):
    start_layer: str
    end_layer: str


class _ViaRequest(TypedDict):
    requirement_id: str
    pad: str
    net: str
    maximum_center_distance_um: int
    spans: list[_SpanRequest]


class _RequestEnvelope(TypedDict):
    schema_version: str
    requests: list[_ViaRequest]


class _AccessRequest(TypedDict):
    endpoint: str
    net: str
    side: Literal["front", "back"]


class _AccessRequestEnvelope(TypedDict):
    schema_version: str
    requests: list[_AccessRequest]


class _TouchRequest(TypedDict):
    id: str
    pad: str
    expected_pad_net: str
    reference_net: str
    layer: str
    minimum_clearance_nm: int


class _TouchRequestEnvelope(TypedDict):
    schema_version: str
    requests: list[_TouchRequest]


class _ProbeRequestReader(Protocol):
    def read_thermal_via_pad_copper_requests(
        self, path: Path | None
    ) -> tuple[list[_ViaRequest], str | None]: ...

    def read_access_requests(
        self, path: Path | None
    ) -> tuple[list[_AccessRequest], str | None]: ...

    def read_touch_pad_clearance_requests(
        self, path: Path | None
    ) -> tuple[list[_TouchRequest], str | None]: ...


def _request_reader() -> _ProbeRequestReader:
    return cast(_ProbeRequestReader, native_probe_helpers(ModuleType("pcbnew")))


def _request(requirement_id: str = "thermal-via-1") -> _ViaRequest:
    return {
        "requirement_id": requirement_id,
        "pad": "U1.1",
        "net": "GND",
        "maximum_center_distance_um": 100,
        "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}],
    }


def _access_request(endpoint: str = "U1.1") -> _AccessRequest:
    return {"endpoint": endpoint, "net": "GND", "side": "front"}


def _touch_request(request_id: str = "touch-1") -> _TouchRequest:
    return {
        "id": request_id,
        "pad": "U1.1",
        "expected_pad_net": "SENSE",
        "reference_net": "GND",
        "layer": "F.Cu",
        "minimum_clearance_nm": 100_000,
    }


def _write_document(path: Path, document: str) -> Path:
    path.write_text(document, encoding="utf-8")
    return path


def test_absent_request_file_is_explicitly_empty() -> None:
    reader = _request_reader()
    assert reader.read_access_requests(None) == ([], None)
    assert reader.read_touch_pad_clearance_requests(None) == ([], None)
    assert reader.read_thermal_via_pad_copper_requests(None) == ([], None)


def test_valid_access_request_keeps_typed_shape_and_exact_byte_digest(tmp_path: Path) -> None:
    envelope = _AccessRequestEnvelope(schema_version="1", requests=[_access_request()])
    raw_bytes = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    path = tmp_path / "access-requests.json"
    path.write_bytes(raw_bytes)

    requests, request_digest = _request_reader().read_access_requests(path)

    assert requests == envelope["requests"]
    assert request_digest == hashlib.sha256(raw_bytes).hexdigest()


@pytest.mark.parametrize(
    ("document", "message"),
    (
        ('{"schema_version":"1","requests":[],"extra":true}', "invalid object shape"),
        ('{"schema_version":"2","requests":[]}', "unsupported schema"),
        ('{"schema_version":"1","requests":"no"}', "unsupported schema"),
        ('{"schema_version":"1","requests":[{"endpoint":"U1.1"}]}', "invalid shape"),
        (
            '{"schema_version":"1","requests":[{"endpoint":" ","net":"GND","side":"front"}]}',
            "non-empty strings",
        ),
        (
            '{"schema_version":"1","requests":[{"endpoint":"U1.1","net":"GND","side":"top"}]}',
            "invalid endpoint or side",
        ),
        (
            '{"schema_version":"1","requests":[{"endpoint":"U1","net":"GND","side":"front"}]}',
            "invalid endpoint or side",
        ),
        ('{"schema_version":"1","requests":[]}', "at least one request"),
    ),
)
def test_invalid_access_request_shapes_and_values_fail_closed(
    tmp_path: Path, document: str, message: str
) -> None:
    path = _write_document(tmp_path / "access-requests.json", document)

    with pytest.raises(ValueError, match=message):
        _request_reader().read_access_requests(path)


def test_access_request_surfaces_are_unique_case_insensitively(tmp_path: Path) -> None:
    envelope = _AccessRequestEnvelope(
        schema_version="1",
        requests=[_access_request("U1.1"), _access_request("u1.1")],
    )
    path = _write_document(tmp_path / "access-requests.json", json.dumps(envelope))

    with pytest.raises(ValueError, match="duplicate endpoint surface"):
        _request_reader().read_access_requests(path)


def test_valid_touch_request_keeps_typed_shape_and_exact_byte_digest(tmp_path: Path) -> None:
    envelope = _TouchRequestEnvelope(schema_version="1", requests=[_touch_request()])
    raw_bytes = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    path = tmp_path / "touch-requests.json"
    path.write_bytes(raw_bytes)

    requests, request_digest = _request_reader().read_touch_pad_clearance_requests(path)

    assert requests == envelope["requests"]
    assert request_digest == hashlib.sha256(raw_bytes).hexdigest()


def test_empty_touch_request_list_remains_valid(tmp_path: Path) -> None:
    envelope = _TouchRequestEnvelope(schema_version="1", requests=[])
    path = _write_document(tmp_path / "touch-requests.json", json.dumps(envelope))

    requests, request_digest = _request_reader().read_touch_pad_clearance_requests(path)

    assert requests == []
    assert request_digest == hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    ("document", "message"),
    (
        ('{"schema_version":"1","requests":[],"extra":true}', "invalid object shape"),
        ('{"schema_version":"2","requests":[]}', "unsupported schema"),
        ('{"schema_version":"1","requests":"no"}', "unsupported schema"),
        ('{"schema_version":"1","requests":[{"id":"touch-1"}]}', "invalid shape"),
        (
            '{"schema_version":"1","requests":[{"id":"","pad":"U1.1","expected_pad_net":"SENSE","reference_net":"GND","layer":"F.Cu","minimum_clearance_nm":100000}]}',
            "invalid values",
        ),
        (
            '{"schema_version":"1","requests":[{"id":"touch-1","pad":"U1.1","expected_pad_net":"SENSE","reference_net":"GND","layer":"F.Cu","minimum_clearance_nm":true}]}',
            "invalid values",
        ),
        (
            '{"schema_version":"1","requests":[{"id":"touch-1","pad":"U1.1","expected_pad_net":"SENSE","reference_net":"GND","layer":"F.Cu","minimum_clearance_nm":0}]}',
            "invalid values",
        ),
    ),
)
def test_invalid_touch_request_shapes_and_values_fail_closed(
    tmp_path: Path, document: str, message: str
) -> None:
    path = _write_document(tmp_path / "touch-requests.json", document)

    with pytest.raises(ValueError, match=message):
        _request_reader().read_touch_pad_clearance_requests(path)


def test_touch_request_ids_are_unique_case_insensitively(tmp_path: Path) -> None:
    envelope = _TouchRequestEnvelope(
        schema_version="1",
        requests=[_touch_request("Touch-1"), _touch_request("touch-1")],
    )
    path = _write_document(tmp_path / "touch-requests.json", json.dumps(envelope))

    with pytest.raises(ValueError, match="IDs must be unique"):
        _request_reader().read_touch_pad_clearance_requests(path)


def test_valid_request_keeps_typed_shape_and_exact_byte_digest(tmp_path: Path) -> None:
    envelope = _RequestEnvelope(schema_version="1", requests=[_request()])
    raw_bytes = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    path = tmp_path / "thermal-via-requests.json"
    path.write_bytes(raw_bytes)

    requests, request_digest = _request_reader().read_thermal_via_pad_copper_requests(path)

    assert requests == envelope["requests"]
    assert request_digest == hashlib.sha256(raw_bytes).hexdigest()


@pytest.mark.parametrize(
    ("document", "message"),
    (
        ('{"schema_version":"1","requests":[],"extra":true}', "invalid object shape"),
        (
            '{"schema_version":"2","requests":[]}',
            "unsupported schema",
        ),
        (
            '{"schema_version":"1","requests":"not-a-list"}',
            "unsupported schema",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1",
                "maximum_center_distance_um": 100,
                "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}]
              }]
            }
            """,
            "request has an invalid shape",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": " ", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 100,
                "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}]
              }]
            }
            """,
            "request has invalid values",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 0,
                "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}]
              }]
            }
            """,
            "request has invalid values",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 100,
                "spans": []
              }]
            }
            """,
            "request has invalid values",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 100,
                "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}],
                "extra": true
              }]
            }
            """,
            "request has an invalid shape",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": true,
                "spans": [{"start_layer": "F.Cu", "end_layer": "In1.Cu"}]
              }]
            }
            """,
            "request has invalid values",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 100,
                "spans": [{
                  "start_layer": "F.Cu", "end_layer": "In1.Cu", "extra": true
                }]
              }]
            }
            """,
            "span has an invalid shape",
        ),
        (
            """
            {
              "schema_version": "1",
              "requests": [{
                "requirement_id": "r1", "pad": "U1.1", "net": "GND",
                "maximum_center_distance_um": 100,
                "spans": [{"start_layer": "F.Cu", "end_layer": "f.cu"}]
              }]
            }
            """,
            "span has invalid values",
        ),
        ('{"schema_version":"1","requests":[]}', "must not be empty"),
    ),
)
def test_invalid_request_shapes_and_values_fail_closed(
    tmp_path: Path, document: str, message: str
) -> None:
    path = _write_document(tmp_path / "thermal-via-requests.json", document)

    with pytest.raises(ValueError, match=message):
        _request_reader().read_thermal_via_pad_copper_requests(path)


def test_request_ids_are_unique_case_insensitively(tmp_path: Path) -> None:
    envelope = _RequestEnvelope(
        schema_version="1",
        requests=[_request("Thermal-Via-1"), _request("thermal-via-1")],
    )
    path = _write_document(tmp_path / "thermal-via-requests.json", json.dumps(envelope))

    with pytest.raises(ValueError, match="IDs must be unique"):
        _request_reader().read_thermal_via_pad_copper_requests(path)


def test_span_pairs_are_unique_without_layer_order_significance(tmp_path: Path) -> None:
    request = _request()
    request["spans"].append({"start_layer": "in1.cu", "end_layer": "f.cu"})
    envelope = _RequestEnvelope(schema_version="1", requests=[request])
    path = _write_document(tmp_path / "thermal-via-requests.json", json.dumps(envelope))

    with pytest.raises(ValueError, match="spans must be unique"):
        _request_reader().read_thermal_via_pad_copper_requests(path)
