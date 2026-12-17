"""Open BJT terminals invalidate direct-drive and bias review evidence."""

import pytest

from tests.design_lint_fixtures.bjt_base_bias import bjt_base_bias_netlist
from tests.design_lint_fixtures.bjt_base_drive import bjt_base_drive_netlist
from tests.test_bjt_base_bias import findings as bias_findings
from tests.test_bjt_base_bias import lint as bias_lint
from tests.test_bjt_base_drive import findings as drive_findings
from tests.test_bjt_base_drive import lint as drive_lint

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_open_base_cannot_support_direct_drive():
    observed = bjt_base_drive_netlist().model_copy(
        update={"unconnected_nets": {"unconnected-test": ("Q1.1",)}}
    )
    assert not drive_findings(drive_lint(observed))


@pytest.mark.parametrize("pin", ("Q1.1", "Q1.3"))
def test_open_base_or_emitter_cannot_support_bias(pin):
    observed = bjt_base_bias_netlist().model_copy(
        update={"unconnected_nets": {"unconnected-test": (pin,)}}
    )
    assert not bias_findings(bias_lint(observed))


def test_open_base_peer_cannot_support_bias():
    observed = bjt_base_bias_netlist().model_copy(
        update={"unconnected_nets": {"unconnected-test": ("R1.2",)}}
    )
    assert not bias_findings(bias_lint(observed))
