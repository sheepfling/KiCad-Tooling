# Duplicate standard metadata properties

Tooling-owned synthetic schematic sources exercise conflicting and identical
duplicate `Datasheet` and `Description` properties, including lowercase
spelling. They are not copied from a customer or product project. Native
exports test only that the sources are accepted by pinned KiCad versions; the
property linter reports source-bound conflicts and does not claim which
metadata text the exporter selects.
