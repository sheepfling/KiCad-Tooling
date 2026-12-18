"""Native net codes must identify distinct exported nets."""

from pathlib import Path
from xml.etree.ElementTree import Element

import pytest

from kicad_tooling.hwrepo.native_net_identity import validate_native_net_codes
from kicad_tooling.hwrepo.native_report_parsing import read_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("code", ("1", "01", "-1", "", "one", " 2", "２"))
def test_invalid_or_reused_code_rejects_export(tmp_path: Path, code: str) -> None:
    path = tmp_path / "netlist.xml"
    path.write_text(
        f'<export><nets><net code="1" name="A"/><net code="{code}" name="B"/></nets></export>',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="native net code"):
        read_netlist(path)


def test_distinct_and_omitted_codes_are_accepted() -> None:
    validate_native_net_codes(
        [
            Element("net", code="1", name="A"),
            Element("net", code="2", name="B"),
            Element("net", name="C"),
        ]
    )
