"""Keep hosted connector fixture stages aligned with their source registry."""

from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    connector_return_fixture_sources,
)
from tests.hosted_connector_return_expected_stages import EXPECTED_CONNECTOR_RETURN_STAGES

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


def test_every_connector_fixture_source_has_an_expected_hosted_stage() -> None:
    sources = connector_return_fixture_sources(Path("tests/fixtures/design_lint"))
    expected = {
        "connector-return-fixture/native-export",
        *(f"connector-return-fixture/{case}" for case in sources),
    }

    assert expected <= EXPECTED_CONNECTOR_RETURN_STAGES
