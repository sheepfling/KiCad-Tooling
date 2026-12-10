# Project validation contract data routing

## Project decision

The project-authored validation contract supplies the expected component
inventory, net membership, and native checks that the tooling compares with
KiCad observations. A passing comparison is evidence about those declared
inputs and the captured native output; it is not electrical approval or
manufacturing readiness.

## Source and capture

The project manifest and its checks contract live in the project repository.
`ProjectConfigurationSources` captures the selected registry, project
manifest, checks contract, and toolchain catalog. Its `identity` records the
path and digest for each direct input, and `require_current` rechecks the
captured documents before consumers use the selected `ProjectConfig`.

`ProjectConfig.validation` uses the `ProjectValidationContract` discriminated
union. Its `kind` chooses the project-owned contract, and `ProjectConfig`
requires the selected project kind to match that contract. For PCB and
schematic projects, `components` and `nets` are the expected comparison maps.
Construction validates and detaches those maps, then stores them read-only;
component values are frozen records and net members are tuples. Serialization
continues to emit the existing JSON objects and arrays, with unchanged
validation schema hashes.

Do not use `model_copy(update=...)` to replace these indexes: Pydantic does not
run validators for copy updates. Build a new validation contract through
normal model validation when authored expectations change.

## Evaluation and consumers

`native_report_parsing.check_netlist_contract` compares the observed native
netlist with the contract's expected component and net maps. An empty component
contract remains incomplete; a component or net mismatch raises a localized
contract error. Native project validation uses the captured project config
and rechecks its source identity around the validation operation. Retained
native evidence replays the same contract comparison against the captured
netlist observation.

The observed `NetlistContract` and the authored `ProjectValidationContract`
have different owners and meanings. The observed model captures KiCad output;
the project model carries expected intent. Their mappings must not be merged
into one representation or used to imply approval.

## Regression boundary

`tests/test_project_models_architecture.py` proves constructor maps are
detached, read-only after validation, and serialized as the same JSON objects.
It also pins the `ProjectConfig`, PCB-contract, and schematic-contract schema
hashes. `tests/test_project_registry_snapshot.py` covers the captured contract
source and its freshness boundary. `quality-gates.toml` maps the project model
owner to these regressions.
