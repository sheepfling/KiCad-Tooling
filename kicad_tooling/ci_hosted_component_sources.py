"""Plan native fixture exports for shared component schematic sources."""

from collections.abc import Mapping


def component_fixture_sources(fixtures: Mapping[str, str]) -> dict[str, str]:
    """Map each case to the first case exporting the same source path."""
    sources: dict[str, str] = {}
    cases: dict[str, str] = {}
    for case, source in fixtures.items():
        cases[case] = sources.setdefault(source, case)
    return cases
