# Repeated component supply-pin fixture

These two authored KiCad schematics are synthetic fault/control inputs for
`component.repeated_supply_pin_function`. The fault assigns two same-function
`VDD` pins on one fitted IC to separate named nets. The control assigns both
pins to one net.

The rule asks for review when same-function supply pins differ or have
ambiguous assignments. It does not assert that the pins must be connected
together: filters, sequencing, and other intentional topologies require
project-specific review. The fixtures are not for manufacture and contain no
customer or project source.

The source paths and SHA-256 digests are registered in
`kicad_tooling/ci_hosted_component_power_fixture_sources.py`. Exact-version
native exports run in the pinned KiCad 10.0.0 and 10.0.5 container images.
