"""Native component cases can share exports while retaining distinct policies."""

from kicad_tooling.ci_hosted_component_sources import component_fixture_sources


def test_component_fixture_sources_share_only_identical_paths() -> None:
    fixtures = {
        "control": "a/control.kicad_sch",
        "fault-policy": "a/control.kicad_sch",
        "different": "b/control.kicad_sch",
        "another-policy": "a/control.kicad_sch",
    }
    assert component_fixture_sources(fixtures) == {
        "control": "control",
        "fault-policy": "control",
        "different": "different",
        "another-policy": "control",
    }
