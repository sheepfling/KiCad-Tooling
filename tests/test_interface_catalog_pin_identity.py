"""Interface catalogs must not contain ambiguous native pin identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.interface_catalog_models import InterfaceRecord
from tests.design_lint_fixtures.connector_coverage import uart_header_interface

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("numbers,valid", ((("A1", "a1"), False), (("A1", "A2"), True)))
def test_catalog_contact_identity(numbers: tuple[str, str], valid: bool) -> None:
    base = uart_header_interface("uart")
    pins = tuple(
        pin.model_copy(update={"number": number}) for pin, number in zip(base.pins, numbers)
    )
    if valid:
        assert len(InterfaceRecord(id="uart", revision="test", pins=pins).pins) == 2
    else:
        with pytest.raises(ValidationError, match="unique ignoring case"):
            InterfaceRecord(id="uart", revision="test", pins=pins)
