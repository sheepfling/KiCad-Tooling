"""Power-path and connector policies agree without an electrical sidecar."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.power_path_connector_consistency import (
    validate_power_path_connector_consistency,
)
from tests.design_lint_fixtures.power_paths import power_path_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize("open_contact", (False, True))
def test_path_respects_connector_open_policy(open_contact: bool) -> None:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="power",
        pin_map={"1": "1"},
        unconnected_pin_reasons={"1": "Unused"} if open_contact else {},
    )
    if open_contact:
        with pytest.raises(ValueError, match="Unconnected"):
            validate_power_path_connector_consistency(power_path_map(), (review,))
    else:
        validate_power_path_connector_consistency(power_path_map(), (review,))


@pytest.mark.parametrize("peer", ("FB1.1", "U1.3"))
def test_path_respects_named_connector_peer_net(peer: str) -> None:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="power",
        pin_map={"1": "1"},
        require_external_power_peer=True,
        required_power_peer_pins={"1": (peer,)},
    )
    if peer == "U1.3":
        with pytest.raises(ValueError, match="conflict"):
            validate_power_path_connector_consistency(power_path_map(), (review,))
    else:
        validate_power_path_connector_consistency(power_path_map(), (review,))


@pytest.mark.template_checkout
@pytest.mark.parametrize("open_contact", (False, True))
def test_project_loader_checks_path_without_electrical_sidecar(
    tmp_path: Path, open_contact: bool
) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.discovery import load_config
    from kicad_tooling.hwrepo.project_models import ProjectManifest, ProjectTestContract
    from tests.verify_support import create_reference_project

    root = create_reference_project(tmp_path / "repository")
    island = root / "examples/projects/controller"
    manifest = read_model(island / "project.json", ProjectManifest)
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector",
        interface_id="power",
        pin_map={"1": "1"},
        unconnected_pin_reasons={"1": "Unused"} if open_contact else {},
    )
    write_model(
        island / "project.json",
        manifest.model_copy(update={"interfaces": ("power",), "connector_reviews": (review,)}),
    )
    checks = read_model(island / manifest.checks, ProjectTestContract)
    policy = (checks.design_lint or DesignLintPolicy()).model_copy(
        update={"power_path_map": power_path_map()}
    )
    write_model(
        island / manifest.checks,
        checks.model_copy(update={"electrical": None, "design_lint": policy}),
    )
    if open_contact:
        with pytest.raises(ValueError, match="Unconnected"):
            load_config(root, island / "project.json")
    else:
        assert load_config(root, island / "project.json").design_lint == policy
