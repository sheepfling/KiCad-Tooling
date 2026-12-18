"""Native evidence for mapped connector power contacts."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_power_contacts import verify_native_power_contacts
from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="native connector fixtures run in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_mapped_power_contacts_on_native_exports(
    tmp_path: Path, project: str, version: str
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == image
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-power-contacts-{project}"),
        case_names=("four-db9-neutral-fault", "four-db9-neutral-control"),
        stage_prefix="native-power-contacts",
    )
    verify_native_power_contacts(context)
