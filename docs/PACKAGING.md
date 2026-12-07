# Package versions and release checks

The distribution name is `kicad-team-tooling`; the installed commands are
`kicad-team` and `kicad-team-mcp`. The package is not published on PyPI yet.

`setuptools-scm` derives the package version from Git tags and commit history.
Use a release tag such as `v0.1.0` on the reviewed release commit. Untagged commits
produce development versions; dirty checkouts are identified in the version.
Do not hand-edit a Python version constant or use a fallback that disguises a
checkout with missing history as a release.

Install from a Git checkout with its tags, or build from a generated source
distribution. A plain source archive without Git or source-distribution metadata
cannot establish a version and fails the build. CI fetches full Git history.

```sh
python3.11 -m pip install -e '.[dev,fabrication_connectivity]'
python3.11 -m build
kicad-team --version
```

The installed command reads distribution metadata and works outside a project
checkout. It does not invoke Git at runtime. The legacy policy contract version
in `hwrepo` remains separate from the package version and project KiCad pins.

## Acceptance before publication

```sh
python3.11 scripts/ci.py --project-root /path/to/populated-project-checkout
```

The Python CI driver records each stage's output and timing under ignored
`build/ci/`. Its pytest stage reports the ten slowest selected test cases along
with pass, skip, and deselection counts. It checks the repository-wide Python
module-size limit in a small preflight before selected unit tests, so oversized
modules fail before expensive native fixtures. The preflight test is excluded
from the main pytest selection unless explicitly requested. The gate then runs
unit tests, Ruff, strict Pyright, markdown checks, and packaging. The development
install includes the `fabrication_connectivity` extra so its source and native
artifact regressions run with their declared raster dependencies.
It builds a wheel and source distribution, rebuilds the wheel from that source
distribution outside any Git tree, compares metadata and package contents, then
installs the rebuilt wheel in a fresh environment. The installed command must
report the same version and pass the external checkout's inventory and declared
CLI/MCP surface check. The reference controller also gets portable verification
when present in the acceptance checkout. A second disposable copy relocates its
project groups and catalogs and must pass the same inventory, surface, and portable
verification. The rehearsal checks that imports come from the newly installed
wheel. It does not borrow another environment's site-packages or modify import paths.

## Execution and import boundaries

Install the tooling normally for project use, or use pip's editable installation
for development. The package gate first verifies that an isolated Python process
imports this checkout's installed package. Tests do not inject `PYTHONPATH` or
modify `sys.path` to make an uninstalled checkout appear usable.

First-party subprocesses use the active interpreter and `-I -m` module entry points.
Project roots select engineering data, never Python import roots. Normal imports
share services between the CLI and MCP. Package checks install a fresh wheel with
its declared dependencies; there is no custom executable or site-packages override.

The pinned `rumdl` dependency is a Rust executable, and its Python module launcher
does not work in the installed 0.2.77 wheel. The small
`python -I -m kicad_tooling.markdown_check` adapter resolves exactly one binary from
that installed distribution's file metadata. It never searches PATH, guesses a
Scripts/bin location, or looks for a development build. Missing metadata fails the check.

Native KiCad checks create a standard virtual environment inside the digest-pinned
image. Its own Python reports the site-packages location; ABI-matched dependencies
and the exact executing tooling package with its version metadata are deployed
there. Launches use that environment's Python with `-I -m`, without `PYTHONPATH`.
The environment deliberately inherits the pinned image's KiCad Python bindings;
it does not inherit packages from the host or consuming project's directories.

The hosted workflow runs for pull requests, main, and `v*` tags. It does not publish
a package. Native and release acceptance runs against the separately pinned template.
PyPI publication remains a separate release step. See the
[repository boundary](../README.md#repository-boundary).

Pull requests, main pushes, and stable version tags keep the full package acceptance
suite and the Windows/macOS/Linux preview matrix. A prerelease tag containing `rc`
runs the scoped design-lint checks, static checks, and external-template rehearsal
with declared native fixture lanes; its unrelated preview matrix is skipped. This
keeps each lint tag focused while the full acceptance events continue to exercise
portable preview orchestration. Use an annotated tag with exactly one `Lint-Area` or
`Lint-Rule` line. Prefer `Lint-Rule` for a single-rule change, and use
`Lint-Area` when a change spans rules within a theme. A rule selector must name
an active rule in the packaged catalog;
its catalogued fault, valid-control, metamorphic, parity, and native regressions are
selected together with that rule's selector and native-fixture check. Cross-rule
source-owner, fixture reachability, theme-marker completeness, and catalog-wide
selector integrity run in the separate `Lint-Area: catalog_lint` and full
package-acceptance gates; they are not repeated for every single-rule tag. Unrelated
design-lint test modules remain excluded. Each optional
`Native-Fixture` line must name a switch already covered by the full acceptance job:

```text
Lint-Area: interface_lint
Native-Fixture: KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES
```

An area tag may instead list explicit test modules with repeated `Test-Path` lines.
Those paths narrow file collection while the area marker expression still
applies, so each listed module must contain a test selected by all area markers
and the complete fault/control lane being gated. Each path must name an existing `tests/test_*.py`
file in this repository. A
`Lint-Rule` tag cannot use `Test-Path`; rule tags keep their complete catalog-derived
fixture selection.

Rule-scoped tags send each active rule's cataloged Python owner and
implementation modules, plus the prerelease selector and runner modules, to
both Linux and Windows Pyright stages. Theme-specific area tags derive the same
targets from every active rule in that theme. The `ci_lint` area selects the
gate-scope implementation modules directly. `fabrication_lint` selects the
fabrication artifact modules and shared gate code. Non-Python fixture references are
excluded. Cross-cutting areas (`architecture`, `evidence_lint`, and
`parity_lint`) and full acceptance events keep package-wide Pyright checks.

```text
Lint-Area: pcb_lint
Native-Fixture: KICAD_RUN_NATIVE_PCB_FIXTURES
Test-Path: tests/test_pcb_dru_compilation.py
Test-Path: tests/test_pcb_dru_compilation_architecture.py
Test-Path: tests/test_validate_drc_rule_compilation.py
Test-Path: tests/test_pcb_dru_compilation_native.py
```

Fabrication artifact work can select the narrower marker and matching module
family:

```text
Lint-Area: fabrication_lint
Native-Fixture: KICAD_RUN_NATIVE_ARTIFACT_CONNECTIVITY
Test-Path: tests/test_fabrication_connectivity.py
Test-Path: tests/test_fabrication_excellon_coordinate_int_range.py
Test-Path: tests/test_fabrication_excellon_coordinate_validation.py
Test-Path: tests/test_fabrication_excellon_end_marker.py
Test-Path: tests/test_fabrication_excellon_finite_tool_diameters.py
Test-Path: tests/test_fabrication_excellon_tool_diameter_range.py
Test-Path: tests/test_fabrication_excellon_tool_token_validation.py
Test-Path: tests/test_fabrication_gerber_aperture_identity.py
Test-Path: tests/test_fabrication_gerber_aperture_values.py
Test-Path: tests/test_fabrication_gerber_command_validation.py
Test-Path: tests/test_fabrication_gerber_coordinate_format.py
Test-Path: tests/test_fabrication_gerber_end_marker.py
Test-Path: tests/test_fabrication_gerber_region_closure.py
Test-Path: tests/test_fabrication_ipc356_numeric_bounds.py
Test-Path: tests/test_fabrication_lint_gate_scope.py
Test-Path: tests/test_fabrication_mask_area_minimums.py
Test-Path: tests/test_fabrication_mask_area_minimums_native.py
Test-Path: tests/test_fabrication_mask_coverage.py
Test-Path: tests/test_fabrication_paste_area_minimums.py
Test-Path: tests/test_fabrication_paste_area_minimums_native.py
Test-Path: tests/test_fabrication_raster_geometry_bounds.py
Test-Path: tests/test_fabrication_raster_phase_stability.py
Test-Path: tests/test_fabrication_raster_resolution_stability.py
Test-Path: tests/test_fabrication_rect_oval_rotation_native.py
Test-Path: tests/test_fabrication_rotated_rect_oval_land.py
Test-Path: tests/test_fabrication_unbound_drill_hits.py
```

An individual active rule can use the same gate:

```text
Lint-Rule: power.mapped_sequence_dependency_mismatch
Native-Fixture: KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES
```

An area is combined with `design_lint` by the workflow; a rule is selected with
`design_lint_rule(rule_id="...")`. In either case unrelated tests are deselected,
while the selected synthetic regressions and any explicitly named exact-native
fixtures remain enabled. The tag scope is validated before tests run; missing,
ambiguous, inactive, or unsupported declarations fail the prerelease gate. Use a
stable version tag for the full release acceptance run.

Before creating a prerelease tag, save its complete message and preflight it
against the current catalog and workflow. Then validate the created local tag
with the same resolver used by GitHub Actions before pushing:

```sh
.venv/bin/python -I scripts/lint_gate_scope.py --message-file /tmp/lint-tag-message.txt
git tag -a v0.5.0rcNNN -F /tmp/lint-tag-message.txt
.venv/bin/python -I scripts/lint_gate_scope.py --tag v0.5.0rcNNN
```

Replace `NNN` with the tag's actual release-candidate number. Both resolver
modes print the selected pytest expression and native-fixture switches, plus
any explicit test-module paths; the preflight does not create a tag or write
GitHub environment files, and neither command runs the tests.

When an area tag uses `Native-Fixture` together with explicit `Test-Path`
entries, at least one selected test must carry `pytest.mark.native_kicad` and
have a `pytest.mark.skipif` guard that reads each exact declared environment
switch. This prevents a scoped gate from claiming a native lane that its test
selection will not execute. An active rule may list `required_native_fixtures`
in the packaged rule catalog. Every rule-scoped tag for that rule must declare
those exact fixture switches. This binds its focused pytest selector to the
native lane that exercises its catalogued fault and control cases.

Once published, project repositories should pin an exact tested package version.
Upgrade that pin through a pull request that runs the project's focused and full
acceptance lanes. Private projects can then consume public tooling updates without
copying their designs into the tooling repository.
