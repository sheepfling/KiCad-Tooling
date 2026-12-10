# Alphus quality gates

Alphus is an optional development dependency pinned in `pyproject.toml` to the
v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The live
v0.0.3 tag resolves directly to `997e4641c25339dcf31a510c3122aa50f8309ef1`;
it is not the consumer pin. A previously observed stale local annotated tag
in another Alphus checkout is not the live remote ref. Alphus is not a runtime
dependency.

## Run the configured profiles

Install this checkout's development dependencies, then put its .venv/bin first
on PATH. The complexity profile requires the pinned Ruff 0.16.1 backend.

~~~sh
python -m pip install -e '.[dev]'
export PATH="$PWD/.venv/bin:$PATH"
python -I -m alphus --root . --config quality-gates.toml --catalog --json
python -I -m alphus --root . --config quality-gates.toml --profile runtime-types --run --json
python -I -m alphus --root . --config quality-gates.toml --profile python-style --run --json
python -I -m alphus --root . --config quality-gates.toml --profile pydantic-practices --run --json
python -I -m alphus --root . --config quality-gates.toml --profile architecture-candidates --run --json
python -I -m alphus --root . --config quality-gates.toml --profile input-contracts --run --json
python -I -m alphus --root . --config quality-gates.toml --profile complexity-candidates --run --json
python -I -m alphus --root . --config quality-gates.toml --profile test-quality --run --json
python -I -m alphus --root . --config quality-gates.toml --profile module-role-boundaries --run --json
python -I -m alphus --root . --config quality-gates.toml --profile ci-workflows --run --json
python -I -m alphus --root . --config quality-gates.toml --profile shared-utility-duplication --run --json
python -I -m alphus --root . --config quality-gates.toml --profile module-size-candidates --run --json
python -I -m alphus --root . --config quality-gates.toml --profile source-test-coverage --run --json
~~~

Use --plan --profile NAME --json to inspect a profile without running it. A
profile may return a nonzero status after findings reach its configured
threshold. Keep that distinct from a command, configuration, or backend error.

## Gate rollout

quality-gates.toml configures twelve profiles. CI runs
module-role-boundaries and shared-utility-duplication as blocking checks.
ci-workflows and source-test-coverage are informational.

| Profiles                                             | Use                                                                                     |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------- |
| runtime-types, python-style, pydantic-practices      | Python typing, style, and Pydantic review                                               |
| architecture-candidates                              | Advisory source-family review; does not direct module splits                            |
| input-contracts, complexity-candidates, test-quality | Provisional reviews                                                                     |
| module-role-boundaries                               | Blocking named capability-owner boundaries                                              |
| shared-utility-duplication                           | Blocking selected production helper duplication                                         |
| ci-workflows                                         | Informational workflow reuse review                                                     |
| module-size-candidates                               | Provisional review: warning at 1,500 lines, hard limit at 2,000; no split is prescribed |
| source-test-coverage                                 | Provisional execution evidence for declared source/test routes                          |

The source-test profile uses JUnit outcomes and per-test coverage contexts. It
does not infer ownership from module names, establish assertion quality, or
observe subprocess-only execution in the current CI lane. Modified and
untracked mapped files remain unverified. List a test only when it exercises
the declared source owner; keep architecture-only tests in architecture suites.

Keep package-boundaries deferred while the project remains one distribution:
this selector models distribution and imported-package edges, not internal
capability routes. Keep repeated-numeric-limits deferred until numerical
domains and threshold roles have explicit scope.

## Historical gate review (2026-12-04 16:38 UTC)

The development requirement and installed package resolve to published v0.0.2
at `3435f81aff7abac7716a5780d26319e8f314d61d`; `pyproject.toml` pins that exact
commit. The live version tags were rechecked: v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` remains the latest published tag,
and current `main` remains `96a3b776d3fbb1d43e97488db86c7ad9b560723e`.
Published v0.0.2, v0.0.3, and `main` expose the same 62 selectors, so no new
release-backed selector is ready to enable.

All twelve configured profiles were planned and run on Python 3.11.18 with the
pinned Ruff 0.16.1 backend. On dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`, diagnostic identities match the
16:10 scan: runtime-types 39 errors, python-style 234 errors,
architecture-candidates 52 warnings, complexity-candidates 25 warnings, and
module-size-candidates three initializer warnings. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication remain clear. No opaque-mapping finding was emitted; that
is not evidence that every mapping has a transparent contract.

Source-test-coverage produced 75 informational records for 74 owners plus its
aggregate. It checked zero relationships; all mapped owners remain unverified
because the checkout is dirty. This does not establish clean-revision coverage
or justify promotion. Full CI and native KiCad were not run.

Reviewed unpublished branches remain disabled: their test-layout expectation
does not fit behavior-organized test suites; the argparse-precedence and
Euler-rotation candidates are not release-backed and do not provide an
applicable gate for this project. Additional development branches inspected
only extend existing shared-utility or Pydantic reviews. No new selector is
enabled.

Current raw reports are under
`build/alphus-v0.0.2/user-steered-resniff-20261204T163831Z/`; previous scan
receipts remain under the dated directories above.

## Gate review snapshot (2026-12-04 17:05 UTC)

The exact v0.0.2 commit pin and installed Alphus 0.0.2 distribution are
unchanged. Refreshed live refs still show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; their published catalogs still
match the pinned 62 selectors. No new release-backed gate was available or
enabled.

All twelve configured profiles were planned and run after the supplier
freshness change. The scan reports 39 runtime-type errors, 234 Python-style
errors, 52 architecture warnings, 25 complexity warnings, three initializer
warnings, and 77 source-test information records. Six profiles are clear:
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication. The 52 architecture warning
families are unchanged. Five Python-style finding locations moved within the
edited report models; the count is unchanged. No opaque-mapping finding was
emitted, which does not establish that every mapping has a transparent
contract.

The source/test map now declares 76 owners, 161 edges, and 73 test files. Its
77 information records comprise 76 unverified owners and one aggregate; zero
relationships were checked because this checkout is dirty. This is not clean
revision coverage evidence or a promotion basis.

Previously reviewed candidate branches remain unchanged and disabled. The
test-layout expectation remains a poor fit for the behavior-organized tests;
the argparse and Euler candidates remain unpublished/inapplicable, and the
other inspected branches extend existing reviews without adding a selector.
Full CI and exact native KiCad were not run. Raw
reports are under
`build/alphus-v0.0.2/supplier-freshness-route-resniff-20261204T1705Z/`.

## Gate review snapshot (2026-12-04 17:54 UTC)

The dependency and installed distribution remain pinned to v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh installs of the exact remote
v0.0.3 tag at `997e4641c25339dcf31a510c3122aa50f8309ef1` and current `main` at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e` each expose the same 62 selector
IDs as v0.0.2. No new release-backed gate is available to enable.

The separate local Alphus checkout has a stale local tag also named `v0.0.3`:
that local ref resolves to candidate commit
`186323772564aab918a3519265b4043762f50200`, which adds `test-layout` and
reports 63 selectors. It is distinct from the live remote v0.0.3 tag above. An
isolated run of that candidate against `kicad_tooling/` and `tests/` produced
1,393 error-severity findings: 1,177 unmirrored test directories and 216
misplaced modules.

All twelve pinned profiles were planned and run on dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94` with Python 3.11.18 and Ruff
0.16.1. The scan reports 39 runtime-type errors, 234 Python-style errors, 52
architecture warnings, 25 complexity warnings, three initializer warnings,
and 84 source-test information records. Six profiles are clear: Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication. No opaque-mapping finding was emitted; that
does not prove every mapping has an explicit semantic contract.

The source/test map now declares 83 owners, 181 edges, and 74 test files. Its
84 information records comprise 83 unverified owners and one aggregate; zero
relationships were checked because this checkout is dirty. This is not
clean-revision coverage evidence or a promotion basis. Full CI and exact native
KiCad were not run. Current raw reports are under
`build/alphus-v0.0.2/user-requested-resniff-20261204T1754Z/`; the isolated
candidate trial is under
`build/alphus-candidate-186323/test-layout-trial-20261204T1732Z/`.

## Gate review snapshot (2026-12-04 18:34 UTC)

The development dependency remains pinned to published v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and installed metadata confirms
that exact commit. Live refs still resolve v0.0.3 to
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` to
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. Their reviewed published catalogs
retain the same 62 selector IDs as v0.0.2; no new release-backed gate is
available to enable. The stale local v0.0.3 `test-layout` candidate remains
disabled because its earlier exact-tree trial produced 1,393 errors on this
behavior-organized test tree.

All twelve configured profiles were planned and run on Python 3.11.18 with
Ruff 0.16.1. The scan reports 39 runtime-type errors, 234 Python-style errors,
52 architecture warnings, 25 complexity warnings, three module-size
advisories, and 88 source-test information records. Six profiles are clear:
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication. No opaque-mapping finding was
emitted; this does not establish that every mapping has a transparent
contract.

The source/test map declares 87 owners, 187 edges, and 77 test files. Its 88
information records are 87 unverified owners plus one aggregate; zero
relationships were checked because the checkout is dirty. These records do not
establish clean-revision coverage or justify promotion. Full CI and exact
native KiCad were not run. Raw reports are under
`build/alphus-v0.0.2/project-static-source-capture-resniff-20261204T183439Z/`.

The exact finding comparison also exposed a local regression that the aggregate
count hid: `cli_output.summary` rose from complexity 36 to 40. The stage-failure
formatting path was extracted into a focused helper in the same output module.
The interim scan and its bundle are superseded by the final run below.

## Gate review snapshot (2026-12-04 18:53 UTC)

After the output-helper refactor, all twelve configured profiles were planned
and run again with pinned Alphus v0.0.2 and Ruff 0.16.1. The scan reports 39
runtime-type errors, 234 Python-style errors, 52 architecture warnings, 24
complexity warnings, three module-size advisories, and 88 source-test
information records. The `cli_output.summary` complexity warning is gone; the
complexity-candidate count decreased from 25 to 24. No new complexity warning
was introduced. Six profiles remain clear.

The source/test map remains at 87 owners, 187 edges, and 77 test files. Its 88
informational records comprise 87 unverified owners and one aggregate; zero
relationships were checked because the checkout is dirty. Live Alphus refs are
unchanged, and published v0.0.2, v0.0.3, and `main` retain the same 62
selectors. No new release-backed gate is available to enable. Full CI and exact
native KiCad were not run. Final raw reports are
under `build/alphus-v0.0.2/project-static-source-capture-final-resniff-20261204T185342Z/`.

## Gate review snapshot (2026-12-04 19:09 UTC)

After the verification-history readiness comparison contract change, all
twelve configured profiles were planned and run again with pinned Alphus
v0.0.2 and Ruff 0.16.1. The scan reports 39 runtime-type errors, 234
Python-style errors, 52 architecture warnings, 24 complexity warnings, three
module-size advisories, and 88 source-test information records. Six profiles
are clear. Finding identities for runtime types, Python style, complexity,
and module size are unchanged from the prior final scan.

The source/test map now declares 87 owners, 188 edges, and 77 test files. Its
88 information records comprise 87 unverified owners and one aggregate; zero
relationships were checked because the checkout is dirty. Live Alphus refs
remain unchanged, and published v0.0.2, v0.0.3, and `main` retain the same 62
selectors. No new release-backed gate is available to enable. The stale local
`test-layout` candidate remains disabled. Focused
history tests, Ruff, targeted Pyright, and the route document check passed.
Full CI and exact native KiCad were not run. Raw reports are under
`build/alphus-v0.0.2/verification-history-readiness-contract-final-resniff-20261204T190946Z/`.

## Gate review snapshot (2026-12-04 19:28 UTC)

After the review-handoff findings-integrity type change and source/test-map
addition, all twelve configured profiles were planned and run with pinned
Alphus v0.0.2 and Ruff 0.16.1. The scan reports 39 runtime-type errors, 234
Python-style errors, 52 architecture warnings, 24 complexity warnings, three
module-size advisories, and 89 source-test information records. Six profiles
are clear. Finding identities for runtime types, Python style, complexity,
and module size are unchanged from the previous scan.

The source/test map declares 88 owners, 189 edges, and 77 test files. Its 89
information records comprise 88 unverified owners and one aggregate; zero
relationships were checked because the checkout is dirty. Fresh live refs
remain v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. Their carried exact catalog
comparison remains 62 identical selectors. No new release-backed gate is
available to enable. The stale local `test-layout` candidate remains disabled.

The
focused review-handoff/history selection
passed 25 tests; Ruff and targeted Pyright passed; the review-handoff route
document passed Rumdl. Full CI and exact native KiCad were not run. Raw
reports are under
`build/alphus-v0.0.2/review-handoff-integrity-final-resniff-20261204T192706Z/`.

## Gate review snapshot (2026-12-04 19:43 UTC)

All twelve configured profiles were planned and rerun with the pinned Alphus
v0.0.2 package. The Python inventory remained stable at 3,181 files. All
finding identities match the preceding 19:28 scan: 39 runtime-type errors,
234 Python-style errors, 52 architecture warnings, 24 complexity warnings,
three provisional module-size warnings, and 89 source-test information
records. Six profiles are clear.

The source/test map still declares 88 owners, 189 edges, and 77 test files.
All 88 owners remain unverified on this dirty checkout, with no relationships
checked. Keep that profile informational until it can evaluate clean,
revision-matched evidence. The three initializer findings in the provisional
module-size profile do not establish a capability-boundary issue and do not
change the architecture backlog's data-route-first order.

The installed package and `pyproject.toml` both resolve to v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs still point to
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; the exact catalog comparison
still shows the same 62 selectors across all three refs. No new
release-backed gate is available to enable. The `ci-workflows` profile is
already configured and clear.

Raw reports are under
`build/alphus-v0.0.2/goal-resniff-20261204T194221Z/`.

## Gate review snapshot (2026-12-04 20:07 UTC)

After the BOM comparison status contract and its source/test relationships
changed, all twelve configured profile plans and runs completed with the
pinned Alphus v0.0.2 package. The Python inventory remained stable at 3,181
files. Counts are 39 runtime-type errors, 234 Python-style errors, 52
architecture warnings, 24 complexity warnings, three provisional module-size
warnings, and 91 source-test information records. Six profiles are clear.

The source/test map now declares 90 owners, 195 edges, and 82 test files. All
90 owners remain unverified on this dirty checkout, with no relationships
checked. The additional two information records correspond to the newly
mapped purchasing and BOM-comparison model owners. Keep the profile
informational until it evaluates clean, revision-matched evidence. The
architecture profile still reports the same 52 source-family names. The
Python-style profile retains the same 234 path/category/message findings;
three reported line numbers shifted with the added type alias.

The exact v0.0.2 tag target and installed distribution remain
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh refs for v0.0.3 and `main`
remain `997e4641c25339dcf31a510c3122aa50f8309ef1` and
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; the prior exact comparison still
shows 62 identical selectors. No new release-backed gate is available to
enable. `ci-workflows` remains configured and clear.

The focused BOM-comparison, publication, purchasing, and model-ownership
selection passed 34 tests and 69 subtests. Ruff, project-aware Pyright, and
Rumdl on the BOM route and gate pages passed. Full CI and exact native KiCad
were not run. Raw reports are under
`build/alphus-v0.0.2/bom-status-final-resniff-20261204T200653Z/`.

## Gate review snapshot (2026-12-04 20:32 UTC)

After the assembly model-coverage status was typed and its source/test owner
was mapped, all twelve configured profiles were planned and run with the
pinned Alphus v0.0.2 package. Runtime/style plans selected 1,427 Python files.
Counts are 39 runtime-type errors, 234 Python-style errors, 52 architecture
warnings, 24 complexity warnings, three provisional module-size warnings, and
92 source-test information records. Six profiles are clear. All 91 declared
source owners remain unverified on the dirty checkout; no source/test
relationship was checked. The additional informational record is the newly
mapped `assembly_review_models.py` owner. Other compared finding identities
match the previous scan, including all 52 architecture family names.

The installed package and `pyproject.toml` remain pinned to v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh refs for v0.0.3 and `main`
remain `997e4641c25339dcf31a510c3122aa50f8309ef1` and
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; v0.0.2 is unchanged. The pinned
catalog still matches the previous 62 selector IDs, and the refs match the
last exact cross-ref catalog review. No new release-backed gate is available
to enable. `ci-workflows` remains configured and clear; the prior test-layout
candidate remains disabled.

The assembly-review and source/test-coverage suites passed 15 tests. Ruff check/format,
project-aware Pyright, and scoped whitespace validation passed. Full CI and
exact native KiCad were not run. Raw reports are under
`build/alphus-v0.0.2/assembly-model-status-resniff-20261204T2030Z/`.

## Gate review snapshot (2026-12-04 20:55 UTC)

`pyproject.toml` and installed package metadata still resolve to the exact
Alphus v0.0.2 tag target
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs for v0.0.2,
v0.0.3, and `main` match the previous review. The pinned catalog remains at
62 selectors, matching the reviewed v0.0.3 and `main` catalogs; no new
release-backed gate is available to enable. The behavior-organized test-layout
candidate remains disabled.

All twelve configured profile plans and runs completed on Python 3.11.18 with
the project-pinned Ruff 0.16.1 selected first on `PATH`. Counts remain 39
runtime-type errors, 234 Python-style errors, 52 architecture warnings, 24
complexity warnings, and three initializer warnings. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear. The source/test profile produced 94
informational records for 93 owners plus its aggregate. The map now contains
93 owners, 199 edges, and 86 test files; all owners remain unverified and no
relationships were checked because the checkout is dirty.

No opaque-mapping finding appeared; that does not establish that every project
dictionary has a transparent typed contract. Focused tests passed 36
tests with one skip. Full CI and exact native KiCad were not run. Raw profile
receipts are under
`build/alphus-v0.0.2/product-harness-status-resniff-20261204T2049Z/`.

## Gate review snapshot (2026-12-04 21:10 UTC)

After the shared PCB connectivity status owner and its source/test mappings were
added, all twelve configured profile plans and runs completed on Alphus v0.0.2
with Ruff 0.16.1 selected first on `PATH`. Counts are 39 runtime-type errors,
234 Python-style errors, 53 architecture warnings, 24 complexity warnings,
three initializer warnings, and 98 source-test information records. Six
profiles remain clear. The 62-selector catalog matches the prior pinned scan;
no new selector or gate was introduced.

The new `pcb_connectivity_*` source family adds one advisory architecture
candidate. The family warning only requests human review and provides no
coupling or responsibility conclusion. Runtime-type identities are unchanged;
Python-style has three line shifts in the touched report models. The other
non-source-test diagnostic counts are unchanged.

The source/test map now declares 97 owners, 208 edges, and 87 test files. Its
98 informational records comprise 97 unverified owners plus the aggregate;
zero relationships were checked because the checkout is dirty. The extra
records come from the shared status owner and the three report/projection
owners added to the map. The opaque-mapping result remains zero; that does not
establish that every project dictionary has a typed contract.

Full CI and exact native KiCad were
not run. Raw profile receipts are under
`build/alphus-v0.0.2/pcb-connectivity-status-owner-resniff-20261204T2109Z/`.

## Gate review snapshot (2026-12-04 21:39 UTC)

After the prepared-corpus rehearsal receipt contracts and source/test edges
were added, all twelve configured Alphus v0.0.2 profile plans and runs
completed with repository Ruff 0.16.1 selected first on `PATH`. Results are
39 runtime-type errors, 234 Python-style errors, 53 architecture warnings, 24
complexity warnings, three initializer warnings, and 100 source/test
information records. Six profiles remain clear. The pinned catalog still has
62 selectors; fresh v0.0.2, v0.0.3, and `main` refs match the prior exact
catalog review, so no new gate is available to enable.

Runtime-type, Python-style, complexity, and module-size finding identities
match the prior scan after line normalization. The set of all 53 architecture
family names is unchanged. The existing `pcb_connectivity_*` advisory reports
the status owner at its current 15-line size; this is advisory source metadata,
not a coupling or responsibility conclusion. The rehearsal changes added no
architecture family finding.

The source/test map now contains 99 owners, 210 edges, and 88 test files. Its
100 informational records comprise 99 unverified owners plus the aggregate;
zero relationships were checked because the checkout is dirty. The two new
owners are `rehearsal_models.py` and `scripts/rehearse_corpus.py`, each mapped
to `tests/test_corpus_rehearsal.py`. The opaque-mapping result remains zero;
that does not establish that every project dictionary has a typed contract.

The focused rehearsal suite passed nine tests and three subtests; Ruff and
project-configured Pyright passed. Full CI and exact native KiCad were not run.
Raw profile receipts are under
`build/alphus-v0.0.2/prepared-corpus-status-contract-resniff-20261204T2134Z/`.

## Gate review snapshot (2026-12-04 21:52 UTC)

The development dependency and installed package metadata still point to the
published v0.0.2 tag target
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest published version tag
is v0.0.3. Live refs for v0.0.2, v0.0.3, and `main` match the previous catalog
review; the pinned catalog remains at 62 selectors with the same selector-ID
hash. No new release-backed gate or selector is available to enable.

All twelve configured profile plans and runs completed on Python 3.11.18 with
Ruff 0.16.1 first on `PATH`. The runtime-types and python-style runs returned
their configured finding-threshold exit status; their plans and all other
profile commands exited zero, with no command, configuration, or backend
errors. Counts remain 39 runtime-type errors, 234 Python-style errors, 53
architecture warnings, 24 complexity warnings, three initializer advisories,
and 100 source/test information records. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflow reuse, and shared-utility
duplication remain clear.

Finding identities, including architecture-family messages, match the prior
resniff exactly. The source/test map remains at 99 owners, 210 edges, and 88
test files. Its 100 information records comprise 99 unverified owners plus the
aggregate; zero relationships were checked on this dirty checkout.

No opaque-mapping finding appeared; that does not prove all consumer
dictionaries have transparent typed contracts. Full project CI and exact
native KiCad were not run. Raw receipts are under
`build/alphus-v0.0.2/goal-followup-resniff-20261204T2152Z/`.

## Gate review snapshot (2026-12-04 22:15 UTC)

The consumer remains pinned to and installed from Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live v0.0.2, v0.0.3, and `main`
refs match the previous catalog review. The pinned catalog remains at 62
selectors with the same selector-ID hash; no new release-backed gate or
selector is available to enable.

All twelve configured profile plans and runs completed. All plan commands
exited zero; runtime-types and python-style returned their configured finding
threshold exit status, with no command, configuration, or backend errors.
Counts are 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three initializer advisories, and 101
source/test information records. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflow reuse, and shared-utility
duplication remain clear.

The 53 architecture-family names are unchanged. The warning text differs only
in the shared parse-budget counter, which moved from 7,609,225 to 7,609,376
bytes; no new family candidate appeared. Other profile finding identities are
unchanged except for the expected source/test map update. That map now contains
100 owners, 212 edges, and 89 test files; its 101 information records comprise
100 unverified owners plus the aggregate. Zero relationships were checked on
this dirty checkout.

No opaque-mapping finding
appeared, which does not prove all consumer dictionaries have transparent
typed contracts. The focused release-approval and architecture selection
passed four tests; Ruff and project-aware Pyright passed. Full project CI and
exact native KiCad were not run. Raw receipts are under
`build/alphus-v0.0.2/release-approval-status-handoff-resniff-20261204T2215Z/`.

## Gate review snapshot (2026-12-04 22:55 UTC)

The consumer remains installed from the exact Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live refs for v0.0.2, v0.0.3,
and `main` match the previous review. The actual selector sets are identical:
62 selectors with the same selector-ID hash. No new gate or selector is
available to enable.

All twelve configured plans and profile runs completed. Runtime-types and
python-style returned their configured finding-threshold exit status; all
plans and other profile commands exited zero, with no command, configuration,
or backend errors. Counts are 39 runtime-type errors, 234 Python-style errors,
53 architecture warnings, 24 complexity warnings, three module-size
advisories, and 101 source/test information records. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear.

All non-architecture finding identities match the previous scan. The 53
architecture family names also match; after normalizing the shared parse
budget counter, only the verification-history family message changes to reflect
verification_history_models.py growing from 234 to 235 lines. The parse-budget
counter increased by 107 bytes. The source/test map has 100 owners, 214 edges,
and 89 test files; its 101 records comprise 100 unverified owners and the
aggregate. Zero relationships were checked because this checkout is dirty.

The history artifact-kind contract is a local architecture change. The focused
history selection passed 19 tests; Ruff and project-aware Pyright passed. Full
project CI and exact native KiCad were not run. Raw profile receipts are under
`build/alphus-v0.0.2/history-artifact-kind-final-resniff-20261204T2253Z/`.

## User-requested gate resniff (2026-12-04 23:08 UTC)

The development extra and installed distribution both resolve to Alphus
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`. The live v0.0.2 tag,
v0.0.3 tag, and `main` refs resolve to that commit, `997e4641c25339dcf31a510c3122aa50f8309ef1`,
and `96a3b776d3fbb1d43e97488db86c7ad9b560723e`, respectively. Catalog JSON
from all three refs is byte identical: 62 selectors, SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. There
is no new selector or gate to enable. `test-layout` is absent from the
published v0.0.3 and current `main` catalogs; the earlier candidate came from
a separate local Alphus checkout and remains unpublished.

All twelve configured profiles were planned and run with `.venv/bin` first on
`PATH`, using the declared Ruff 0.16.1 backend. Runtime-types reported 39
errors and python-style 234; both returned the configured finding threshold
status. Architecture reported 53 warnings, module size 3, and source/test
coverage 101 information records. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflow reuse, and shared-utility
duplication remain clear. The retained complexity receipt below is incomplete:
its runner returned `operational_failure` for 0 of 1,137 files. Do not treat
that result as the 24-warning complexity scan.

The first invocation inherited global Ruff 0.17.4 and produced a backend
version error. The `user-resniff` receipt still contains the operational
failure even though the checkout venv was selected; a later complete rerun is
recorded below. The local venv contains the declared Ruff 0.16.1. The source/test map at that
scan had 100 owners, 214 edges, and 89 test files; all owners were unverified
because the checkout was modified, so no relationship was checked.

`repository-layout` exists in the catalog, but it checks consumer-declared
paths, manifest values, symbols, and tracked path rules. The architecture
backlog has not yet settled such directory invariants, and this check does not
express capability ownership or typed data routes, so it remains disabled.
`package-boundaries` still describes distribution dependency edges. The
provisional source/test and module-size profiles remain unchanged. Full CI and
exact native KiCad were not run. Raw receipts are under
`build/alphus-v0.0.2/user-resniff-20261204T230242Z/`.

## Verification-history source-commit resniff (2026-12-04 23:37 UTC)

The installed development distribution is Alphus v0.0.2, resolved from the
exact tag target `3435f81aff7abac7716a5780d26319e8f314d61d`; `pyproject.toml`
pins that same commit. The current catalog has 62 selectors, matching the
previous v0.0.2 review. No new selector or gate is available to enable.

All twelve profiles were planned and rerun with `.venv/bin` first on `PATH`,
so the complexity profile used the declared Ruff 0.16.1 backend. Runtime-types
reported 39 errors and Python-style 234; both exited at their configured
finding threshold. Architecture reported 53 warnings, complexity 24, module
size 3, and source/test coverage 101 information records. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear. The 53 architecture family names
and warning count match the previous valid scan; advisory text may shift with
source line and parse-budget values. All non-architecture finding sets match
after normalizing line numbers.

This rescan also checked the earlier `user-resniff` receipt: its complexity
step had returned `operational_failure` for `0/1137` Ruff files, so that receipt
was not valid complexity evidence despite its profile command completing. The
current run processed all 1,137 files and reports the 24 existing warnings.

The source/test map has 100 owners, 218 edges, and 90 unique test files. The
new commit-binding regression is mapped directly to the four owners it
exercises. All owners remain unverified and zero relationships were checked
because the checkout is modified. The source/test profile remains
informational. `repository-layout` remains disabled because project directory
invariants are not yet settled and that selector does not express capability
ownership or typed routes; `package-boundaries` continues to describe
distribution edges. Full CI and exact native KiCad were not run. Receipts are
under
`build/alphus-v0.0.2/verification-history-source-commit-resniff-20261204T233743Z/`.

## Legacy readiness comparability resniff (2026-12-05 00:06 UTC)

The installed development distribution reports Alphus v0.0.2, and
`pyproject.toml` pins commit `3435f81aff7abac7716a5780d26319e8f314d61d`.
The live `v0.0.2` tag resolves to that same commit. The current catalog still
has 62 selectors; no new gate is available to enable. The existing
`repository-layout` candidate remains disabled until project directory
invariants are settled; `package-boundaries` describes distribution dependency
edges rather than capability ownership or typed routes.

All twelve configured profiles were planned and run with `.venv/bin` first on
`PATH`, using the declared Ruff 0.16.1 backend. Runtime-types reported 39
errors and Python-style 234; both returned their configured finding threshold
status. Architecture reported 53 warnings, complexity 24, module size three,
and source/test coverage 103 information records. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear. The resniff comparison found no new
architecture family or non-architecture finding identity after line-number
normalization. The source/test map has 102 owners, 223 edges, and 91 test
files; all remain unverified and zero relationships were checked because the
checkout is modified.

The
scan does not establish full CI or exact native KiCad results. Receipts are
under
`build/alphus-v0.0.2/legacy-readiness-comparability-resniff-20261205T000648Z/`.

## Verification-history artifact comparability resniff (2026-12-05 00:37 UTC)

The development pin remains Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profile
plans and runs completed with the declared Ruff 0.16.1 backend. The catalog
has 62 rules and its SHA-256 matches the preceding scan; no new gate is
available to enable.

Counts match the preceding resniff for runtime-types (39 errors), Python-style
(234 errors), architecture-candidates (53 warnings), complexity-candidates
(24 warnings), and module-size-candidates (three advisories). The six
Pydantic, input-contract, test-quality, module-role, CI-workflow, and shared-
utility profiles remain clear. Complexity processed all 1,137 files without a
backend error. Source/test coverage reports 107 informational findings; the
configured map now has 105 owners, 235 edges, and 92 test files. It checked
zero relationships and marks 102 owners unverified on this modified checkout.

The comparison regression is mapped to eight direct CLI, MCP, history, model,
comparison, evidence, and rendering owners. Full CI and native KiCad were
not run. Receipts are under
`build/alphus-v0.0.2/artifact-comparability-route-resniff-20261205T003701Z/`.

## User-requested architecture-goal re-sniff (2026-12-05 00:49 UTC)

The development extra and installed distribution remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`, which is the live
`v0.0.2` tag target. The live `v0.0.3` and `main` refs remain at the commits
reviewed in bundle v351. The pinned catalog still contains 62 rules with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; its
profiles and finding identities match the preceding 00:44 UTC scan. No new
published gate is available to enable.

All twelve configured profile plans and runs completed with `.venv/bin` first
on `PATH` and the declared Ruff 0.16.1 backend. Findings remain at 39
runtime-type errors, 234 Python-style errors, 53 architecture warnings, 24
complexity warnings, three module-size advisories, and 107 source/test
information records. The six Pydantic, input-contract, test-quality,
module-role, CI-workflow, and shared-utility profiles are clear. Complexity
processed all 1,137 selected files. The source/test map has 105 owners, 235
edges, and 92 test files; 106 owners are unverified and zero relationships
were checked because this checkout is modified. Its one aggregate incomplete
record is informational, not evidence of a test failure.

This repository log records
the configured gate results and adoption decisions only. The verification-
history comparison fix is a KiCad architecture change, not an Alphus defect.

I reviewed relevant catalog candidates. `provenance-as-ownership` requires an
explicit exact-span ownership contract and only detects configured path-only
filters; `semantic-work-in-presentation` requires exact consumer-declared helper
roles; and `run-artifacts` requires named producer/reader flows. None currently
has a stable, narrow policy scope for the active architecture backlog.
`repository-layout` remains deferred until directory invariants are settled,
and `package-boundaries` describes import/package rules rather than capability
ownership. Keep the current twelve profiles and revisit these candidates when
their concrete source routes are selected.

Full CI and
exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/user-requested-architecture-resniff-20261205T004926Z/`.

## User-requested architecture-goal re-sniff (2026-12-05 01:18 UTC)

The development extra and installed distribution remain pinned to the live
Alphus `v0.0.2` tag target
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest published `v0.0.3`
tag and `main` refs remain at `997e4641c25339dcf31a510c3122aa50f8309ef1` and
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; their catalog SHA-256 still matches
the pinned 62-selector catalog. No new published selector is ready to enable.
The separate `test-layout` branch remains an unadopted candidate for the
behavior-organized test tree.

All twelve configured profile plans and runs completed on dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`, with `.venv/bin` first on `PATH`
and Ruff 0.16.1. Results are 39 runtime-type errors, 234 Python-style errors,
53 architecture warnings, 24 complexity warnings, three module-size warnings,
and 107 source/test information records. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
duplication remain clear. The runtime-types and Python-style profiles return 1
at their configured error threshold. The source/test profile remains
unverified because this checkout is modified. Normalized finding identities
match the immediately preceding scan.

The upstream `feature/issue-53-generic-mapping-escape-hatches` branch at
`27236373c236ef58a2b7ec1db266183de833eb5a` adds opt-in domain-mapping
contracts to the existing `input-contracts` implementation. It adds no
catalog selector and is not present in the pinned tag, published `v0.0.3`, or
`main`. Keep it as a candidate for a scoped trial after a supported release
or an isolated exact-revision assessment; do not treat it as an enabled gate.

Full scan receipts are under
`build/alphus-v0.0.2/user-requested-re-sniff-20261205T011828Z/`.

## Verification-history approval-comparability re-sniff (2026-12-05 02:03 UTC)

The development extra and installed environment remain pinned to the live
Alphus `v0.0.2` tag at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The live `v0.0.3` tag is
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` is
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. Pinned, tagged, and main catalogs
are byte-identical: 62 selectors, SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. No new
selector is available to enable. The separate `feature/test-layout-gate` head
remains at `186323772564aab918a3519265b4043762f50200`; its source-mirrored
directory requirement still conflicts with this behavior-organized test tree.

This refresh corrects the prior note about the generic-mapping candidate. The
exact branch commit `27236373c236ef58a2b7ec1db266183de833eb5a` is not an ancestor
of the release or current `main`, but both v0.0.3 and `main` now contain
`domain_mapping_contracts` support inside the existing `input-contracts` rule.
An isolated v0.0.3 trial selected the actual `gltf.Node` JSON-mapping boundary
in `three_d_glb.py`; it returned one informational review prompt at
`_node_matrix.node` for literal reads on lines 255, 257, 258, and 259. The
prompt explicitly says it does not prove a defect. Keep the global policy and
v0.0.2 pin unchanged until the architecture route chooses a concrete typed
owner for this external JSON shape; retain the trial as a route-specific
candidate, not a new selector.

All twelve configured plans and runs completed under v0.0.2 and, separately,
under an isolated v0.0.3 install. Both used the same unchanged 3,185-file
Python inventory at SHA-256
`15f984219d8089d978af64614978fe378b11c01fd1cd9ffcc196e01bf1017b5a`. Counts
match: 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size warnings, and 107
informational source/test records. The six Pydantic, input-contract,
test-quality, module-role, CI-workflow, and shared-utility profiles are clear
under the existing v0.0.2 policy. Source/test relationships remain unverified
because the checkout is modified.

Full CI and exact
native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/verification-history-approval-comparability-resniff-20261205T0146Z/`
and
`build/alphus-v0.0.3/verification-history-route-release-resniff-20261205T0201Z/`.

## Supplier-offer observation semantics re-sniff (2026-12-05 02:32 UTC)

The dev extra and installed distribution remain pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh `git ls-remote` check
returned the same v0.0.2 and v0.0.3 tag targets, `main` target, and two
candidate branch heads recorded above. The installed catalog remains at 62
selectors with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; no new
published gate is ready to enable.

All twelve configured profiles were planned and run on a stable 3,185-file
Python inventory with SHA-256
`b7992fca5c7978027faa1b70f364b6d3f48d31438834acd23effac1102769255` before
and after. Counts remain 39 runtime-type errors, 234 Python-style errors, 53
architecture warnings, 24 complexity warnings, three module-size warnings,
and 107 source/test information records. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
duplication are clear. Runtime-types and Python-style exit 1 at their finding
thresholds. Coverage remains unverified on the dirty checkout.

The full receipt is under
`build/alphus-v0.0.2/supplier-offer-observation-final-resniff-20261205T0232Z/`.

## Architecture-goal pin and gate re-sniff (2026-12-05 02:41 UTC)

`pyproject.toml` still pins Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and the repository `.venv`
reports the same installed version. Fresh remote refs are unchanged: v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, `main`
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`,
`feature/test-layout-gate` `186323772564aab918a3519265b4043762f50200`, and
`feature/issue-53-generic-mapping-escape-hatches`
`27236373c236ef58a2b7ec1db266183de833eb5a`. The installed catalog remains
byte-identical to the previous scan at 62 selectors and SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; the
previous exact-tag comparison found the same catalog in v0.0.3 and `main`. No
new published gate is ready to enable.

All twelve configured profile plans and runs completed on dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`. The 3,185-file Python inventory
was stable before and after at SHA-256
`b7992fca5c7978027faa1b70f364b6d3f48d31438834acd23effac1102769255`, and all
twelve profile diagnostic identities match the preceding re-sniff. Counts
remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size warnings, and 107
informational source/test records. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
are clear. Runtime-types and Python-style exit 1 at their configured error
thresholds. Source/test coverage remains unverified on this modified checkout.

Full CI and exact
native KiCad were not run.

## BOM comparison quantity-coverage re-sniff (2026-12-05 03:04 UTC)

The development extra remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs are unchanged:
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, `main`
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`, `feature/test-layout-gate`
`186323772564aab918a3519265b4043762f50200`, and
`feature/issue-53-generic-mapping-escape-hatches`
`27236373c236ef58a2b7ec1db266183de833eb5a`. The v0.0.2 catalog remains at
62 selectors with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; the
last exact comparison found the same catalog in v0.0.3 and `main`. No new
published gate is ready to enable.

All twelve configured profile plans and runs completed on stable dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`. The 3,185-file Python inventory
was stable at SHA-256
`7d0811d649251d3face95784cfebe0b8f5d2681c1ae805a32e057e28cd16ad25`. Counts
remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size warnings, and 108
informational source/test records. The source/test count increased by one when
`bom_compare.py` was registered to its regression suites; its evidence is
unverified in this dirty checkout. Pydantic, input-contract, test-quality,
module-role, CI-workflow, and shared-utility profiles are clear. Runtime-types
and Python-style exit 1 at their configured error thresholds.

The quantity-coverage correction is a KiCad consumer-contract fix, not an
Alphus defect. Full CI and exact native KiCad were not run. Raw plans, reports, exact exit
codes, catalog output, and source manifests are under
`build/alphus-v0.0.2/bom-comparison-quantity-coverage-final-resniff-20261205T0304Z/`.

## Board-variant quantity-scope re-sniff (2026-12-05 03:40 UTC)

The development dependency remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profile
plans and runs completed; the installed catalog remains at 62 selectors.
Runtime-types reports 39 errors, Python-style 234 errors, architecture
candidates 53 warnings, complexity candidates 24 warnings with Ruff 0.16.1,
and module-size candidates three warnings. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication are clear. The runtime-types and Python-style commands
exit 1 at their configured finding thresholds.

Source/test
coverage now reports 111 informational records: the three registered
board-variant service/model/renderer routes are unverified on this modified
checkout, and the profile checked zero relationships.

The code change makes `quantity_scope` explicit for complete native captures
with unresolved fitted references; schema-2 validation also keeps those
references out of quantity rows and checks counts against listed references.
This is a KiCad consumer contract, not an Alphus defect. Full CI and
exact native KiCad were not run. Raw catalog, plans, reports, stderr, exit
codes, environment, and the pinned Ruff version are under
`build/alphus-v0.0.2/board-variant-quantity-scope-final-resniff-20261205T0340Z/`.

## User-requested v0.0.2 pin and gate re-sniff (2026-12-05 04:14 UTC)

The development extra and installed distribution remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve
configured profiles were planned and run; comparison with the 03:40 UTC scan
found no added or removed finding identities. Counts remain 39 runtime-type
errors, 234 Python-style errors, 53 architecture warnings, 24 complexity
warnings, three module-size warnings, and 111 informational source/test
records. The six Pydantic, input-contract, test-quality, module-role, CI, and
shared-utility profiles remain clear. Runtime-types and Python-style exit 1 at
their configured finding thresholds.

The first complexity invocation resolved system Ruff 0.17.4 from `PATH`, so
Alphus correctly reported a backend-version failure against the configured
0.16.1. Re-running with this checkout's `.venv/bin` first on `PATH` selected
Ruff 0.16.1 and reproduced all 24 prior complexity identities.

The pinned v0.0.2 catalog has 62 selectors and SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. A fresh
install from live v0.0.3 commit `997e4641c25339dcf31a510c3122aa50f8309ef1`
and a fresh install from current `main` commit
`96a3b776d3fbb1d43e97488db86c7ad9b560723e` both return the same selector set
and catalog hash; no new published or current-main gate is available to
enable. This machine's local `v0.0.3` tag still resolves to the unpublished
test-layout candidate `186323772564aab918a3519265b4043762f50200`; it is not the
live remote v0.0.3 tag or current `main` and remains unsuitable for this
behavior-organized test tree.

Source/test records remain unverified on this dirty checkout. Full CI and
exact native KiCad were not run. Raw plans, runs, manifests, and comparison data are under
`build/alphus-v0.0.2/user-requested-resniff-20261205T0348Z/`; the fresh live
v0.0.3 catalog is under
`build/alphus-v0.0.3/catalog-audit-20261205T0350Z/`, and the current-main
catalog is under `build/alphus-main/catalog-audit-20261205T0412Z/`.

## User-requested upstream-head gate re-sniff (2026-12-05 04:24–04:38 UTC)

The installed development dependency is still exactly Alphus v0.0.2: package
metadata reports `0.0.2`, and its `direct_url.json` records requested and
resolved commit `3435f81aff7abac7716a5780d26319e8f314d61d`. `pyproject.toml`
pins that same commit. Fresh remote refs match: v0.0.2
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`.

The pinned and current-main catalogs both contain 62 selectors with identical
SHA-256 `e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`.
The live `release/v0.1.0` branch contains 60 selectors and omits
`repeated-numeric-limits` and `source-test-coverage`. The live issue-53 mapping
branch is version 0.0.1 with 55 selectors and has a targeted `input-contracts`
change for preserving mapping evidence across aliases; its older API and
smaller selector set do not make it a compatible update or close the separate
KiCad opaque-dictionary backlog. The numeric-operator review branch is version
0.0.1 with 28 selectors. Neither adds a selector over the pin. The
unpublished test-layout branch is the only reviewed additive candidate: it
adds `test-layout` for 63 total selectors. Its retained exact-tree trial
reports over 1,300 test-placement findings because it expects source-mirrored
tests; keep it disabled for this behavior-organized test suite.

No new published or current-main gate is available to enable. This pass did
not change `quality-gates.toml`; its existing dirty edits remain intact. No
This pass compared gate catalogs and reused the immediately preceding pinned
profile scan; it did not rerun full CI, exact native KiCad, or the test-layout
trial.
Raw branch catalogs and selector manifests are under
`build/alphus-v0.0.2/user-requested-gate-head-resniff-20261205T0424Z/`.

## Fresh pinned profile re-sniff and tagged-gate review (2026-12-05 04:53–05:04 UTC)

The dependency still resolves to the live v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed package reports
version `0.0.2`. A fresh run of all twelve configured profiles on dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94` used the checkout Ruff 0.16.1 via
`.venv/bin` on `PATH`. It reproduced 39 runtime-type errors, 234 Python-style
errors, 53 architecture-candidate warnings, 24 complexity warnings, three
module-size warnings, and 111 informational source/test records. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflow
reuse, and shared-utility duplication returned no findings. The
source/test-coverage records remain unverified because the checkout is dirty;
the provisional profiles remain provisional.

The pinned, live v0.0.3, and current-main catalogs remain at 62 selectors and
the same SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. The two
additional upstream `quality-gate/*` tags reviewed here are older snapshots;
their 18 and 14 selectors are subsets of the current catalog. They add no
gate to enable, and `module-role-assignments` is already covered by the
configured `module-role-boundaries` profile. No policy change is warranted.

Full CI and exact native KiCad were not run. The first complexity attempt used
global Ruff 0.17.4 and was discarded; the corrected run used the pinned
0.16.1 backend. Raw profile and catalog outputs are under
`build/alphus-v0.0.2/active-goal-route-resniff-corrected-20261205T0455Z/`.

## Measured-acceptance route re-sniff (2026-12-05 05:36 UTC)

The development dependency remains Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata records the
same commit. A fresh catalog and all twelve profile plans and runs completed
with `.venv/bin` first on `PATH`, selecting Ruff 0.16.1. Relative to the
previous pinned run, finding identities are unchanged. Two Python-style
locations moved as edited models grew; one architecture-family description
changed while its finding identity remained stable. Counts remain 39
runtime-type errors, 234 Python-style errors, 53 architecture warnings, 24
complexity warnings, three module-size warnings, and 111 informational
source/test records. The source/test records remain unverified on this dirty
checkout.

Fresh remote refs still resolve v0.0.2 to
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 to
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main to
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. The pinned, v0.0.3, and main
catalogs each contain 62 selectors with identical selector sets. The two
reviewed `quality-gate/*` tags remain older subsets. There is no new gate to
enable and no `quality-gates.toml` policy change is warranted.

The measured-acceptance model invariants are a KiCad consumer contract. Full
CI and exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/measured-acceptance-resniff-20261205T0530Z/`.

## Verification-history readiness route re-sniff (2026-12-05 05:47 UTC)

The installed development dependency remains Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; its direct-install metadata
matches the `pyproject.toml` pin. A fresh catalog and all twelve profile plans
and runs used the checkout's Ruff 0.16.1 backend. The scan reproduced the
previous finding identities and counts: 39 runtime-type errors, 234
Python-style errors, 53 architecture warnings, 24 complexity warnings, three
module-size warnings, and 111 informational source/test records. Those
source/test records remain unverified because the checkout is dirty.

Live refs still point v0.0.2 to `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 to `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main to
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. Pinned, v0.0.3, and main each
have the same 62-selector catalog. The two reviewed `quality-gate/*` tags
remain older subsets at 18 and 14 selectors. No new gate is available to
enable and `quality-gates.toml` remains unchanged.

The readiness comparison mismatch is a consumer contract issue. Full CI and
exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/verification-history-readiness-key-resniff-20261205T0547Z/`.

## Final verification-history source-map re-sniff (2026-12-05 05:55 UTC)

After registering the verification-history source identity test and the
timeline service/model suites in the source-test map, all twelve profile plans
and runs completed again on the pinned v0.0.2 install. The eleven
non-coverage profiles retained their prior finding identities and counts:
runtime-types 39, python-style 234, architecture 53, complexity 24, and
module-size 3; Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication remained clear.
Source/test information increased from 111 to 113. The two added records are
the new timeline owners marked `[coverage:unverified]` because this checkout
contains uncommitted edits; the coverage backend reports 112 unverified and
zero verified relationships. These are provisional consumer-evidence states.

The current pinned, v0.0.3, and main catalogs still contain the same 62
selectors. Live tag and branch refs match the preceding audit, and the two
reviewed `quality-gate/*` snapshots remain subsets. No new gate is available
to enable and the source-map edit did not add or activate a profile selector.
Full CI and exact native KiCad were not run. Final receipts are under
`build/alphus-v0.0.2/verification-history-readiness-key-final-resniff-20261205T0555Z/`.

## Fresh v0.0.2 pin and gate re-sniff (2026-12-05 06:03 UTC)

The development pin and installed distribution still resolve to Alphus v0.0.2
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The fresh catalog contains
62 selectors with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`.
Pinned v0.0.2, live v0.0.3, and current `main` catalogs match. The untagged
`release/v0.1.0` branch has 60 selectors and adds none. The only additive
current head remains the unpublished `test-layout` selector; its retained
behavior-tree trial has 1,393 placement findings, so it remains disabled.

All twelve configured profile plans and runs completed under Python 3.11.18
and Ruff 0.16.1. Runtime-types reported 39 errors and Python-style reported
234 errors, both reaching their configured finding thresholds. Architecture
reported 53 warnings, complexity 24, module-size 3, and source-test coverage
113 informational records. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication reported
no findings. Compared with the preceding 05:55 UTC scan, finding identities
match for runtime-types, Python-style, architecture, complexity, module-size,
and source-test coverage. Coverage remains unverified on this dirty checkout:
112 records are marked unverified, zero relationships are verified, and one
aggregate record is incomplete.

No new published gate is available to enable. Full CI and exact native KiCad
were not run. Raw plans, runs, version metadata, and live refs are under
`build/alphus-v0.0.2/architecture-goal-user-resniff-20261205T0603Z/`.

## Post-schema-4 architecture-route re-sniff (2026-12-05 06:28 UTC)

The development pin and installed distribution remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The fresh catalog still contains
62 selectors with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; pinned
v0.0.2, live v0.0.3, and current `main` catalogs match. No new published gate
is available. The unpublished `test-layout` candidate remains disabled after
its retained behavior-tree trial reported 1,393 placement findings.

All twelve configured profiles completed under Python 3.11.18 and Ruff
0.16.1. Counts remain 39 runtime-type errors, 234 Python-style errors, 53
architecture warnings, 24 complexity warnings, three module-size warnings,
and 113 source-test information records. The only Python-style location move
is an existing `legacy-pydantic-fields` finding at line 71 in
`release_readiness_view_models.py`. Architecture family names and member sets
are unchanged. Coverage remains unverified on this dirty checkout: 112
records are unverified, zero relationships are verified, and one aggregate
record is incomplete.

Full CI and exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/readiness-manifest-release-id-resniff-20261205T0628Z/`.

## Alphus v0.0.3 differential baseline (2026-12-05 07:03 UTC)

After the schema-4 route, v0.0.3 was installed from the published tag in an
isolated environment and all twelve configured profile plans and runs were
compared against the v0.0.2 receipt on the same checkout, Python 3.11.18, and
Ruff 0.16.1. Every plan and every complete finding record matched exactly.
Counts remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size warnings, and 113
source-test information records. The project now pins and installs exact tag
target `997e4641c25339dcf31a510c3122aa50f8309ef1`.

After installation, the project's `.venv` reran all twelve profile plans and
runs. Every plan and complete finding record again matched the v0.0.2 baseline
exactly; the installed distribution's direct URL resolves to the pinned tag
commit.

The pinned v0.0.3 `--catalog --json` output also matches v0.0.2 exactly: 62
selectors, with no new released gate to enable. The catalog still emits
`applies_to` and advisory `domains` but omits the rule morphology available in
the v0.0.3 package. Consequently the public catalog cannot filter the new
claim kind, detection mechanism, inspected scope, evidence kind, or evaluation
maturity metadata.

The comparison receipt, including isolated-trial and project-`.venv` plans and
runs, catalog, and differential summary, is under
`build/alphus-v0.0.3/consumer-differential-20261205T0650Z/`. The checkout is
dirty; source-test coverage remains provisional. Full CI and exact native KiCad
were not run.

## Current Alphus gate review (2026-12-05 07:21 UTC)

A fresh run in the installed v0.0.3 environment completed all twelve profile
plans and runs. Every plan and complete finding record matches the prior
project-environment run exactly: 39 runtime-type errors, 234 Python-style
errors, 53 architecture warnings, 24 complexity warnings, three module-size
warnings, and 113 source-test information records. Six profiles remain clear;
only runtime-types and python-style returned their configured finding-threshold
exit status.

The live public catalog remains an exact 62-selector match to the previous
catalog, so there is no new released gate to enable. Source-test coverage stays
provisional on this dirty checkout: 112 records are unverified, zero
relationships are verified, and one aggregate record is incomplete. Full CI
and exact native KiCad were not run.

The complete receipt and profile-by-profile comparison are under
`build/alphus-v0.0.3/final-resniff-20261205T072123Z/`.

## Consumer gate catalog and full resniff (2026-12-05 08:04 UTC)

The development dependency and installed environment are pinned to the
published v0.0.3 tag target `997e4641c25339dcf31a510c3122aa50f8309ef1`;
v0.0.2 remains the prior baseline. The fresh v0.0.3 catalog matches the
previous catalog byte-for-byte at 62 selectors. Twelve selectors are
configured in this repository and 50 remain available but unconfigured. No
new gate was enabled.

The consumer-owned `kicad-team quality-gates` command joins the public Alphus
catalog, `quality-gates.toml` profile and rollout routes, and
`quality-gate-consumer.toml` CI enforcement policy. It filters by exact
selector, public `applies_to`, advisory domain, plugin, policy section or
category, profile, rollout, and CI enforcement. JSON output includes SHA-256
identities for those inputs and the CI entrypoint. `domains` remain advisory;
the public response does not expose library, claim, or evidence morphology.
Missing upstream dimensions are labeled as unavailable rather than inferred.

For example:

~~~sh
kicad-team quality-gates --root . --format text --applies-to python
kicad-team quality-gates --root . --format json --category checks.module_roles
kicad-team quality-gates --root . --format text --ci-enforcement blocking
~~~

The final scan planned and ran all twelve profiles with Python 3.11.18 and
Ruff 0.16.1. Runtime-types and python-style reached their configured finding
thresholds with 39 and 234 errors. Architecture reported 53 advisory families;
complexity reported 24 warnings; module-size reported three warnings. Pydantic
practices, input-contracts, test-quality, module-role boundaries, CI workflows,
and shared-utility duplication were clear. Source-test coverage reported 116
informational records: 115 unverified owners, zero verified relationships, and
one incomplete aggregate on the dirty checkout. Its three new catalog-source
routes are therefore recorded but not promoted.

The focused catalog, architecture, source-test-reference, and surface suites
passed 43 tests; the complete CLI/MCP surface suite passed 34 tests with the
separate public template checkout. Ruff and project-aware Pyright passed. Full
CI and exact native KiCad were not run; no module was split.

The raw plans, runs, exact catalog, joined consumer catalog, and differential
summary are under
`build/alphus-v0.0.3/architecture-catalog-resniff-20261205T080455Z/`.

## Post-verification-route re-sniff (2026-12-05 08:55 UTC)

The installed development dependency remains pinned to published Alphus v0.0.3
commit 997e4641c25339dcf31a510c3122aa50f8309ef1. The live public catalog is
still byte-identical to the 08:04 catalog at 62 selectors. Twelve selectors
are configured, 50 remain unconfigured, and no new gate is available to enable.
The live tag query also found no version tag newer than v0.0.3; main remains at
96a3b776d3fbb1d43e97488db86c7ad9b560723e.

All twelve profile plans and runs completed after the project-verification
schema-2 pass contract was added. Runtime-types and Python-style reached their
configured thresholds at 39 and 234 errors; architecture reported 53 warnings,
complexity 24 warnings, and module-size three warnings. The six clear profiles
remain Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication. Source-test coverage rose from 116 to 119 information
records as the source map expanded to 117 owners, 255 edges, and 97 test files.
The 53 architecture records are flat-source-family review candidates, not
God-file findings or split instructions. The three module-size records are
initializer-contains-definition advisories; no physical file-size threshold
finding fired against the configured 1,500-line warning and 2,000-line hard
limits.
The dirty-checkout aggregate says 118 records are unverified, zero relationships
were checked, zero are missing, and one aggregate is incomplete. Treat this as
provisional until clean matched CI observes the routes.

The architecture profile retained 53 advisory families with refreshed family
context; no new severity class or selector appeared. APL-KT-034 remains
provisional because the public catalog still omits morphology fields. No new
complaint ID was opened and no upstream issue, pull request, or maintainer
message was sent. Full CI and exact native KiCad were not run.

The twelve plan/run outputs, exact catalog, consumer catalog, installed pin
metadata, and profile differential are under
build/alphus-v0.0.3/verification-pass-contract-resniff-20261205T0848Z/.

## Supplier timeline artifact map re-sniff (2026-12-05 09:17 UTC)

The installed dependency still resolves to v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; a live tag query found no newer
version tag. All twelve profile plans and runs completed with Python 3.11.18
and pinned Ruff 0.16.1. `.venv/bin` was placed first on `PATH` so Alphus
selected the configured complexity backend. A preliminary attempt without that
PATH prefix found Ruff 0.17.4 and returned an operational failure; that attempt
was excluded from this scan record.

All twelve plans and the catalog match the 08:48 resniff. Eleven profile runs
are identical; the architecture run refreshed one advisory's parser-byte-
budget context by 138 bytes, with the same 53 finding identities and severities.
Counts remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three initializer-structure warnings, and
119 source-test information records. Six profiles were clear.
No runtime-type, Python-style, architecture, or complexity finding names the
changed supplier timeline service or its architecture regression. The
source-test profile does name the modified service as unverified on this dirty
checkout; the aggregate reports 118 unverified, zero relationships checked, zero
missing, and one incomplete record.

The public catalog hash remains
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee` with 62
selectors: 12 configured and 50 unconfigured. No new gate is ready to enable.
No new complaint ID was opened; APL-KT-034 remains provisional. No upstream
issue, pull request, or maintainer message was sent. Full CI and exact native
KiCad were not run.

The raw plans, runs, catalog, and summary are under
`build/alphus-v0.0.3/supplier-timeline-artifact-types-resniff-20261205T0917Z/`.

## Parts receipt inventory re-sniff (2026-12-05 09:40 UTC)

The dependency in `pyproject.toml` and the installed distribution resolve to
published Alphus v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 remains the comparison
baseline. A fresh live tag query found no newer version tag. Live `main`
remains at `96a3b776d3fbb1d43e97488db86c7ad9b560723e`; the catalog captured for
that exact commit has the same 62 selector records and rule fields as v0.0.3.
The project environment used Python 3.11.18 and Ruff 0.16.1, with `.venv/bin` first on
`PATH` for Alphus' complexity backend.

All twelve configured profile plans and runs completed. Runtime-types and
Python-style reached their configured thresholds with 39 and 234 errors;
architecture reported 53 warnings, complexity 24, and the module-size profile
reported three initializer-structure advisories; it found no physical-size
limit violations.
Pydantic practices, input-contracts, test-quality, module-role boundaries, CI
workflows, and shared-utility duplication were clear. The architecture profile
retained all 53 finding identities and severities; one advisory's shared parser
byte-budget context increased by 120 bytes. The remaining ten profile results
match the 09:17 run. The two parts publication owners appear as unverified on this
dirty checkout, and source-test coverage reports 121 information records: 120
unverified, zero relationships checked, zero missing, and one incomplete
aggregate. This is not clean-revision coverage evidence.

The fresh public catalog is byte-identical to the 09:17 catalog, with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`: 62
selectors, 12 configured and 50 unconfigured. No new gate is available to
enable. APL-KT-034 remains provisional; this scan confirmed no new complaint
candidate. Consumer complaint tracking is kept outside the KiCad repository.
No issue, pull request, or maintainer message was sent.

The focused parts-operation architecture suite passed 10 tests. Ruff,
format-check, project-aware Pyright, Rumdl on the two route documents, and
`git diff --check` passed. Full CI and exact native KiCad were not run. Raw
catalog, plans, and runs are under
`build/alphus-v0.0.3/architecture-route-resniff-20261205T0940Z/`.

## Supplier handoff source-map re-sniff (2026-12-05 10:08 UTC; refs at 10:20 UTC)

The project pin and installed metadata still resolve to Alphus v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the prior version tag.
The 10:20 remote ref query found no newer version tag. Live `main` remains at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`; both remote `quality-gate/*`
tags are ancestors of that commit. The scan used `.venv/bin` first on `PATH`
and completed all twelve profile plans and runs.

Runtime-types and Python-style reached their configured thresholds with 39 and
234 errors. Architecture reported 53 warnings, complexity 24, and module-size
three initializer-structure advisories; no physical-size threshold finding
fired. Pydantic practices, input-contracts, test-quality, module-role
boundaries, CI workflows, and shared-utility duplication were clear. All
non-coverage finding identities and severities match the 09:40 run; one
architecture advisory refreshed its shared parser-byte context by 957 bytes.

The source/test map contains 120 owners, 262 edges, and 101 test files. The
profile reports 122 information records: 121 unverified records, zero
relationships checked, zero missing, and one incomplete aggregate on this
dirty checkout. The newly mapped supplier-handoff model is consumer code
evidence, not an Alphus defect. Coverage remains provisional until matched
clean CI observes these relationships.

The public catalog hash remains
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee` with 62
selectors: 12 configured and 50 unconfigured. No new gate is ready to enable.
APL-KT-034 remains provisional and no new complaint candidate was confirmed;
the separate external ledger records the result. No upstream issue, pull
request, or maintainer message was sent.

The focused purchasing ownership, part-selection ownership, and source-hash
architecture selection passed 22 tests. Ruff check/format, project-aware
Pyright (zero diagnostics), Rumdl on the supplier route and external ledger,
and `git diff --check` passed. A file-wide Rumdl pass on `ARCHITECTURE_MAP.md`
still reports 65 MD060 table-alignment findings outside the prose change. Full
CI and exact native KiCad were not run.

The catalog and all twelve plan/run pairs are under
`build/alphus-v0.0.3/supplier-handoff-source-maps-resniff-20261205T1008Z/`.

## Purchasing report map re-sniff (2026-12-05 10:30 UTC)

The installed pin remains Alphus v0.0.3. All twelve profile plans and runs
completed with `.venv/bin` first on `PATH`. Runtime-types and Python-style
remain at 39 and 234 errors; architecture remains at 53 warnings, complexity
at 24, and module-size at three initializer-structure advisories. Six profiles
are clear. The non-coverage findings retain their prior identities and
severities; one architecture advisory refreshed its shared parser-byte context
by 374 bytes.

Source-test coverage is unchanged at 122 information records: 121 unverified,
zero checked relationships, zero missing, and one incomplete aggregate. The
map still contains 120 owners, 262 edges, and 101 test files; the modified
`purchasing_models.py` owner was already mapped. This remains provisional on
the dirty checkout.

The public catalog remains at 62 selectors, 12 configured and 50 unconfigured,
with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. No new
gate is ready to enable. APL-KT-034 remains provisional; the scan produced no
new complaint candidate. The separate external ledger was updated; no
upstream issue, pull request, or maintainer message was sent.

The focused purchasing, report-publication, and workflow selection passed 61
tests and 107 subtests with the public template checkout supplied through
`KICAD_TEMPLATE_ROOT`. Ruff check/format, project-aware Pyright (zero
diagnostics), parts-route Rumdl, and `git diff --check` passed. Full CI and
exact native KiCad were not run.

The catalog and all twelve plan/run pairs are under
`build/alphus-v0.0.3/purchasing-report-map-resniff-20261205T1030Z/`.

## Purchasing map re-sniff (2026-12-05 10:41 UTC)

The installed dependency and `pyproject.toml` still pin Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Live tags confirm v0.0.2 is the
prior tag and v0.0.3 remains newest; live `main` is
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. All twelve profile plans and runs
completed.

Runtime-types remains at 39 errors, Python-style at 234 errors, architecture at
53 warnings, complexity at 24 warnings, and module-size at three
initializer-structure advisories. The other six profiles are clear. The
non-coverage finding identities and severities match the 10:30 scan, with one
architecture advisory refreshing its shared parser-byte context by 938 bytes.
The source/test profile now reports 123 information records: 122 unverified,
zero checked relationships, zero missing relationships, and one incomplete
aggregate on this dirty checkout. The map contains 121 owners, 266 edges, and
103 unique test files.

The public catalog remains at 62 selectors (12 configured and 50
unconfigured), with SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`.
No newly available gate or configured-scope finding makes an additional gate
ready to enable. `package-boundaries` is a relevant unconfigured candidate,
but its policy needs explicit distribution roots, allowed import/dependency
edges, and approved dynamic-loading paths. Those inputs should follow the
stabilized capability ownership map; this selector is not a new v0.0.3 gate.
The source/test coverage change is consumer mapping evidence, not an Alphus
complaint. No new complaint candidate was confirmed; APL-KT-034 remains
provisional and no upstream issue, pull request, or maintainer message was
sent.

The catalog and all twelve plan/run pairs are under
`build/alphus-v0.0.3/purchasing-maps-resniff-20261205T1041Z/`.

## Connectivity-view route re-sniff (2026-12-05 11:24 UTC)

The checkout and installed metadata resolve Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Live tags confirm v0.0.2 is
prior; `main` remains `96a3b776d3fbb1d43e97488db86c7ad9b560723e`. All twelve
configured profile plans and runs completed. The public catalog remains at 62
selectors (12 configured, 50 unconfigured), SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; its
selector IDs match the 11:12 scan. No new gate is ready to enable.

Runtime-types reports 39 errors, Python-style 234 errors, architecture 53
warnings, complexity 24 warnings, and module-size three
`initializer-contains-definition` advisories. Six profiles are clear:
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication. Non-coverage finding identities and
severities match the 11:12 scan. Architecture-family identities also match;
the shared import-parser context increased from 7,656,734 to 7,657,122 bytes
(+388 bytes). These family findings remain low-confidence advisories, not
ownership diagnoses or split instructions.

The source/test map now declares 127 owners, 278 edges, and 108 unique test
files. Its 129 information records comprise 128 unverified records and one
incomplete aggregate; zero relationships were checked and zero were missing
because this checkout is dirty. The two Connectivity View owners and four
edges are mapped, but remain unverified until revision-matched CI observes
them. The report is consumer-state freshness evidence, not an Alphus defect.

`package-boundaries` remains a relevant unconfigured selector, but needs
explicit package roots, allowed dependency edges, and approved dynamic-loading
paths after capability ownership stabilizes. It is not a new catalog selector.
No new complaint candidate was confirmed; APL-KT-034 remains provisional in
the separate ledger. No upstream issue, pull request, or maintainer message was
sent. Full CI and exact native KiCad were not run.

The catalog and all twelve plan/run pairs are under
`build/alphus-v0.0.3/architecture-connectivity-resniff-20261205T1124Z/`.

## Measured-comparison map re-sniff (2026-12-05 11:46 UTC)

The checkout and installed metadata remain pinned to Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is prior and live `main`
remains `96a3b776d3fbb1d43e97488db86c7ad9b560723e`. All twelve profile plans
and runs completed. The catalog remains at 62 selectors (12 configured, 50
unconfigured) with hash
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`. The
selector IDs match 11:24; no new gate is ready to enable.

Runtime-types reports 39 errors, Python-style 234 errors, architecture 53
warnings, complexity 24 warnings, and module-size three
`initializer-contains-definition` advisories. Six profiles are clear.
Non-coverage finding identities and severities match 11:24. Architecture
family identities are unchanged; shared parser context increased from
7,657,122 to 7,657,702 bytes (+580 bytes).

The source/test map remains at 127 owners, 278 edges, and 108 unique test
files. Source-test coverage reports 129 information records: 128 unverified,
zero checked relationships, zero missing, and one incomplete aggregate on the
dirty checkout. No mapping was added for this slice because the measured
comparison model, coordinator, and evidence owner were already related to the
behavior and publication architecture suites.

`package-boundaries` remains a relevant unconfigured selector pending explicit
package roots, dependency edges, and dynamic-loading allowances. It is not a
new selector or ready-to-enable gate. No new complaint candidate was
confirmed; APL-KT-034 remains provisional in the separate feedback ledger. No
upstream issue, pull request, or maintainer message was sent.

The measured-comparison selection passed 28 tests; Ruff and project-aware
Pyright passed with zero Pyright diagnostics. Full CI and exact native KiCad
were not run. The catalog and all twelve profile plan/run pairs are under
`build/alphus-v0.0.3/measured-comparison-map-resniff-20261205T1146Z/`.

## Physical-voltage and thermal route re-sniff (2026-12-05 12:11 UTC)

Installed metadata and `pyproject.toml` resolve Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Live tags confirm v0.0.2 is prior, v0.0.3 is newest, and
`main` remains `96a3b776d3fbb1d43e97488db86c7ad9b560723e`. The public Alphus catalog still has 62
selectors, with no additions or removals. The joined consumer report remains at 62 selectors, 12
configured, and 50 unconfigured. No new gate is ready to enable.

All twelve profile plans and runs completed on Python 3.11.18 with Ruff 0.16.1
first on PATH. Findings are 39 runtime-types, 234 Python-style, 53
architecture, 24 complexity, three initializer advisories, and 129 source-test
information records. Non-coverage finding identities and severities match
11:46. Architecture-family identities also match; shared parser context grew
from 7,657,702 to 7,658,624 bytes (+922). Source-test coverage remains 128
unverified, zero checked, zero missing, and one incomplete aggregate on the
dirty checkout.

`package-boundaries` remains a useful unconfigured candidate pending explicit
distribution roots, allowed dependency edges, and dynamic-loading paths. It is
not a new selector or ready-to-enable gate. No new complaint candidate was
confirmed; APL-KT-034 remains provisional and unsubmitted. The map contract
change is consumer architecture work, not evidence of an Alphus defect. No
issue, pull request, or maintainer message was sent. Full CI and exact native
KiCad were not run.

A first diagnostic attempt used system Ruff 0.17.4 and failed the pinned
complexity backend check. It was superseded by the complete scan above with the
required Ruff 0.16.1; no project finding was taken from the failed attempt.

The catalog and all twelve profile plan/run pairs are under
`build/alphus-v0.0.3/physical-thermal-map-resniff-20261205T1211Z/`.

## 2026-12-05 12:30 UTC measured-series route refresh

The installed and pinned Alphus version remains v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; live tags still show v0.0.2 as
prior. All twelve profile plans and runs completed with Python 3.11.18 and
Ruff 0.16.1. The public catalog still contains 62 selectors, with no selector
additions or removals. The joined consumer catalog retains 12 configured and
50 unconfigured selectors.

Finding counts remain 39 runtime-types, 234 Python-style, 53 architecture, 24
complexity, and three module-size advisories. Six profiles are clear. All
non-coverage finding identities and severities match the 12:11 scan; the
shared architecture parser context increased by 321 bytes. Source-test
coverage reports 131 information records: 130 unverified, zero checked, zero
missing, and one incomplete aggregate because the checkout is dirty. The two
new source/test owners are consumer evidence only; they are not an Alphus
defect.

`package-boundaries` remains the only current architecture-oriented candidate
with plausible value, pending explicit distribution roots, allowed dependency
edges, and dynamic-loading paths. It remains unconfigured and is not ready to
enable. No new complaint candidate was confirmed; APL-KT-034 remains
provisional and unsubmitted. No issue, pull request, or maintainer message was
sent. Evidence is under
`build/alphus-v0.0.3/measured-series-map-resniff-20261205T1225Z/`.

## 2026-12-05 12:53 UTC re-sniff

The installed dependency remains pinned to v0.0.3 at
997e4641c25339dcf31a510c3122aa50f8309ef1. Live tags contain v0.0.1, v0.0.2,
and v0.0.3; v0.0.3 is newest. Live main remains at
96a3b776d3fbb1d43e97488db86c7ad9b560723e. The fresh public catalog still has
62 selectors, with 12 configured and 50 unconfigured. No gate is newly ready
to enable. package-boundaries remains an unconfigured candidate until package
roots, allowed dependency edges, and dynamic-loading paths are explicit.

All twelve profile plans and runs completed. Results: 39 runtime-type errors,
234 Python-style errors, 53 architecture warnings, 24 complexity warnings,
three initializer advisories, and 134 source-test information findings (133
unverified plus one incomplete aggregate on the dirty checkout). Non-coverage
totals did not change; two existing legacy-Pydantic findings moved line
positions with their map fields. The electrical chart route added three
source/test owners, nine edges, and five test files; this is consumer mapping
evidence, not an Alphus defect.

## 2026-12-05 13:11 UTC Grounding View route refresh

Installed Alphus remains v0.0.3 at
997e4641c25339dcf31a510c3122aa50f8309ef1. The public catalog remains at 62
selectors, 12 configured and 50 unconfigured; its hash is unchanged from the
prior scan, and there are no new selectors or gates ready to enable.

All twelve profile plans and runs completed. Counts remain 39 runtime-type
errors, 234 Python-style errors, 53 architecture warnings, 24 complexity
warnings, and three initializer advisories. Source-test coverage increased to
136 information records (135 unverified plus one incomplete aggregate) after
two Grounding View source owners were mapped. Zero relationships were checked
because the checkout is dirty. All non-coverage finding identities and
severities match the 12:48 scan; architecture parse context increased by 455
bytes. These mapping results are consumer evidence, not an Alphus defect.

The map now records 134 source owners, 294 edges, and 117 unique test files.
package-boundaries remains the existing unconfigured candidate pending
explicit distribution roots, allowed dependency edges, and dynamic-loading
paths. No new complaint candidate was confirmed.

## 2026-12-05 13:24 UTC PCB Return Path View re-sniff

The checkout remains pinned to Alphus v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`, which matches the published v0.0.3
tag; v0.0.2 is prior. The quality-gates configuration hash is unchanged from
the completed scan. All twelve profile plans and runs completed. The public
catalog remains at 62 selectors, 12 configured and 50 unconfigured, with no
selector additions or removals and no new gate ready to enable.

Results remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, and three initializer advisories.
Source-test coverage increased to 137 information records (136 unverified,
zero checked, zero missing, one incomplete aggregate) after the return-path
service owner was mapped; those status classifications are provisional because
the checkout is dirty. All non-coverage finding identities and severities match
the 13:11 scan. The existing `package-boundaries` candidate remains
unconfigured pending explicit distribution roots, allowed dependency edges, and
dynamic-loading paths. The public catalog hash remains
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; its rule
records still omit the morphology fields in APL-KT-034. The omission is
reproducible, but the candidate stays provisional because public API intent is
not established.

No new complaint candidate was confirmed. APL-KT-034 remains provisional in
the separate feedback ledger. The added mapping and dirty-checkout statuses
are consumer findings, not Alphus defects. Full receipts are under
`build/alphus-v0.0.3/pcb-return-path-view-resniff-20261205T1324Z/`.

## 2026-12-05 13:51 UTC Product Revision BOM route re-sniff

The current v0.0.3 profile run used checkout Ruff 0.16.1 and completed all
twelve plans and runs. It reports 39 runtime-types, 234 Python-style, 53
architecture, 24 complexity, and three initializer advisories. The 138
source-test information findings are 137 unverified, zero checked, zero
missing, and one incomplete aggregate on the dirty checkout. Non-coverage
finding identities and severities match the 13:24 scan. The source/test map
now contains 136 owners, 299 edges, and 119 unique test files.

The public catalog remains at 62 selectors, 12 configured and 50 unconfigured;
its hash is unchanged and no new selector or gate is ready to enable. The
existing `package-boundaries` candidate remains unconfigured pending explicit
distribution roots, allowed dependency edges, and dynamic-loading paths. The
Product Revision BOM owner mapping is consumer test-routing evidence, not an
Alphus complaint. APL-KT-034 remains provisional in the separate feedback
ledger; no new complaint candidate was confirmed.

The first scan attempt resolved system Ruff 0.17.4 and its complexity profile
reported an operational failure. That receipt is marked incomplete. The valid
scan was rerun with `.venv/bin` first on `PATH`. Its receipt is under
`build/alphus-v0.0.3/product-revision-bom-artifact-map-resniff-20261205T1351Z/`.

## 2026-12-05 14:04 UTC current-tree re-sniff

The installed package and `pyproject.toml` remain pinned to published Alphus
v0.0.3 commit `997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is prior.
The valid scan completed all twelve plans and runs with checkout Ruff 0.16.1.
Runtime-types reports 39 errors and Python-style 234; those two profiles exit
with findings. Six profiles are clear: Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
duplication. Architecture reports 53 warnings, complexity 24, and module-size
three initializer-structure warnings.

The source/test map and configuration hash are unchanged from the 13:51 scan:
136 source owners, 299 edges, 119 unique test files, and SHA-256
`843a156387a28cdc86827e35858287611eb66cf40310e20401e4b8794cd4ecae`.
Coverage reports 138 information findings (137 unverified, zero relationships
checked, zero missing, and one incomplete aggregate) because the checkout is
dirty. These are not clean-revision coverage results.

The public catalog remains at 62 selectors, 12 configured and 50
unconfigured. Its SHA-256 remains
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`; no
selector changed and no new gate is ready to enable. `package-boundaries`
remains deferred pending explicit distribution roots, allowed dependency
edges, and dynamic-loading paths. `repeated-numeric-limits` remains deferred
pending explicit numeric-domain and threshold ownership.

The external complaint ledger rechecked APL-KT-034 and the previously
preserved APL-KT-004 candidate; no new candidate was confirmed. The exact
current status and receipts are recorded separately from this gate report.
The complete raw receipt is under
`build/alphus-v0.0.3/user-requested-current-tree-resniff-20261205T140431Z/`.

## 2026-12-05 14:34 UTC Findings View route re-sniff

The current v0.0.3 run completed all twelve configured profile plans and runs
with checkout Ruff 0.16.1. It reports 39 runtime-type findings, 234
Python-style findings, 53 architecture warnings, 24 complexity warnings, and
three initializer-structure advisories. The first shared-utility run found a
duplicate digest-freezing helper in the Findings View model. The route now
delegates to the existing shared helper; the post-fix shared-utility profile
reports zero findings, and runtime-type and Python-style counts remain 39 and
234. Module-size reports no physical line-size findings.

The source/test profile now sees 138 owners, 306 edges, and 123 unique test
files. Its 140 information records are 139 unverified relationships and one
incomplete aggregate, with zero checked and zero missing because the checkout
is dirty. This is consumer ownership mapping evidence, not clean-revision
coverage. The map policy hash is
`8939f095c9eb5ef96363bb23ae072f3b479b609cb0c81b602757f37b23839940`.

The public catalog is unchanged at 62 selectors, 12 configured and 50
unconfigured. No new gate is ready to enable. The installed exact pin
`997e4641c25339dcf31a510c3122aa50f8309ef1` matches published Alphus v0.0.3;
v0.0.2 is prior. The external complaint ledger rechecked APL-KT-034 and
APL-KT-004; no new candidate was confirmed, and both remain provisional. No
upstream issue, pull request, or maintainer message was sent.

Receipts are under
`build/alphus-v0.0.3/findings-view-digest-route-full-resniff-20261205T143106Z/`,
the post-fix profile run under
`build/alphus-v0.0.3/findings-view-digest-route-followup-20261205T143344Z/`,
and the source/test refresh under
`build/alphus-v0.0.3/findings-view-digest-route-resniff-20261205T142924Z/`.

## 2026-12-05 14:57 UTC generation snapshot route re-sniff

All twelve configured v0.0.3 profiles were rerun after adding the
`generation_snapshot_models.py` source/test relationship. Runtime-types remains
at 39 errors, Python-style at 234, architecture-candidates at 53 warnings, and
complexity-candidates at 24 warnings with checkout Ruff 0.16.1. The
module-size profile remains at three initializer-structure advisories and has
no physical-size findings. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication are
clear. The previous 14:31 shared-helper finding is absent after its earlier
correction.

The catalog JSON is byte-identical to the prior scan: 62 selectors remain, 12
configured, with no new gate ready to enable. The source/test map now contains
139 owners, 307 edges, and 124 unique test files. Its 141 information records
are 140 unverified owner relationships plus one incomplete aggregate, with no
checked or missing relationships because the checkout is dirty. This does not
establish revision-verified coverage.

The first complexity attempt resolved Ruff 0.17.4 instead of the required
0.16.1 and is retained separately as an operational failure. The successful
rerun appears alongside it in
`build/alphus-v0.0.3/snapshot-manifest-route-resniff-20261205T1451Z/`. The
installed pin remains published Alphus v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is prior. The external
complaint ledger has no new confirmed candidate; no upstream issue, pull
request, or maintainer message was sent.

## 2026-12-05 15:02 UTC import preview route re-sniff

The current v0.0.3 run completed all twelve configured profiles with checkout
Ruff 0.16.1. Runtime-types remains at 39 errors, Python-style at 234,
architecture-candidates at 53 warnings, complexity-candidates at 24, and
module-size-candidates at three initializer-structure advisories. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication are clear. Non-coverage finding identities
match the previous full scan.

The source/test map now has 139 owners, 309 edges, and 126 unique test files
(policy SHA-256
`7f921b5b6c9d2707b23b6f5a8d6c1921421b8b84750b4752b5587360bda69ef9`). Its 141
information records are 140 unverified relationships and one incomplete
aggregate, with zero checked and zero missing because the checkout is dirty.
This is not revision-verified coverage. The public catalog is byte-identical at
62 selectors and 12 configured profiles; no new gate is ready to enable.

No new Alphus complaint candidate was identified. The receipt directory is
`build/alphus-v0.0.3/import-preview-route-resniff-20261205T1501Z/`.

## 2026-12-05 15:17 UTC model-population route and upstream gate review

`pyproject.toml`, installed metadata, and the development environment resolve
published Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is prior. Live refs still
show v0.0.3 as the newest version tag and `main` at
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. The consumer catalog remains
byte-identical at 62 selectors (12 configured, 50 unconfigured), and no new
published gate is ready to enable. `package-boundaries` is relevant to
repository imports but remains deferred until distribution roots, allowed
dependency edges, and dynamic-loading routes are explicit. Repeated numeric
limits remain deferred until their numerical domains and threshold roles are
defined.

The 15:17 full re-sniff completed all twelve configured profile plans and
runs with checkout Ruff 0.16.1. Runtime-types reports 39 errors,
Python-style 234 errors, architecture-candidates 53 warnings,
complexity-candidates 24 warnings, and module-size-candidates three
initializer-structure warnings with no physical-size findings. Pydantic
practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication report no findings. Python-style
count and rule/path/message signatures match the prior scan; the edited
`three_d_models.py` findings moved line positions. Architecture family
identities and the other non-coverage signatures are unchanged.

The source/test map now has 140 owners, 313 edges, and 129 unique test files
(configuration SHA-256
`5b61f9193eead8eac58c8ba08e972aea6dd9f15a27e17aa315d5cf70c7cd6f5c`). The
coverage report has 142 informational records: 141 unverified, zero checked,
zero missing, and one incomplete aggregate because the checkout is dirty.
These are not revision-verified coverage results.

The live repository also has an untagged `release/v0.1.0` branch at
`d25ded12d33a07858a34a784b9d9e73631dd249a`. An isolated install of that
candidate reports version 0.1.0 but its catalog has 60 selectors: it adds
none and removes `source-test-coverage` and `repeated-numeric-limits`. Its
CLI rejects the current consumer policy as invalid, and the candidate's
installability guide says a numbered release is not selected. Do not adopt
the branch or treat it as an available new gate. The public catalog still
does not expose language/library/category/claim/evidence-maturity morphology,
so APL-KT-034 remains provisional. APL-KT-004 remains provisional because
initializer-structure warnings are separate from physical line thresholds.
The external ledger adds APL-KT-035 as a provisional compatibility watch for
the untagged selector removals. No upstream issue, PR, or maintainer message
was sent.

The first full scan's shared-utility profile briefly failed while parsing
`ci_hosted_connector_return_offboard.py`; that file was being edited during
the scan. It parsed successfully afterward, the isolated profile retry passed
with zero findings, and the final full run had matching before/after hashes
for the file and `quality-gates.toml`. This was a transient checkout read, not
a confirmed Alphus defect.

Receipts are under
`build/alphus-v0.0.3/model-population-report-resniff-20261205T151747Z/`.

## 2026-12-05 16:16 UTC 3D export report and source/test route refresh

The consumer remains pinned to Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. All twelve profile plans and runs
completed with checkout Ruff 0.16.1 after adding `ThreeDReport`'s source,
command, and artifact evidence to the architecture contract and source/test
map. The map now has 140 owners, 315 source/test edges, and 131 unique test
files (SHA-256
`c7e7dcebc7b15c5d9fe07f471c43a9a7eff130feddfd17d578fafc21a985ddc6`).

The scan reports 39 runtime-type errors, 234 Python-style errors, 53
architecture warnings, 24 complexity warnings, three initializer-structure
warnings, and 142 source-test information records. Six profiles are clear.
The source-test records are 141 unverified owners and one incomplete aggregate
because the checkout is dirty; they do not establish revision-matched
coverage. No physical module-size finding appeared.

The public catalog hash remains
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee` with 62
selectors (12 configured, 50 unconfigured). No new gate is ready to enable;
`package-boundaries` remains deferred because it models distribution
boundaries, not internal capability routes. No new Alphus complaint candidate
was confirmed. APL-KT-037 remains provisional and unsubmitted. Full receipts
are under
`build/alphus-v0.0.3/three-d-export-route-resniff-20261205T1616Z/`.

## 2026-12-05 16:28 UTC portable test-command route re-sniff

The full v0.0.3 scan completed all twelve configured profile plans and runs
with checkout Ruff 0.16.1. Runtime-types reported 39 errors, Python-style
234, architecture 53 warnings, complexity 24, module-size three
initializer-structure advisories, and source-test coverage 142 information
records. Pydantic practices, input-contracts, test-quality, module-role
boundaries, CI workflows, and shared-utility duplication were clear. Totals
match the preceding scan. The architecture locations and family identities
remain stable; the selected-file denominator in those advisory messages is
1,142 rather than 1,141, and one existing complexity advisory changed from 32
to 34.

The source/test map remains at 140 owners, 315 edges, and 131 unique test files
(configuration SHA-256
`c7e7dcebc7b15c5d9fe07f471c43a9a7eff130feddfd17d578fafc21a985ddc6`). Its
coverage findings are 141 unverified relationships and one incomplete
aggregate because the checkout is dirty; they do not establish
revision-matched coverage. The catalog output is byte-identical to the prior
scan at SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`: 62
selectors, 12 configured and 50 unconfigured. No new gate is ready to enable.

`ProjectTestsReport.commands` now uses and freezes the shared command-evidence
inventory. This manually identified nested-mutability gap was not reported by
the clear Pydantic or input-contracts profiles. It adds evidence to provisional
APL-KT-036, a consumer-fit request rather than a confirmed Alphus defect.
APL-KT-037 remains provisional; no new complaint was confirmed, and no
upstream issue, pull request, or maintainer message was sent. Full receipts
are under
`build/alphus-v0.0.3/project-tests-route-resniff-20261205T162848Z/`.

## 2026-12-05 16:46 UTC product-policy map route re-sniff

After the product-model and source/test-map changes, the full v0.0.3 re-sniff
completed all twelve configured profile plans and runs with checkout Ruff
0.16.1. Counts remain 39 runtime-type errors, 234 Python-style errors, 53
architecture warnings, 24 complexity warnings, three initializer-structure
advisories, and zero physical module-size findings. Pydantic practices,
input-contracts, test-quality, module-role boundaries, CI workflows, and
shared-utility duplication are clear. Runtime-types and Python-style exited
nonzero because their existing findings reached configured thresholds; the
other profile commands completed without configuration or backend errors.

The source/test map now has 142 owners, 318 edges, and 133 unique test files
(configuration SHA-256
`eb3b3d33df54280009d6ff1bc7e728a592cbf3a4329c4a70a4dd49e697b20a76`). Its
144 coverage information records are 143 unverified relationships and one
incomplete aggregate because the checkout is dirty; they are not
revision-matched execution evidence. The catalog remains byte-identical at
SHA-256 `e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`
with 62 selectors, 12 configured and 50 unconfigured. No new gate is ready to
enable.

`ProductPolicyReport.open_items` and `Variant.board_variants` now freeze their
typed mapping indexes while preserving JSON object shapes and product/policy
semantics. These additional consumer examples leave APL-KT-036 provisional;
the clear Pydantic and input-contracts profiles do not claim general deep
immutability coverage. APL-KT-037 remains provisional, and no new Alphus
complaint was confirmed. No upstream issue, pull request, or maintainer
message was sent. Full receipts are under
`build/alphus-v0.0.3/product-map-route-resniff-20261205T164616Z/`.

## 2026-12-05 17:12 UTC foreign PCB command-evidence re-sniff

`pyproject.toml` and the installed development environment resolve Alphus
v0.0.3 at the published tag target
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 remains the prior tag.
The scan used Python 3.11.18 and the checkout's pinned Ruff 0.16.1, with all
twelve configured profile plans and runs returning JSON. Runtime-types reported
39 errors and Python-style 234 errors at their existing configured thresholds.
Architecture reported 53 warnings, complexity 24 warnings, and module-size
three initializer-structure advisories with no physical-size findings. The
other six profiles were clear.

The source/test map now has 144 owners, 325 edges, and 137 unique test files
(configuration SHA-256
`d302b8db672fe692078e577326368cc492f5f1d419a4fd20b6c89f24db9783b4`). Its 146
coverage information records are 145 unverified relationships and one
incomplete aggregate because this checkout is dirty; they are not
revision-matched execution evidence.
The canonical Python source manifest covered 3,218 files and remained stable
at SHA-256
`701e65236e727f3c277b028c8fa51de415eb4099d8adc12a0dea33d5ddc18321`.

The public catalog remains byte-identical at SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee` with 62
selectors (12 configured, 50 unconfigured). No new gate is ready to enable.
The clear Pydantic-practices and input-contracts profiles still do not report
the manually found `ForeignPcbReport.commands` mutability; the consumer now
freezes that evidence through the shared command inventory while preserving
the JSON object shape and schema hash. This adds evidence to provisional
APL-KT-036, not a confirmed Alphus defect. No new complaint was confirmed and
no upstream issue, pull request, or maintainer message was sent. Full receipts
are under
`build/alphus-v0.0.3/current-tree-resniff-20261205T171226Z/`.

## 2026-12-05 17:34 UTC project validation-contract route re-sniff

After freezing the PCB and schematic authored component/net indexes, the
v0.0.3 scan again completed all twelve configured profile plans and runs with
Python 3.11.18 and pinned Ruff 0.16.1. Runtime-types reported 39 errors,
Python-style 234 errors, architecture 53 warnings, complexity 24 warnings,
and module-size three initializer-structure advisories with zero physical-size
findings. The other six profiles were clear; runtime-types and Python-style
exited at their existing finding thresholds.

The source/test map remains at 144 owners, 325 edges, and 137 unique test
files. The unchanged configuration hash is
`d302b8db672fe692078e577326368cc492f5f1d419a4fd20b6c89f24db9783b4`. The
canonical Python source manifest covered 3,224 files, stayed stable during the
scan, and hashes to
`ea997e6b3def22f8b3c8f378f437bdfa4b0b8d6942eb1e5a11087a9790531a69`. Source
test coverage remains 145 unverified relationships and one incomplete
aggregate on the dirty checkout.

The public catalog is unchanged at 62 selectors with no additions or
removals. No new gate is ready to enable. Pydantic-practices and input-contracts
remain clear despite the route-level map immutability fix, adding evidence to
provisional APL-KT-036 without establishing an Alphus defect. No new complaint
candidate was confirmed and no upstream issue, pull request, or maintainer
message was sent. Full receipts are under
`build/alphus-v0.0.3/project-validation-contract-route-resniff-20261205T173428Z/`.

## 2026-12-05 17:51 UTC finding evidence route re-sniff

The installed v0.0.3 distribution resolves to pinned commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`. All twelve configured profile
plans and runs completed with Python 3.11.18 and Ruff 0.16.1. Runtime-types
reported 39 errors, Python-style 234 errors, architecture 53 warnings,
complexity 24 warnings, and module-size three initializer advisories with no
physical-size findings. Six profiles were clear.

The source/test map has 149 owners, 334 edges, and 140 unique test files.
Coverage contains 151 unverified relationships and one incomplete aggregate
on the dirty checkout. The 3,226-file Python source manifest hashes to
`0853d376f24d9426cc1ff40ae5e510809813217bda36574b3760fbbbefe9e0f5`; the
configuration hash is
`b08519ac63e9bd54de9c0af62003f552abe40f820db83b44ce3758ecd376337f`.

The catalog remains unchanged at 62 selectors, with 12 configured and 50
unconfigured. No new gate is ready to enable. Full receipts are under
`build/alphus-v0.0.3/finding-evidence-route-resniff-20261205T1751Z/`.

## 2026-12-05 18:50 UTC tag check and catalog re-scan

pyproject.toml and installed distribution metadata remain pinned to Alphus
v0.0.3 at 997e4641c25339dcf31a510c3122aa50f8309ef1; the v0.0.2 tag is
prior. The 18:37 corrected full scan is the latest stable profile baseline.
The fresh 18:50 catalog output is byte-identical to that scan at SHA-256
e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee: 62
selectors, 12 configured and 50 unconfigured, with no new selector and no new
gate ready to enable.

All twelve profile plans and runs emitted JSON in the 18:50 pass, using Python
3.11.18 and checkout Ruff 0.16.1. The profile outputs observed 39 runtime-type
errors, 235 Python-style errors, 53 architecture warnings, 24 complexity
warnings, three initializer-structure advisories, and 152 source-test
information records. The source manifest changed during this pass: the
grounding model and two electrical-return tests changed while profiles were
running, and the Git status hash changed. Treat these profile counts as
provisional and do not compare them with the stable 18:37 baseline. The source
test map configuration is 149 owners, 335 edges, and 141 test files; coverage
output is not revision-matched evidence in this dirty checkout.

The 18:50 receipt, including before/after source manifests, is under
build/alphus-v0.0.3/user-tag-check-stable-resniff-20261205T185039Z/. The 18:45
pass lacked a pre-scan content manifest and is also retained as provisional
evidence under
build/alphus-v0.0.3/user-tag-check-resniff-20261205T184538Z/.

## 2026-12-05 19:09 UTC targeted Pydantic-practices follow-up

After adding schema-2 verification-timeline route checks, the pinned Alphus
v0.0.3 Pydantic-practices plan and run both completed with exit code 0 and no
findings. Python 3.11.18 was used. The 3,228-file source manifest was stable
before and after the run at SHA-256
8298a97ca25cd84478ebec269214da2f0e5c9a1c5d9084ca4e1bc005384cc5fe. This is a
single-profile follow-up, not a replacement for a stable full-profile scan.
The earlier 18:50 catalog remains unchanged at 62 selectors; no new gate is
ready to enable.

Receipts are under
build/alphus-v0.0.3/verification-timeline-pydantic-followup-20261205T1909Z/.

## 2026-12-05 19:22 UTC requested tag and gate re-scan

The project pin and installed development distribution resolve to published
Alphus v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`. The remote
version tags still end at v0.0.3; `main` remains
`96a3b776d3fbb1d43e97488db86c7ad9b560723e`. A fresh catalog query is unchanged
at 62 selectors: 12 configured, 50 unconfigured, and no newly available gate
to enable.

All twelve configured profile plans and runs completed with Python 3.11.18 and
the pinned Ruff 0.16.1 backend. The all-file source/test manifest covered
4,295 paths but changed during the sweep: two grounding-return services and
three return-path test files changed. Three additional return-path test files
changed afterward, and the verification-history model/test changed after this
receipt. The manifest changed from
`a4b85460fe151baeb9b179f4f89309637ff4cab64a58f6ec63e5124f5d1d192a` to
`6b426ec71958fe622aa1dd5f982a8a5aaeb1f061cfc72332f29539820e579c74`. Treat
the profile totals as provisional, especially the 152
source-test information records; this was not clean-revision coverage
evidence.
The run observed 39 runtime-type errors, 237 Python-style errors, 53
architecture warnings, 24 complexity warnings, three initializer advisories,
one input-contract warning, and 152 source-test information records. The
Pydantic-practices, test-quality, module-role-boundaries, CI-workflows, and
shared-utility-duplication profiles were clear; input-contracts had one
candidate warning. Full receipts and both manifests are under
`build/alphus-v0.0.3/user-requested-architecture-resniff-20261205T1922Z/`.

## 2026-12-05 19:34 UTC targeted Pydantic-practices re-check

After the schema-5 verification-history source-inventory validator was added,
the targeted Pydantic-practices plan and run completed with zero findings.
This is a single-profile follow-up, not a stable full-profile baseline. The
receipt is under
`build/alphus-v0.0.3/verification-history-source-inventory-followup-20261205T1934Z/`.

The new `grounding_return_pin_coverage.py:160` finding says the private helper's
`set[str]` parameter is only read and fits `AbstractSet[str]`. Source inspection
confirms membership-only use, so this is a project-side annotation improvement
in active grounding-return work, not an Alphus complaint. No new upstream
complaint ID was added. The re-scan also refreshed provisional APL-KT-033:
the public catalog has no mapping/opaque/dictionary selector, and neither the
Python-style nor input-contracts findings name that concern. The separate
out-of-repository complaint ledger remains the home for upstream feedback
candidates; no issue, pull request, or maintainer message was sent.

## 2026-12-05 20:12 UTC — pinned-tag, complaint, and gate re-sniff

The development dependency and installed Alphus package resolve to the published
v0.0.3 tag at `997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the prior
tag. Live refs also show v0.0.1 at `7154bda0a523f705cb50f6b07778593f199dc058`,
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at the pinned
commit, and `main` at `96a3b776d3fbb1d43e97488db86c7ad9b560723e`.

A fresh public-catalog query is unchanged at 62 selectors (12 configured, 50
unconfigured; SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`). No new
release-backed selector is available or ready to enable. `package-boundaries`
remains deferred while this is one distribution, and `repeated-numeric-limits`
remains deferred until numerical domains and threshold roles have explicit
ownership. The unpublished `test-layout` candidate is absent from the live
catalog and remains disabled based on its prior mismatch with behavior-organized
tests.

All twelve configured profile plans and runs emitted JSON on the stable
4,300-path source manifest (SHA-256
`e4fc9a9fc9360db10184f6d6f07e257e1cda9b56c8aac919ab96b6ca26137407`); the Git
status was also unchanged during the sweep. Results: runtime-types 39 errors,
Python-style 236 errors, architecture-candidates 53 warnings,
complexity-candidates 24 warnings, module-size-candidates three initializer
advisories, and source-test-coverage 152 informational records.
Pydantic-practices, input-contracts, test-quality, module-role-boundaries,
ci-workflows, and shared-utility-duplication returned no findings. There were
no physical module-size findings at the configured 1,500-line warning and
2,000-line hard thresholds. The architecture candidates remain evidence for
review, not God-file findings or split instructions.

The source/test map declares 149 owners, 335 edges, and 141 unique test files.
Coverage reported 151 unverified relationships, zero verified, zero missing,
and one incomplete aggregate because the checkout is dirty. This is not
revision-matched coverage evidence. Full CI and exact native KiCad were not run.

The return-pin helper now declares its read-only `return_components` input as
`AbstractSet[str]`. The style count fell by one (237 to 236) and the
input-contract warning cleared. This is a KiCad consumer annotation fix, not
an Alphus complaint. The current input-contracts profile is clear.

No new complaint ID was confirmed. Existing pain points remain in the separate
feedback ledger: APL-KT-006 (test-layout fit; no candidate-specific run in this
snapshot), APL-KT-016 (clearer `default` versus `default_factory` decision
guidance), APL-KT-033 (opaque dictionary contract coverage remains provisional),
and APL-KT-034 (catalog morphology remains provisional). For APL-KT-033, the
public selectors contain no mapping/opaque/dict rule; the only current
Python-style text hit is a filename, `findings_view_mapping.py`, on a
`mutable module constants` finding. No mapping-contract finding was produced.
No issue, pull request, or maintainer message was sent upstream.

Receipts are under
`build/alphus-v0.0.3/user-steered-tag-complaint-resniff-20261205T201227Z/` in
KiCad-Tooling and `evidence/20261205T2012Z-user-steered-tag-complaint-resniff/`
in the separate Alphus feedback bundle.

## 2026-12-05 20:49 UTC — complete v0.0.3 profile re-sniff

The development dependency and installed package remain at the published
v0.0.3 commit `997e4641c25339dcf31a510c3122aa50f8309ef1`. The public catalog
matches the existing SHA-256
`e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`: 62
selectors, 12 configured and 50 unconfigured. No new gate is available to
enable.

All twelve configured profiles were rerun with the checkout's documented
`.venv/bin`-first PATH and pinned Ruff 0.16.1. The inventory from
`checkout_input_hashes` stayed at 4,527 paths with SHA-256
`fe1177145f1fbc42327e7d132f3b164a2fccbfe3fc564e898f9b48bba51f39ce` before
and after the scan. The earlier attempt without this PATH was discarded: its
complexity step picked up Ruff 0.17.4 and its test-quality step ran during a
source change.

Results: runtime-types 39 errors; Python-style 236 errors;
architecture-candidates 53 warnings; complexity-candidates 24 warnings;
module-size-candidates three initializer advisories; source-test-coverage 152
informational records. Pydantic-practices, input-contracts, test-quality,
module-role-boundaries, CI-workflows, and shared-utility-duplication reported
zero findings. Relative to the 20:12 profile results, counts and normalized
finding identities match; eight Python-style locations and one complexity
location moved by line number. Architecture candidates retain the same 53
families.

The source-test profile remains informational evidence from a dirty checkout;
it does not establish revision-matched coverage. Full CI and exact native
KiCad were not run. Corrected profile receipts and the catalog are under
`build/alphus-v0.0.3/readiness-page-binding-corrected-resniff-20261205T2049Z/`.

## 2026-12-05 21:12 UTC — stable profile and gate re-sniff

The checkout dependency and installed package are still Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the published v0.0.2 tag remains
the earlier `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured
profile plans and runs completed. The `checkout_input_hashes` inventory stayed
at 4,537 paths with SHA-256
`3bf0433ac6fc60221ada0641cacfac416193d955de4d041a32f4df562d970e04` before
and after the scan.

The public catalog JSON is structurally identical to the 20:49 receipt: 62
selectors, 12 configured and 50 unconfigured. No new selector or gate is
available to enable. Results match the prior stable profile counts: runtime
types 39 errors; Python style 236 errors; architecture candidates 53 warnings;
complexity candidates 24 warnings; module-size candidates three initializer
advisories; and source-test coverage 152 informational records. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication reported no findings.

The source-test records remain informational because the checkout contains
uncommitted and untracked inputs; they do not establish revision-matched
coverage. Full CI and exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.3/active-release-history-resniff-20261205T2112Z/`.

## 2026-12-05 21:25 UTC — post-timeline-change full re-sniff

All twelve configured profile plans and runs completed with Alphus v0.0.3,
Python 3.11, and checkout Ruff 0.16.1. The `checkout_input_hashes` inventory
stayed at 4,541 paths with SHA-256
`6bb49fc4ca3650b4b337086b6c9f81b6567c665cf827e47d913b4f798f76414f` before
and after the scan.

The public catalog JSON remains identical: 62 selectors, 12 configured and 50
unconfigured. No new gate is available to enable. All profile counts and
normalized finding identities match the 21:12 scan: runtime types 39 errors;
Python style 236 errors; architecture candidates 53 warnings; complexity
candidates 24 warnings; module-size candidates three initializer advisories;
and source-test coverage 152 informational records. The Pydantic, input,
test-quality, module-role, CI-workflow, and shared-utility profiles remain
clear.

Source-test results remain informational for this dirty checkout and do not
establish revision-matched coverage. Full CI and exact native KiCad were not
run. Receipts are under
`build/alphus-v0.0.3/timeline-artifact-availability-resniff-20261205T2124Z/`.

## 2026-12-05 21:39 UTC — readiness-manifest state re-sniff

All twelve configured profile plans and runs completed on Alphus v0.0.3 with
Python 3.11.18 and Ruff 0.16.1. The `checkout_input_hashes` inventory stayed at
4,550 paths with SHA-256
`44a95245d509bb0d5a2767beb9b506d70763981f2160b449a6f4beea9ee5925b` before
and after the scan.

The public selector catalog remains identical: 62 selectors, 12 configured
and 50 unconfigured. No new gate is available to enable. Profile counts match
the 21:25 scan, and normalized finding identities have zero additions or
removals: runtime types 39 errors; Python style 236 errors; architecture
candidates 53 warnings; complexity candidates 24 warnings; module-size
candidates three initializer advisories; and source-test coverage 152
informational records. The Pydantic, input, test-quality, module-role, CI, and
shared-utility profiles remain clear.

Coverage remains informational for the dirty checkout and is not
revision-matched. Full CI and exact native KiCad were not run. Receipts are
under
`build/alphus-v0.0.3/readiness-manifest-state-resniff-20261205T2137Z/`.

## 2026-12-05 21:45 UTC — source-scope full re-sniff

All twelve configured profile plans and runs completed on Alphus v0.0.3,
Python 3.11.18, and Ruff 0.16.1. The `checkout_input_hashes` inventory stayed
at 4,563 paths with SHA-256
`826744db83c1784a0f76783a267ee6e02a087935b6b02bb25fa948b1e7e7ffc6` before
and after the scan.

The selector catalog is unchanged at 62 selectors, 12 configured and 50
unconfigured. No new gate is available to enable. Counts and normalized finding
identities match the 21:39 scan, with zero additions and removals: runtime types
39 errors; Python style 236 errors; architecture candidates 53 warnings;
complexity candidates 24 warnings; module-size candidates three initializer
advisories; source-test coverage 152 informational records. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear.

Coverage remains informational for the dirty checkout and is not
revision-matched. Full CI and exact native KiCad were not run. Receipts are
under
`build/alphus-v0.0.3/readiness-source-scope-resniff-20261205T2143Z/`.

## 2026-12-05 22:25 UTC — v0.0.3 re-sniff and main-only gate review

The project development environment is pinned to the published v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Its installed Alphus reports
0.0.3; a separate system Python reports 0.0.2 and was not used for this
project scan. All twelve configured profiles completed with no command
failures, and the 4,421-path input inventory was stable before and after the
scan. The public v0.0.3 catalog remains at 62 selectors, 12 configured and 50
unconfigured. Finding counts match the preceding scan: runtime types 39,
Python style 236, architecture candidates 53, complexity candidates 24,
initializer advisories 3, and source-test coverage records 152. No new
release-backed gate is available to enable.

The live upstream `main` catalog has 63 selectors and adds only
`environment-boundary`; v0.0.1 through v0.0.3 remain the published tags, so
this selector is untagged and was not added to the project pin or policy. Its
bounded grammar requires a single supported Python module, a top-level
function, literal child argv, and direct subprocess calls. Current local and
hosted CI routes use the `stage` and `HostedLog.run` command adapters and
construct commands dynamically, so the gate cannot currently assess those
routes as declared. Retain it as a candidate for a future focused contract,
not as a useful gate for the present architecture.

No new reproducible Alphus defect or complaint was established by this run.
Project findings remain consumer work, and the initial wrong-PATH scan remains
an invocation error. Keep both out of upstream complaint backflow. Full CI and
exact native KiCad were not run. Receipt:
`build/alphus-v0.0.3/readiness-issue-code-routing-resniff-20261205T2224Z/`.

## 2026-12-05 22:50 UTC — cache-exclusion and legacy-check rendering re-sniff

The project remains pinned to published Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the v0.0.2 reading came from
system Python, not the project `.venv`. All twelve configured plans and runs
completed with empty command stderr. The pinned catalog has 62 selectors.
Rollup counts and structured finding identities match the preceding run:
runtime types 39 errors, Python style 236 errors, architecture candidates 53
warnings, complexity 24 warnings, module-size 3 warnings, and source-test
coverage 153 informational records. The source-test records remain
informational for this dirty checkout.

The live version tags still end at v0.0.3. Current `main` at
`8bda9a81358b8e05faf5f51b204c22fd74905bf5` has 63 selectors and adds only the
untagged `environment-boundary` candidate. Its literal direct-call grammar
does not match the local `stage` or hosted `HostedLog.run` routes, which
assemble commands through adapters. The untagged `release/v0.1.0` branch at
`d25ded12d33a07858a34a784b9d9e73631dd249a` has 60 selectors and omits two
selectors from the pin. Neither is a release-backed reason to change the pin
or enable another gate. No new verified Alphus complaint was established;
the existing source-family output concern remains a consumer-fit review item.

The stable scan inventory was 4,418 paths with SHA-256
`50e94c6ee84a1c2f606c470b51a9298fccae4e4a4f38d864b4993766b9b8892e`; the
repository inventory now treats ignored `.rumdl_cache` files as ephemeral.
Full CI and exact native KiCad were not run. Receipt:
`build/alphus-v0.0.3/checkout-cache-exclusion-resniff-20261205T2248Z/`.

## 2026-12-05 23:08 UTC — current-tree re-sniff and live-head gate review

The project dependency and installed package remain pinned to the published
Alphus v0.0.3 commit `997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is
the previous tag. All twelve configured profile plans and runs completed on a
stable 4,419-path input inventory with SHA-256
`f7c92845f84645f6a447d5cdb0bba78434942178f3078bab04e73f28dfe0eda3`. Counts
and normalized finding identities match the prior scan: runtime types 39
errors, Python style 236 errors, architecture candidates 53 warnings,
complexity candidates 24 warnings, module-size 3 warnings, and source-test
coverage 153 informational records. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
remain clear. Coverage is informational and not revision-matched on this dirty
checkout. Full CI and exact native KiCad were not run.

The published v0.0.3 catalog is unchanged at 62 selectors (SHA-256
`650ae3bc2d8737a80eac9926143c0498525aca375486776c24c4989627e8dad0`). Live
tags still stop at v0.0.3. Current untagged `main` is
`9b838b3660f8312f51c8f885decfb23591357403`; its 63-selector catalog still
adds only the untagged `environment-boundary` selector. Compared with the
previous `main` catalog, it adds no selector, but changes the Pydantic
selector's summary and implementation. The merged Pydantic advisory can report
`erased-domain-output` for explicitly selected function/model return
contracts. A trial of the current `main` Pydantic profile against this checkout
using the existing policy returned zero findings; the feature requires exact
`domain_return_contracts` declarations. This is an opt-in candidate in
unreleased `main`, not a gate available to the v0.0.3 pin.

That advisory covers selected Pydantic model-return boundaries whose declared
output has been erased to `Any`, `object`, `BaseModel`, JSON aliases, or generic
containers holding those types. It does not audit arbitrary dictionaries,
does not flag typed mappings such as `dict[str, int]`, and does not infer
contracts. It narrows but does not resolve APL-KT-033. The current catalog
still exposes no general opaque-dictionary selector, and APL-KT-016's
default-versus-`default_factory` guidance is unchanged. APL-KT-006,
APL-KT-016, APL-KT-033, and APL-KT-034 remain the existing feedback candidates;
no new complaint ID was confirmed. No upstream issue, pull request, or message
was sent.

The fresh receipt, including pinned plans/runs, pinned catalog, current-main
catalog, refs, and the targeted current-main Pydantic trial, is under
`build/alphus-v0.0.3/user-requested-route-resniff-20261205T230833Z/`.

## 2026-12-05 23:35 UTC — post-timeline-route stable re-sniff

After the timeline readiness route change, all twelve pinned profile plans and
runs completed with empty stderr on a stable 4,420-path inventory. The hash
was `f52e255c93cfc67996744af3d884a2e34bacc31ebb1ac3d14351c54909f509a6`
before and after. Catalog selectors remain 62. Severity counts are unchanged:
runtime types 39 errors, Python style 236 errors, architecture candidates 53
warnings, complexity candidates 24 warnings, module-size candidates 3
warnings, and source-test coverage 153 informational records. Pydantic,
input-contract, test-quality, module-role, CI-workflow, and shared-utility
profiles remain clear. The coverage records comprise 152 unverified
relationships and one incomplete aggregate; they are not revision-matched on
this dirty checkout.

The previous severity and path/rule groups remain. Runtime-type and
Python-style diagnostic locations moved without changing normalized findings.
The architecture profile kept the same 53 rule/path candidates; one family
message reflects a changed shared parser-byte budget. The complexity profile
kept 24 warning paths; `electrical_runner._analyze` changed from 51 to 53 in
the current dirty checkout. That file is outside this timeline route and was
left untouched. This is a KiCad review candidate, not an Alphus complaint.

Live refs remained stable during the sweep. Published v0.0.3 remains the
latest tag; no released selector became available to enable. The untagged main
catalog remains at 63 selectors with only `environment-boundary` beyond the
pin; its exact-contract `erased-domain-output` Pydantic advisory remains
unreleased and inactive under the current policy. APL-KT-006, APL-KT-016,
APL-KT-033, and APL-KT-034 remain in the separate feedback ledger. No new
complaint ID was confirmed and no upstream issue, pull request, or message was
sent. The initial 23:30 sweep had a changing inventory and is superseded by the
stable rerun; neither full CI nor exact native KiCad was run.

Receipt:
`build/alphus-v0.0.3/timeline-legacy-availability-stable-resniff-20261205T233532Z/`.

## 2026-12-05 23:46 UTC — live-ref and candidate-gate confirmation

The live tag refs still end at v0.0.3
(`997e4641c25339dcf31a510c3122aa50f8309ef1`); v0.0.2 remains the preceding
tag. Remote `main` is still
`9b838b3660f8312f51c8f885decfb23591357403`, the same head reviewed by the
stable scan above. Its catalog has 63 selectors versus 62 in the pin: the
only additional selector is the untagged `environment-boundary`. The existing
`pydantic-practices` selector changes its summary and adds exact-contract
domain-return checks, but no selector is added. The stable twelve-profile
scan from 23:36 remains the latest scan of this unchanged KiCad input.

No new released gate is available to enable. The current-main Pydantic
advisory requires an explicit function/model return contract and does not
cover arbitrary dictionaries. Existing services retain typed domain maps;
raw `JsonValue` is confined to external JSON decoding and presentation
serialization. No new Alphus complaint was confirmed, and the separate
feedback ledger remains the home for complaint candidates.

## 2026-12-06 00:32 UTC — hosted-governance route re-sniff

The project dependency and active venv remain pinned to published Alphus
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the preceding
tag. Live tags still end at v0.0.3. Current `main` is
`a09c640750a8ddca94e013ec85683b55c8a8baa2`. The pinned catalog has 62
selectors; current-main source has 63, with only the untagged
`environment-boundary` selector absent from the pin. No newly released gate is
available to enable.

The current main merge adds a shared stub-package CI action and its
verification helpers, not a selector. It builds and installs package
artifacts, then exercises consumer typing and runtime checks. This checkout
ships inline types through `kicad_tooling/py.typed` and contains no first-party
`.pyi` declarations. Treat that action as a future artifact-consumer review
candidate after a release; it is not a gate available under the current pin.

All twelve configured profile plans and runs completed with empty stderr on a
detached snapshot of the dirty source tree. The 3,246-file Python inventory
was stable before and after the scan at SHA-256
`394275834038c8d19983909d5af3acd3ad9ae52e7025bd88896803616b263431a`; the
quality-gates and pyproject hashes are captured in the run manifest. Results
are 41 runtime-type errors, 236 Python-style errors, 53 architecture warnings,
24 complexity warnings, three module-size advisories, and 156 informational
source-test records. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication are
clear. The source-test records comprise 155 unverified relationships and one
incomplete aggregate on the dirty snapshot; they do not prove clean-revision
coverage.

Two runtime-type findings were added in
`native_project_validation.py:265` and `:421`, where the correctly typed
`ValidationContract` union is imported from its owning module. Package Pyright
reports zero diagnostics, and the installed v0.0.3 runtime-types analyzer does
not follow this imported union. This is a recurrence of APL-KT-030 and the
generic diagnostic-context pain point APL-KT-025, not a new complaint ID. The
runtime-types findings still omit structured `path` and `line` values, as
tracked historically under APL-KT-002. A new Python-style finding on the
optional bounded HTTP status field was removed by expressing the constraint
through `Annotated` while keeping the default `None`; the final profile remains
at the prior 236 findings.

The existing feedback candidates APL-KT-006, APL-KT-016, APL-KT-033, and
APL-KT-034 remain separate from this repository. No issue, pull request, or
maintainer message was sent. Stable profile, catalog, and source receipts are
under
`build/alphus-v0.0.3/hosted-governance-observation-snapshot-resniff-20261206T0032Z/`.

## 2026-12-06 01:35 UTC — v0.0.3 current-tree re-sniff and live gate review

The development dependency and installed Alphus distribution resolve to the
published v0.0.3 tag at `997e4641c25339dcf31a510c3122aa50f8309ef1`. Live tags
still end at v0.0.3. Current upstream `main` is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, which is unreleased. The v0.0.3
catalog has 62 selectors; current `main` has 65, adding
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
The existing `pydantic-practices` selector also changed. No new release-backed
gate is available to enable.

All twelve configured profile plans and runs completed with empty stderr on a
stable 3,252-file Python inventory, SHA-256
`0a52c1060ac471775935c8f55cef4dff10f8df7781b58bd45c3d2df9c667a367`. Results
are 42 runtime-type errors, 236 Python-style errors, 53 architecture warnings,
24 complexity warnings, three module-size advisories, and 156 informational
source-test records. The other six profiles report zero findings. The
source-test records comprise 155 unverified relationships and one incomplete
aggregate because this checkout is dirty; they do not establish
revision-matched coverage.

The three module-size-profile warnings are `initializer-contains-definition`
advisories in `kicad_tooling/__init__.py` and
`kicad_tooling/markdown_check/__init__.py`; they do not report oversized
modules or recommend line-count splits.

An advisory current-main trial of `argparse-precedence` returned 60
informational `unassessed` records and zero precedence-risk findings.
`environment-boundary` requires explicit source and child-command contracts
that are not yet defined by the current route map. The three new selectors are
unreleased, so no policy was changed to enable them. Full CI and exact native
KiCad were not run.

Receipts:
`build/alphus-v0.0.3/user-requested-current-tree-resniff-20261206T013403Z/`
and `build/alphus-v0.0.3/user-requested-gate-and-complaint-check-20261206T013430Z/`.

## 2026-12-06 01:58 UTC — user-requested pin, complaint, and gate follow-up

The installed dependency remains pinned to published Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the preceding tag.
Remote tags and current `main` were rechecked. The main ref is unchanged at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`; its 65-selector catalog still has
the three unreleased selectors listed above and the changed Pydantic selector.
No released gate is newly available.

All twelve pinned profile plans and runs completed again. The corrected
complexity run used the checkout's Ruff 0.16.1 from `.venv/bin`; the initial
shell lookup had selected Homebrew Ruff 0.17.4 and was discarded as an
environment mismatch. Results match the preceding pinned scan: 42 runtime
type errors, 236 Python-style errors, 53 architecture warnings, 24 complexity
warnings, three initializer-structure advisories, and 156 source-test
information records. Six profiles remain clear. The source-test aggregate
reports zero checked relationships, 155 unverified relationships, and one
incomplete aggregate; it is not revision-matched coverage evidence.

The main-only gate review remains unchanged: the `argparse-precedence` trial
returned 60 informational unassessed records and no risk findings;
`environment-boundary` needs exact source/function/child-command contracts
not declared by the route map; `euler-rotation-matrix` targets an exact ZYX
formula not found in the current tooling sources. The changed Pydantic review
only gains value for consumer-declared exact model-return contracts; none of
the reviewed transport or JSON boundaries matches that contract. The current
policy was left unchanged. No code or module-size policy changed.

Receipt: `build/alphus-v0.0.3/user-steered-tag-check-resniff-20261206T015825Z/`.

## 2026-12-06 02:28 UTC — no-connect source/test route follow-up

The v0.0.3 development pin and installed metadata remain aligned; the live
version tags still end at v0.0.3. This follow-up ran the source-test profile
after adding the schematic no-connect evidence route to `quality-gates.toml`.
The map now has 163 unique source owners, 368 edges, and 149 test files. The
profile plan resolves and the run exits zero with 166 informational records:
165 unverified relationships and one incomplete aggregate, with zero checked
and zero missing. This shared checkout has modified and untracked route files,
so the result does not establish revision-matched coverage. The aggregate says
the artifact is current while also reporting zero verified relationships; the
relationship evidence remains provisional.

The focused connector/no-connect selection passed 20 tests, and the schematic
hierarchy selection passed 12. These runs verify behavior in the working tree;
they do not replace the profile's revision-matched evidence requirement. This
route review established no new Alphus complaint and no release-backed gate to
enable. Complaint tracking remains in the separate external feedback ledger.
Full CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/no-connect-source-test-route-20261206T0228Z/`.

## 2026-12-06 03:14 UTC — full profile re-sniff, pin confirmation, and gate check

The development dependency and installed distribution remain pinned to the
published Alphus v0.0.3 tag at commit
997e4641c25339dcf31a510c3122aa50f8309ef1. The live tag list remains v0.0.1
through v0.0.3; v0.0.2 is the preceding release. No pin change was needed.
The upstream main ref remains 8dd8d8e5285b538f6bfdaf8b824c341fd2513924, the
same head reviewed in the previous gate comparison. The pinned selector catalog
has 62 selectors; the unchanged main catalog has 65, including the same three
unreleased additions. No new release-backed gate is available to enable.

All twelve configured profile plans and runs completed against HEAD
b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94. The 3,257-file Python inventory
was stable before and after the scan at SHA-256
da3caec88cb85517581767b0c2a9ac386067463a1547f06ce4e6afb81acefdde. The
worktree remains dirty, so source/test freshness is not revision-matched.
Results are 42 runtime-type errors, 236 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three initializer-structure advisories, and
166 informational source-test records. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
duplication are clear. The source-test aggregate reports zero checked
relationships, 165 unverified, zero missing, and one incomplete aggregate.
These records are not test coverage evidence.

The first complexity invocation selected Homebrew Ruff 0.17.4 from PATH and
failed its configured backend-version check. That output is retained in the
receipt as the rejected environment selection. The accepted rerun put the
checkout's pinned Ruff 0.16.1 first on PATH and returned the expected 24
advisory findings. Runtime-type, Python-style, and complexity path/message
signatures match the preceding full scan; the architecture family set and
module-size advisory count are unchanged. The three module-size advisories
remain initializer-structure findings, not oversized-module findings, and do
not justify line-count splits.

The source/test relationship map remains at 163 owners, 368 edges, and 149
unique test files. The no-connect route has already been qualified separately
on its clean isolated snapshot; this dirty-checkout scan does not extend that
evidence. The pinned catalog review also revisited the existing package-boundaries
selector because of the architecture backlog. It is not a new gate and remains
unconfigured. A direct run was refused because this consumer has no
checks.package_boundaries policy. A meaningful trial needs authored distribution
metadata patterns, the source directory, allowed dependency edges, and dynamic
loading rules; no policy was guessed or added.

The external Alphus feedback ledger was checked alongside this resniff; no new
consumer complaint was confirmed, so no new complaint bundle was emitted. Its
existing candidates remain tracked outside this repository. No policy or source
changes were made for this gate review. Full CI and exact native KiCad were not
run.

Receipt: build/alphus-v0.0.3/user-requested-resniff-20261206T0258Z/.

## 2026-12-06 03:28 UTC — source/test map: remaining model owners

Extended the source/test map with seven owner modules imported by
`tests/test_remaining_model_owners_architecture.py`; service modules inspected
only as AST remain outside runtime-coverage relationships. The map now has 170
owners, 375 edges, and 150 unique tests (quality-gates.toml SHA-256
8e71886c983d40ff15840763b8c8881b2d87fd3ab7300185234a9823f4054e32).

The focused architecture suite passed 5 tests, and the coverage run observed
all seven mapped modules. The targeted Alphus source-test plan resolves; its
run exits zero with 173 informational records, comprising 172 unverified
relationships and one incomplete aggregate, with zero checked and zero missing
on the dirty worktree. The scan does not provide revision-bound coverage for
the changed map. The earlier clean snapshot still qualifies only its former
163-owner/368-edge map. The source-test profile remains informational pending a
clean revision-matched run. No new released gate or complaint was identified.

Receipt: `build/alphus-v0.0.3/model-owner-test-route-20261206T0325Z/`.

## 2026-12-06 03:31 UTC — full profile re-sniff after map update

All twelve configured profile plans and runs completed against the expanded
source/test map on HEAD b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94. The
3,257-file Python inventory remained stable at SHA-256
0fffcdbe3a17a4243432318930b294631628d6af63f86ca35336fd835d472566. The
quality-gates.toml hash is
8e71886c983d40ff15840763b8c8881b2d87fd3ab7300185234a9823f4054e32. Results
are 42 runtime-type errors, 236 Python-style errors, 53 architecture warnings,
24 complexity warnings, three initializer-structure advisories, and 173
source-test information records. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
are clear. Runtime-types and Python-style exit nonzero on their findings; the
other ten runs exit zero. All plan and run stderr files are empty.

The source-test aggregate reports zero checked relationships, 172 unverified,
zero missing, and one incomplete aggregate. The shared tree is dirty, so this
is not revision-matched coverage evidence. The new owner-map suite has a
separate focused five-test and seven-module coverage receipt; those results do
not substitute for a clean source-test snapshot. The pinned Ruff 0.16.1
backend was selected for complexity. No new released gate or consumer complaint
was confirmed. Full CI and exact native KiCad were not run.

Receipt: build/alphus-v0.0.3/post-model-owner-route-resniff-20261206T0328Z/.

## 2026-12-06 04:05 UTC — verify Alphus pin, clean route evidence, and gate fit

The development extra already pins Alphus commit
997e4641c25339dcf31a510c3122aa50f8309ef1, which is v0.0.3; the installed
distribution also reports 0.0.3. Remote tags stop at v0.0.3, so v0.0.2 is
the previous tag. The live `main` ref remains
8dd8d8e5285b538f6bfdaf8b824c341fd2513924. The pinned catalog has 62 selectors;
the unchanged live `main` catalog has 65, including three unreleased additions
and a changed Pydantic selector. No new release-backed selector is ready to
enable.

The existing `package-boundaries` selector was trialed with a temporary
consumer policy. It reported opaque dynamic imports in
`kicad_tooling/__main__.py`, `tests/hashseed_probe.py`, and
`tests/test_design_lint_catalog_fixtures.py`. This repository is one Python
distribution, and that gate does not express the intra-package capability
layers at issue here. It remains unconfigured; this was a scope-fit review, not
a confirmed Alphus defect.

A clean synthetic snapshot at revision
fe13e6abdbe3ffef72e29f95ca12aa146bbc88ed ran all 150 mapped test files with
`junit_family=xunit1`: 1,131 passed, 9 skipped, and 393 subtests passed. The
first receipt used xUnit2, which omitted the file attribute required by the
consumer evidence writer and yielded zero selected tests; that receipt was not
used. The corrected receipt is complete and revision-matched. The source-test
profile reports 287 checked edges, 88 unverified, zero missing, and one
incomplete aggregate. Of the seven recently added model-owner edges, one is
checked and six have no per-test execution context; keep those six
unverified until they have an honest runtime evidence route. Passing tests do
not establish assertion quality.

No new Alphus complaint was confirmed. Existing consumer pain points remain in
the separate external feedback ledger; no complaint ID was added. Full CI and
exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/model-owner-test-route-clean-snapshot-fe13e6ab/`.

## 2026-12-06 04:33 UTC — fresh profile scan and runtime-map correction

The development pin remains Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is previous. The remote
latest tag and upstream `main` ref are unchanged from the previous review. The
pinned catalog remains at 62 selectors versus 65 on the unreleased `main`; its
three added selectors are still not release-backed or ready for this consumer.
No gate was enabled.

All twelve configured profiles were run against dirty KiCad HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`, with the project's Ruff 0.16.1
backend first on `PATH`. Results: 42 runtime-type errors, 237 Python-style
errors before correction, 53 architecture warnings, 24 complexity warnings,
three initializer advisories, and one input-contract warning. A targeted
`dict`-to-`Mapping` correction in `pcb_reference_planes.py` cleared the input
warning and returned Python-style to 236. Pyright reported zero diagnostics for
that file. Pydantic practices, input contracts after the fix, test quality,
module-role boundaries, CI workflows, and shared-utility duplication are
clear. All twelve profile stderr outputs are empty; runtime-types and
python-style exit nonzero on their configured findings. `pcb_coverage_report_lines`
now measures complexity 70 versus 68 in the prior scan; its profile remains at
24 warnings.

The runtime map is 169 owners, 361 edges, and 148 test files. Two static-only
architecture suites and 14 AST/type-inspection edges were removed from that
map, while the test suites themselves remain. The clean synthetic revision
`774acc15cbd9c81cd9c235b0f0244a6ed4ccbca8` ran 1,128 tests, skipped 9, and
passed 393 subtests. Revision-bound coverage is 287 checked, 74 unverified,
zero missing, and one incomplete aggregate; six model-owner edges lack per-test
source context. The dirty-checkout run remains provisional at zero checked,
171 unverified, zero missing, and one incomplete aggregate.

This was consumer policy cleanup rather than an Alphus defect. No complaint ID
was added; the separate external feedback ledger remains the place for actual
Alphus feedback. Full CI and exact native KiCad were not run.

Receipts: `build/alphus-v0.0.3/full-resniff-20261206T0433Z/` and
`build/alphus-v0.0.3/runtime-source-route-clean-snapshot-774acc15/`.

## 2026-12-06 05:23 UTC — v0.0.3 pin and live gate re-sniff

The project did not move to Alphus v0.0.2. `pyproject.toml` pins exact commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`, which is v0.0.3; the installed
distribution reports 0.0.3. Live tags still end at v0.0.3. Upstream `main` is
still `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog has 62
selectors; current `main` has 65. Its three additions and the changed
Pydantic selector are unreleased. The exact current-main candidates and their
no-enable decisions are recorded in the separate complaint ledger.

All twelve pinned profiles were planned and run against a clean synthetic
snapshot of the current non-ignored checkout at
`5e351eac1a3106e427b53eb94dd32e14b62f135a`. It contains 3,265 Python files
with inventory SHA-256 `68b7033db8260ba843bfbcdf7b77d4051f3c9a3c5e612aaeed0155cd58693ec4`.
The snapshot represents dirty KiCad HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`; Ruff 0.16.1 was selected.
The profile totals are 42 runtime-type errors, 236 Python-style errors, 53
architecture warnings, 24 complexity warnings, and three initializer
advisories. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication are clear. All plans
passed and all profile stderr files are empty; only the findings-threshold
runtime-types and python-style runs exit nonzero. Compared with the 04:33 scan,
there are no new runtime-type or Python-style finding identities; the prior
`pcb_reference_planes.py` concrete-dict warning remains cleared.

The current route map contains 163 owners, 355 edges, and 148 unique test
files. The revision-bound source-test report has 285 checked, 70 unverified,
zero missing, and one incomplete aggregate. The suite result is 1,118 passed,
six failed, nine skipped, and 393 subtests passed. These six failures are in
KiCad architecture and contract tests. Track them in the architecture backlog,
separately from Alphus feedback:

- electrical artifact-access consumer import ownership;
- electrical chart model import ownership;
- finding-evidence JSON schema hash;
- project-model JSON schema hash;
- shared report-receipt path-selection consumer inventory;
- shared report-receipt directory-binding consumer inventory.

Do not treat this coverage receipt as a passing suite or promote the provisional
source-test gate until these failures are triaged. It does not assess assertion
quality. Full CI and exact native KiCad were not run.

The re-scan confirms no newly released gate to enable. The latest live main-only
trials remain unchanged: `argparse-precedence` is mostly unassessed,
`environment-boundary` needs explicit consumer contracts,
`euler-rotation-matrix` has no matching configured target, and the Pydantic
`erased-domain-output` advisory needs an exact return contract and does not
cover opaque dictionaries generally. No consumer policy change is justified.

No new Alphus complaint ID was established. The separate v365 feedback ledger
refreshes APL-KT-002 (missing structured coordinates), APL-KT-016 (unclear
`default`/`default_factory` guidance), APL-KT-033 (broader opaque-mapping
coverage), and APL-KT-038 (valid user-defined subclass narrowing). No issue,
pull request, or maintainer message was sent.

Receipt: `build/alphus-v0.0.3/current-resniff-20261206T0510Z/`.

## 2026-12-06 05:36 UTC — triage the mapped-suite failures

The six architecture and contract failures in the 05:23 snapshot were stale
test expectations against the current ownership and schema contracts. Consumer
inventories now identify `review_overview_simulation_receipt.py`; the shared
receipt inventories retain `review_overview_receipts.py` as well because it
still calls the shared path-selection and directory-binding services. Schema
fingerprints now pin the expanded design-lint report schema and the project
schema with its optional thermal-via policy and immutable JSON-object indexes.
No production behavior changed in this triage.

The five affected regression modules pass: 27 passed. Ruff and `git diff
--check` also pass. This focused result closes the six mapped failures, but it
does not replace the 05:23 full-map receipt or qualify source-test coverage;
the map must be rescanned before that provisional gate is promoted. Full CI and
exact native KiCad were not run.

The Alphus v0.0.3 pin and the 05:23 live re-sniff remain current. No released
gate became ready to enable, and no new Alphus complaint was confirmed. The
separate v365 feedback ledger remains the record for upstream pain points.

## 2026-12-06 06:23 UTC — pinned-tag and clean mapped-route re-sniff

`pyproject.toml` and the installed development environment both pin Alphus
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the prior
tag. Fresh remote refs still end at v0.0.3. Upstream `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, so the previously reviewed
main-only catalog has not changed. The pinned catalog has 62 selectors versus
65 on `main`; no new release-backed selector is ready to enable.

All twelve configured profiles were planned and run with Python 3.11.18 and
the configured Ruff 0.16.1 backend. Runtime-types reports 42 errors, with null
structured path and line fields. Python-style reports 237 errors: 153 legacy
Pydantic fields, 66 local imports, 15 mutable module constants, one `os.path`
use, and two unslotted dataclasses. Architecture candidates reports 53 flat
source-family advisories; complexity reports 24 warnings; module-size reports
three initializer-structure advisories and no physical file-size warnings.
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication are clear. Test quality was rerun
after the fixture correction and remains clear. The complexity run used the
checkout virtualenv first on `PATH`; its first attempt selected system Ruff
and was discarded.

The source-test route was qualified on a clean synthetic `master` snapshot,
revision `a696819f53e8225599fcb2be2fdbbd43bfa208e8`, with the normal editable
dev install and the separate public KiCad-Test checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. The mapped run covered 148 test
files and 163 source modules: 1,095 passed, nine skipped, and 352 subtests
passed. Alphus reports 277 checked relationships, 78 unverified, zero
missing, and one incomplete aggregate. Keep source-test-coverage provisional:
unverified relationships still need classification, and execution coverage
does not establish assertion quality.

The first mapped attempt's 42 product-test setup errors came from the helper
using the tooling checkout as project data. The helper now uses the existing
`tests.support.template_root()` resolver. The focused product suites pass 55
tests and 54 subtests, and the complete mapped snapshot has no failures. This
was a consumer test-input issue, not an Alphus complaint. Existing pain points
remain in the separate external feedback ledger; no new complaint ID was
opened and no upstream issue, pull request, or maintainer message was sent.
Full CI and exact native KiCad were not run.

Receipts: `build/alphus-v0.0.3/user-requested-architecture-tag-gate-resniff-20261206T060823Z/`
and its `runtime-route/` clean-snapshot evidence.

## SA-05 / SA-08 — reclassify source/test execution routes (2026-12-06 07:17 UTC)

The runtime source/test map now declares 160 source modules, 283 edges, and
130 test files. It removes 55 redundant edges with an existing checked runtime
route and 15 import-time model edges. Static architecture and model ownership
tests remain in the general suite. CAD, review-overview, release, and
verification-history entries now point at observed behavior routes. Direct
in-process CLI tests cover the quality-gate and verification-history entry
points; the compatibility release facade route uses the existing electrical
evidence regression that calls `retained_paths`.

The full mapped run in this dirty checkout passed 1,056 tests, skipped one,
and passed 352 subtests. Revision-bound evidence records every configured
edge as observed. Alphus cannot accept that receipt as fresh here because the
worktree contains modified and untracked files: the live profile reports 0
checked, 161 unverified, 0 missing, and one incomplete aggregate. Keep the
profile provisional pending a clean synthetic snapshot; the run establishes
execution, not assertion quality.

The pinned dependency remains v0.0.3; live tags still end at v0.0.3 and the
reviewed upstream `main` SHA is unchanged. The pinned catalog has 62 selectors
versus 65 on `main`; no new gate is ready to enable. The dirty-tree freshness
result is not an Alphus complaint. No new complaint was confirmed, and the
feedback ledger remains outside this repository.

Receipt: `build/alphus-v0.0.3/source-test-route-audit-followup/full-mapped/`.

**Next:** run the reclassified map on a clean synthetic revision before
considering any source-test profile promotion.

## 2026-12-06 07:48 UTC — clean route evidence and live selector fit

The installed development dependency remains Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; live semver tags still end at
v0.0.3. The pin exposes 62 selectors. Live upstream `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` exposes 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
The argparse advisory (`ARGPARSE-PRECEDENCE.md`)
is not justified by the current parser: `ci_hosted.main` declares one root
`--root`, and its child parsers do not reuse that destination. Its documented
coverage remains a narrow, unassessed straight-line AST model. The
environment review (`ENVIRONMENT-BOUNDARY.md`)
requires an exact consumer-declared child argv contract; production launch
paths mostly pass computed argv through helpers, and one path uses `Popen`, so
the bounded grammar would not cover the real boundary. The
Euler matrix advisory (`NUMERICAL-REUSE.md#euler-rotation-matrix`)
has no matching Euler-angle matrix implementation in `kicad_tooling/` or
`scripts/`. Keep the v0.0.3 pin and enable no new selector.

All twelve configured profiles were re-run. With the checkout virtualenv first
on `PATH`, the pinned Ruff 0.16.1 complexity backend reports 24 warnings and
passes. The initial attempt selected system Ruff 0.17.4 and was discarded.
The current dirty-checkout scan reports 44 runtime-type errors, 238
Python-style errors (154 legacy Pydantic fields, 66 local imports, 15 mutable
module constants, one `os.path` use, and two unslotted dataclasses), 53
source-family warnings, 24 complexity warnings, and three initializer
advisories. Six profiles are clear: Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication.
The source-test profile on the dirty checkout remains unverified because its
declared source/test paths are modified or untracked.

The updated 160-source, 283-edge, 130-test route map was then validated on a
clean synthetic `master` revision,
`aebe78712f5900e2fa0aa6b6c6c6f7604eab4710`. All mapped files matched the
shared checkout byte-for-byte. The mapped run passed 1,056 tests, skipped one,
and passed 352 subtests. The clean Alphus source-test profile reports 283
checked, zero unverified, zero missing, and zero excluded. Its aggregate says
test correctness and quality were not assessed, so the rollout remains
provisional. The route result validates execution evidence, not assertion
strength.

No new complaint ID was justified. The separate external feedback ledger
remains the complaint home; no upstream issue, pull request, or maintainer
message was sent. Full CI and exact native KiCad were not run.

Receipts: `build/alphus-v0.0.3/architecture-post-route-resniff-20261206T072728Z/`,
`build/alphus-v0.0.3/source-test-route-audit-followup/clean-snapshot-20261206T0736Z/`,
and `build/alphus-v0.0.3/upstream-gate-tag-review/20261206-resniff.json`.

## 2026-12-06 11:15 UTC typed PCB report-route refresh

The development pin is commit
`997e4641c25339dcf31a510c3122aa50f8309ef1` (installed metadata v0.0.3), and
the live v0.0.3 tag points to that same commit. The pinned public catalog has 62
selectors; `main` at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924` has 65. Its
three additional selectors remain unsuitable for this consumer, so no gate
was enabled.

All twelve configured profiles ran on clean synthetic revision
`572007d82a991ab4194f887cdee340a507eadd78`. Counts are 44 runtime-type errors,
238 Python-style errors, 53 source-family advisories, 23 complexity warnings,
and three initializer advisories. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
are clear. The measurement-report complexity candidate was resolved by routing
each typed coverage record to its own renderer; no PCB report owner is flagged.
The existing flat-source-family advisory remains low-confidence and does not
direct a physical split.

The source/test map covers 169 sources across 302 edges and 136 mapped test
files. The clean run passed 1,142 tests, skipped one, and passed 352 subtests;
Alphus reports 302 checked, zero unverified, zero missing, and zero excluded.
The profile explicitly does not assess assertion quality. JUnit test paths
were normalized only after each mapped test's bytes matched the synthetic
revision. Keep source-test coverage provisional. Full CI and exact native
KiCad were not run.

Receipts: `build/alphus-v0.0.3/pcb-report-route-clean-resniff-20261206T1115Z/` and
`build/architecture-route-audit/pcb-report-route-clean-20261206T1050Z/repo/build/architecture-route-audit/mapped-test-run-20261206T1050Z/`.

## Current pin/tag correction and gate re-sniff — 2026-12-06

The current pyproject pin is commit 997e4641c25339dcf31a510c3122aa50f8309ef1,
and the installed direct-URL metadata matches it. A fresh live GitHub ref
query and the GitHub ref API both show that commit as the v0.0.3 tag target.
The v0.0.2 tag remains at 3435f81aff7abac7716a5780d26319e8f314d61d. The
consumer is therefore on v0.0.3, not v0.0.2; no dependency change was needed.

Correction: the earlier note saying the pin was untagged compared it with the
local Alphus checkout's stale cached tag object. That checkout resolves its
cached v0.0.3 tag to commit 186323772564aab918a3519265b4043762f50200, while
the live remote v0.0.3 ref has pointed at 997e4641c25339dcf31a510c3122aa50f8309ef1
in the retained 06:08 receipt and in this current query. The old cached tree
contains the test-layout selector; the live pinned catalog does not. Treat
the cached tag as stale, not as current upstream evidence.

All twelve configured profiles were re-run against this dirty checkout
(branch codex/ground-return-coverage, HEAD b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94).
The resolved counts are 44 runtime-type errors, 238 Python-style errors, 53
source-family advisories, 23 complexity warnings, and three initializer
advisories. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication were clear.

The first complexity invocation found the host Ruff 0.17.4 and correctly
rejected it against the configured 0.16.1 backend. Re-running with this
checkout's .venv/bin first on PATH selected Ruff 0.16.1 and produced the
23-warning result above. This was an invocation environment mismatch, not an
Alphus finding.

The source-test profile returned 171 informational records: zero relationships
checked, 170 unverified, zero missing, zero excluded, and one incomplete
aggregate. The checkout has extensive modified and untracked files, so this
result is not clean revision-matched route evidence.

The pinned public catalog has 62 selectors, 12 configured and 50
unconfigured. Live main remains 8dd8d8e5285b538f6bfdaf8b824c341fd2513924
with 65 selectors. Its three additional selectors remain
argparse-precedence, environment-boundary, and euler-rotation-matrix; prior
consumer probes found no new selector ready to enable. No quality-gates.toml
change was made. The existing APL-KT-037 source-family context request remains
provisional and is corroborated by the repeated 53 low-confidence advisories.
No new upstream complaint was confirmed or submitted.

Receipt: build/alphus-v0.0.3/user-requested-pin-gate-resniff-20261206T1108Z/.

## Post evidence-route re-sniff — 2026-12-06 12:10 UTC

The consumer remains pinned to Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the v0.0.2 tag remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest live refs show v0.0.3
still targets the installed commit and `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog has 62
selectors; current `main` has 65. The three main-only selectors remain
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
No selector or blocking profile was added.

All twelve configured profiles ran on the current dirty checkout. Results are
44 runtime-type errors, 238 Python-style errors, 53 source-family advisories,
23 complexity warnings, and three initializer-structure advisories. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication report zero findings. The module-size profile
continues to report initializer structure only; it does not call for a physical
line-count split.

The source-test profile reports 172 informational records: zero checked, 171
unverified, zero missing or excluded, and one incomplete aggregate. The new
report-evidence source/test relationship is present in the policy map, but its
source is modified in this checkout, so this run cannot establish fresh
revision-matched execution evidence. Keep the profile provisional. The source
map is for evidence routing and does not establish test assertion quality.

Receipt: `build/alphus-v0.0.3/architecture-data-route-final-resniff-20261206T1210Z/`.
The focused route tests and Ruff checks passed. Project-aware Pyright reports
eight diagnostics in other modules: seven private-name imports and one unused
helper. Full consumer CI and exact native KiCad were not run.

## Post capability-route and source-capture re-sniff — 2026-12-06 12:49 UTC

The development extra remains pinned to released Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live `main` is still
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog has 62
selectors and current `main` has 65. Since the main revision and its candidate
catalog have not changed, the three previously reviewed main-only selectors
remain unready. No selector or blocking gate was enabled.

All twelve configured profiles ran with this checkout's `.venv/bin` first on
`PATH`, selecting the configured Ruff 0.16.1 backend. Results remain 44
runtime-type errors, 238 Python-style errors, 53 source-family advisories, 23
complexity warnings, and three initializer-structure advisories. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflow
review, and shared-utility duplication are clear. The module-size findings do
not identify physical-size violations or justify line-driven splitting.

Source-test coverage remains provisional at 180 informational records: zero
checked, 179 unverified, zero missing or excluded, and one incomplete
aggregate. The capability-owner and portable-capture test routes are present
in `quality-gates.toml`, but this dirty checkout cannot prove clean
revision-matched execution evidence. The source-test profile remains
informational.

An initial invocation resolved host Ruff 0.17.4 and failed the configured
backend-version check. Re-running with the project virtual environment first
on `PATH` selected Ruff 0.16.1 and restored the 23-warning complexity result;
the initial result was a local tool-resolution mismatch.

Receipt: `build/alphus-v0.0.3/capture-route-final-resniff-20261206T124849Z/`.
No full consumer CI or exact native KiCad run was made.

## Connectivity View typed-route re-sniff — 2026-12-06 13:08 UTC

The current dependency remains released Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the live v0.0.2 tag remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The twelve configured profile
plans and runs completed with the project Ruff 0.16.1 backend. Counts remain
44 runtime-type errors, 238 Python-style errors, 53 source-family advisories,
23 complexity warnings, and three initializer-structure advisories. Six
profiles are clear.

The source/test map now has 180 source relationships, 325 edges, and 144 test
files. Its dirty-checkout profile reports 182 informational records: 181
unverified and one incomplete aggregate. The two new Connectivity View
adapter relationships cannot be counted as revision-matched until the clean
synthetic mapped run finishes. Keep the source-test profile provisional.

The pinned catalog remains at 62 selectors and live `main` at 65. The three
additional main selectors remain `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`; the live refs are
unchanged and none is ready to enable. No new Alphus complaint was confirmed.
APL-KT-002's structured-coordinate concern remains present; APL-KT-038 was
carried forward without rerunning its controlled fixture. Complaint details
remain in the separate external ledger.

Receipt: `build/alphus-v0.0.3/connectivity-view-typed-route-resniff-20261206T1308Z/`.

## User-requested tag, complaint, and gate re-sniff — 2026-12-06 14:02 UTC

The development extra pins released Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. The live v0.0.2 tag remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`; v0.0.2 was not the current pin.

The clean mapped snapshot contains 183 source owners, 324 runtime edges, and
144 test files. All 144 files passed with 1,199 tests, one skip, and 380
subtests. The source-test profile checked all 324 edges, with zero unverified,
missing, or excluded. This remains an execution signal; it does not assess
assertion quality.

All twelve pinned profiles completed on the same clean revision. Results are
44 runtime-type errors, 238 Python-style errors, 53 architecture advisories,
23 complexity warnings, and three initializer advisories. Six profiles are
clear. Current pinned catalog: 62 selectors. Unchanged live `main` has 65;
`argparse-precedence` remains all-unassessed in its broad consumer probe,
`environment-boundary` requires narrow consumer-declared setting/child
contracts unsupported by the relevant computed launches, and no exact ZYX
Euler matrix implementation was found for `euler-rotation-matrix`. These are
still untagged main-only selectors; none is enabled.

Complaint refresh: APL-KT-002 still applies to all 44 runtime-type records
because structured `path` and `line` are null. APL-KT-018 recurs at
`connector_peer_candidate_evidence.py:247`; APL-KT-038 remains at
`design_lint_connector_no_connect_evidence.py:102`. No new complaint was
confirmed and no upstream issue, PR, or maintainer message was sent. Detailed
complaint notes and scan evidence are in the external v220 bundle.

The first clean map pass found four incorrect edges, which were removed; the
replacement owner mappings now cover the actual release-variant, picker-view,
and MCP parts-extension routes. No size-driven module split was made. Full
consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/clean-map-requalification-20261206T140202Z/`.

## 2026-12-06 14:13 UTC — current-tree profiles and live selector refresh

The installed development dependency and `pyproject.toml` resolve to released
Alphus v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`. The live v0.0.2
tag remains at `3435f81aff7abac7716a5780d26319e8f314d61d`; v0.0.3 is still the
newest tag. The scan ran on branch `codex/ground-return-coverage`, HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`, with 1,955 changed or untracked
worktree entries.

All twelve configured profiles completed with the project Ruff 0.16.1
backend. Counts are 44 runtime-type errors, 239 Python-style errors, 53
source-family advisories, one input-contract warning, 23 complexity warnings,
three initializer-structure advisories, and 185 informational source-test
records. Pydantic practices, test quality, module-role boundaries, CI
workflows, and shared-utility duplication had no findings. The module-size
profile still reports no physical-size violation and does not direct
line-count splitting.

The dirty-tree source-test report contains 184 unverified relationships and
one incomplete aggregate, with no missing or excluded relationship. It is not
revision-matched execution evidence. A new input-contract/style pair flags a
read-only `dict` parameter at
`design_lint_connector_no_connect_evidence.py:140`; `Mapping` describes that
consumer contract more accurately. This module and its tests are untracked in
the shared checkout, so the scan records the candidate without changing those
files. This is a consumer-side typing cleanup, not a confirmed Alphus defect.

A fresh install of live upstream `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` reports 65 selectors against 62
in the pinned catalog. Its only additional selectors remain
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
The current-tree `argparse-precedence` probe again returned 60 informational
unassessed records and no actionable precedence finding. The environment
selector still needs explicit setting/child contracts that fit this
consumer's dynamic launches; the Euler selector has no exact configured ZYX
matrix target. No gate was enabled. No new Alphus defect or complaint ID was
established; the separate feedback ledger remains outside this repository.

Receipts: `build/alphus-v0.0.3/user-requested-resniff-20261206T141329Z/` and
`build/alphus-main/live-main-catalog-20261206T141329Z/`, including the current
`argparse-precedence` trial. Full consumer CI and exact native KiCad were not
run.

## 2026-12-06 14:41 UTC — typed route fix and complete pinned-profile re-sniff

The checkout remains pinned to Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Fresh remote refs still show
v0.0.3 as the newest published version tag. The pinned catalog has 62
selectors; live `main` is unchanged at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65. The same main-only
selectors (`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`) remain unready for this consumer. No new released gate
was found or enabled.

The source/test route now declares 183 owners, 326 edges, and 146 test files.
The no-connect evidence owner maps to its source-bound marker regression, the
footprint-only passive-pin behavior regression, and CLI/MCP parity for numeric
peer markers. Its read-only marker index is typed as
`Mapping[str, Sequence[SchematicNoConnectMarker]]`; Alphus `input-contracts`
now reports zero findings. Focused validation passed 13 tests with one
deselected; Ruff, Pyright, and whitespace checks passed.

All twelve pinned profiles ran on the current dirty checkout. Counts: 44
runtime-type errors, 238 Python-style errors, 53 architecture advisories, 23
complexity warnings, three initializer advisories, and six profiles without
findings. Source/test coverage reports 185 informational records (184
unverified routes and one incomplete aggregate), with no missing or excluded
routes. This is not revision-matched route evidence. The previous clean run
covers the earlier 324-edge, 144-test-file map.

APL-KT-002's structured-coordinate issue recurs in all 44 runtime findings.
The existing imported-union and valid-subclass-narrowing findings recur as
well. No new complaint ID was established. The default-versus-factory
decision guidance and opaque-mapping coverage remain unresolved pain points;
complaint details and scan evidence are kept outside this repository in the
external ledger and v367 bundle. Full consumer CI and exact native KiCad were
not run.

Receipt: `build/alphus-v0.0.3/typed-mapping-route-resniff-20261206T1441Z/`.

## 2026-12-06 15:00 UTC — revision-bound no-connect route slice

A clean synthetic `master` snapshot at
`8dc34e1901e99e7dc188087276e817c6a271c2e9` captured the current non-ignored
working tree and installed that checkout in its own development environment.
No external project fixture was selected. The three mapped connector
no-connect behavior and parity suites passed 14 tests.

The CI evidence writer observed the source owner
`design_lint_connector_no_connect_evidence.py` in each of its three declared
test files. Alphus reports 13 checked relationships, 313 unverified, zero
missing, and zero excluded; the profile is partial because only the targeted
slice ran. This verifies the three edges for that owner on one clean revision.
It does not qualify the full map or evaluate assertion quality. No gate or
complaint status changed.

Receipt: `build/architecture-route-audit/connector-no-connect-clean-snapshot-20261206T1500Z/`.

## 2026-12-06 15:15 UTC — full v0.0.3 profile and gate re-sniff

The development dependency is pinned to the v0.0.3 tag commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the installed distribution is
0.0.3. The older v0.0.2 tag remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh remote tag listing still
ends at v0.0.3, and live `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`.

All twelve configured profiles ran on HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94` with Python 3.11.18 and the
project's Ruff 0.16.1 backend. Results: 44 runtime-type errors, 238
Python-style errors, 53 source-family advisories, 23 complexity warnings, and
three initializer-structure advisories. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
duplication reported no findings. The module-size profile reported no physical
size violation and does not direct line-count splitting.

The source-test profile reported 184 unverified relationships and one
incomplete aggregate, with zero missing or excluded relationships. All 1,925
worktree entries were dirty, so this result does not establish revision-bound
execution coverage. The focused clean no-connect slice remains the only
current clean-revision route evidence.

The pinned catalog has 62 selectors. Because the live `main` SHA is unchanged
from the previously reviewed catalog, its 65-selector catalog still differs
only by `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. The argument-precedence probe remains mostly
unassessed, environment checks need explicit consumer setting/child contracts,
and no configured Euler ZYX target matches the matrix selector. No new gate is
ready to enable; no selector or blocking profile changed.

The remote tag listing also includes `quality-gate/alphus-quality-closure`
(`d46cca988a23f4e5970f3415a272b67ac416c3c6`) and
`quality-gate/module-role-assignments`
(`35b2924da7a689d0f9b3986b8306a5ea479295f1`). Both commits are ancestors of
the pinned v0.0.3 commit, so these non-versioned tags do not expose an
additional gate beyond the installed version.

Fresh complaints: APL-KT-002's 44 runtime findings still lack structured
`path` and `line` values; APL-KT-007's `Field(default_factory=dict)` case is
still classified as a legacy Pydantic field; and the imported-union and
subclass-narrowing findings tracked by APL-KT-018 and APL-KT-038 recur. The
default-versus-factory and opaque-mapping guidance concerns remain carried
pain points, not new findings from this scan. No new complaint ID was
established, and no issue, pull request, or maintainer message was sent.
Full consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/user-requested-full-resniff-20261206T1513Z/`.
The separate feedback ledger and v369 bundle are outside this repository.

## 2026-12-06 15:33 UTC — clean full-map source/test profile

The source-test policy was run from a clean synthetic `master` snapshot at
`426b679903bf0eef615c81c034de89176ae750ed`. All 146 mapped test files were
selected. Pytest reported 1,204 passed, one skipped, six failed, and 380
subtests passed. The evidence writer completed, and the v0.0.3 source-test
profile reported 326 checked relationships, zero unverified, zero missing,
zero excluded, and one complete aggregate.

The six failures are stale contract expectations in the current working tree:
four design-lint catalog checks disagree with the 291 active rules (the docs
and baseline list 290 and omit `power.series_capacitor_balance_review`), and
two tests pin schema fingerprints that differ from current models. No policy,
rule mode, or project expectation was changed by this audit. The source-test
profile measures observed source execution; it can report an edge as checked
when the owning test ran but an assertion failed. Keep the profile provisional
until these consumer-side failures are reconciled and the same clean selection
passes. It does not measure assertion quality. No Alphus complaint or gate
decision changed; no full CI or native KiCad lane was run.

Receipt: `build/architecture-route-audit/clean-full-map-20261206T153318Z/`.

## 2026-12-06 15:59 UTC — requested v0.0.2 pin and gate re-sniff

The development extra had been advanced to v0.0.3. It is now pinned back to
the requested v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`,
and the installed distribution and direct VCS metadata confirm that exact
commit. The live tags remain v0.0.2 and v0.0.3; upstream `main` is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`.

All twelve configured profiles were planned and run on consumer HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94` with Python 3.11 and Ruff 0.16.1
first on `PATH`. Results: 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity warnings, three module-size initializer
advisories, and 185 source/test information records. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication were clear. The source/test profile reports 184
unverified relationships and one incomplete aggregate because the checkout is
dirty; it does not establish clean revision-bound coverage.

Fresh catalog comparison found 62 selectors in v0.0.2 and v0.0.3, and 65 on
`main`. The three main-only selectors remain `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. None is configured in this
consumer; the first lacks a sufficiently assessed use case here, the second
needs authored environment and child-process contracts, and the third has no
matching configured Euler-matrix target. Both non-versioned
`quality-gate/*` commits are ancestors of v0.0.2. No new gate is ready to
enable.

The scan re-confirms APL-KT-002 (runtime findings lack structured `path` and
`line` fields), APL-KT-007 (`Field(default_factory=dict)` is reported as a
legacy Pydantic field), APL-KT-018 and APL-KT-038 (the explicit-union and valid
subclass-narrowing findings), plus the carried APL-KT-016 default-versus-factory
guidance pain point and APL-KT-033 opaque-mapping coverage pain point. No new
complaint ID was justified. The separate external ledger and feedback bundle
were advanced to v370; no upstream issue, pull request, or maintainer message
was sent. Full consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/user-requested-pin-resniff-20261206T1559Z/`.

## 2026-12-06 16:14 UTC — clean full-map rerun after contract sync

The focused catalog, finding-evidence, and project-model architecture suite
passed 29 tests after reconciling its inventory and fingerprints with the
current contracts. A clean synthetic `master` snapshot at
`29dbf54f9e0b698f6246917915879a46e57d9477` then ran all 146 source/test-mapped
files: 1,210 passed, one skipped, and 380 subtests passed. The evidence writer
completed, and Alphus v0.0.2 checked all 326 declared relationships with zero
unverified, missing, or excluded and one complete aggregate.

This is revision-bound execution coverage; the profile does not assess
assertion quality. The earlier 15:33 clean run remains historical and is
superseded by this green mapped selection. No gate was newly enabled, no
project policy or rule mode changed, no full consumer CI or exact native KiCad
lane ran, and no size-driven split was made. No new complaint was established;
the external consumer ledger remains the separate handoff.

Receipt: `build/architecture-route-audit/clean-full-map-contract-sync-20261206T1614Z/`.

## 2026-12-06 16:48–17:00 UTC — route-focused re-sniff and live selector check

Alphus v0.0.2 remains installed from commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Five focused profiles ran after
the power scan-request change:

- Architecture candidates: 53 source-family advisories, same count as 15:59.
- Module-role boundaries: clear.
- Complexity: 23 warnings; finding identities exactly match the 15:59 run.
  The successful run used pinned Ruff 0.16.1 first on `PATH`. The initial
  attempt without that backend failed and is preserved separately.
- Runtime types: 44 errors, with no finding in the changed power input,
  scanner, or candidate aggregation modules.
- Module size: three initializer advisories, same count as 15:59.

The live refs show v0.0.2, v0.0.3, and `main` are unchanged from the prior
catalog check. The `release/v0.1.0` ref is a branch, not a tag; its catalog
has 60 selectors and adds none to the 62-selector v0.0.2 set. It omits
`repeated-numeric-limits` and `source-test-coverage`. The unchanged main
catalog has 65 selectors with the same three unready extras:
`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new gate is ready to enable.

No project gate or rule mode changed, and no new complaint ID was established.
The complaint ledger remains external to this repository.

Receipt: `build/alphus-v0.0.2/power-theme-route-resniff-20261206T1648Z/`;
upstream refs and selector comparison are retained there.

## 2026-12-06 17:59 UTC — connector route, source-test map, and gate re-sniff

The development dependency and installed package remain Alphus v0.0.2 at tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The 12 configured profiles
were rerun after the connector source-binding change. Architecture reported 53
advisories, complexity 23 warnings, runtime types 44 errors, Python style 238
errors, and module size three initializer advisories; no changed production or
test file appeared in the runtime-type or Python-style findings. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication were clear. The findings and counts match the
prior pinned scan; no project gate was enabled by this sweep.

The first clean run selected 149 mapped files and passed, but its source/test
profile marked four relationships unverified. They connected two static
architecture suites to runtime source owners; the suites inspect AST and import
compatibility at collection and do not execute those source files under a test
coverage context. These were consumer map errors, not Alphus defects. The
consumer policy now maps 185 source owners to 330 runtime relationships across
147 test files.

The corrected clean synthetic `master` snapshot
`db0695921e305396b3ff01102b9ba447890db917` ran all 147 mapped test files:
1,221 passed, one skipped, and 380 subtests passed. The evidence writer
selected all 147 at that revision. Alphus v0.0.2 reported 330 checked
relationships, zero unverified, missing, or excluded, and one complete
aggregate. This profile measures observed execution; it does not assess
assertion quality. The two architecture suites remain in normal pytest
discovery, outside the source-execution map.

Fresh live refs remain v0.0.2
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and the `release/v0.1.0` branch
`d25ded12d33a07858a34a784b9d9e73631dd249a`. The catalog comparison remains
62 selectors at v0.0.2, 62 at v0.0.3, 65 on `main`, and 60 on the release
branch. The three main-only candidates—`argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`—remain unready for this
consumer. No new gate is ready to enable.

No new Alphus complaint or pain-point item was established. The separate
complaint ledger remains outside this repository and unchanged at v370. No
issue, pull request, or maintainer message was sent. Full consumer CI and
exact native KiCad were not run.

Receipt:
`build/architecture-route-audit/clean-full-map-connector-route-corrected-map-20261206T1750Z/`

Profile and live-ref evidence:
`build/alphus-v0.0.2/connector-theme-route-resniff-20261206T1713Z/`.

## Current gate snapshot (2026-12-06 18:13 UTC)

The development extra and installed distribution still resolve to Alphus
v0.0.2 at tag commit 3435f81aff7abac7716a5780d26319e8f314d61d. The fresh
catalog contains 62 selectors, and all twelve configured profile plans and
runs completed with Python 3.11.18 and checkout Ruff 0.16.1 first on PATH.
Runtime types reported 44 errors; Python style reported 238; architecture
candidates reported 53 advisories; complexity reported 23 warnings; and
module-size candidates reported three initializer advisories. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication had no findings.

The current source-test policy declares 185 owners, 330 runtime relationships,
and 147 test files. On this dirty checkout the profile returned 187 information
records: 186 unverified and one incomplete aggregate, with zero relationships
checked and no missing or excluded relationships. This is not revision-bound
coverage evidence.

Fresh remote refs match the prior selector comparison: v0.0.2 remains at the
pin above, v0.0.3 remains at 997e4641c25339dcf31a510c3122aa50f8309ef1, and
main remains at 8dd8d8e5285b538f6bfdaf8b824c341fd2513924. The published v0.0.3
catalog still has 62 selectors; main still has 65, with the same three
consumer-unready candidates. No new release-backed gate is ready to enable,
and no project gate policy changed.

The scan re-confirmed existing feedback, but did not establish a new complaint
or pain-point item. The separate external feedback ledger is now v371; no
upstream issue, pull request, or maintainer message was sent. Full consumer
CI and exact native KiCad were not run.

Receipt: build/alphus-v0.0.2/user-requested-current-resniff-20261206T181354Z/

## Current gate snapshot (2026-12-06 18:45 UTC)

After the prepared-candidate source-binding regression and source-map update,
all twelve configured profiles were rerun against the installed Alphus v0.0.2
pin. The results remain 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity warnings, and three initializer
advisories. Six profiles have no findings. The current source-test policy
declares 189 source owners, 335 runtime relationships, and 148 test files.

The dirty-tree source-test run returned 191 information records: 190
unverified, one incomplete aggregate, zero checked, and zero missing or
excluded relationships. This is not revision-bound coverage. Remote refs for
v0.0.3 and main match the previous selector review; no new release-backed gate
is ready to enable and no project gate policy changed.

Recurring complaint and pain-point evidence is captured in the separate
external feedback ledger v372. No new complaint item was established, and no
upstream issue, pull request, or maintainer message was sent. Exact native
KiCad and full consumer CI were not run.

Receipt: `build/alphus-v0.0.2/architecture-active-goal-final-resniff-20261206T184557Z/`.

## Current gate snapshot (2026-12-06 19:14 UTC)

The final re-sniff after peer-projection validation completed all twelve
configured profiles on the installed Alphus v0.0.2 pin, commit
3435f81aff7abac7716a5780d26319e8f314d61d. Results remain 44 runtime-type
errors, 238 Python-style errors, 53 architecture advisories, 23 complexity
warnings, and three module-size initializer advisories. Six profiles had no
findings. The fresh catalog has 62 rules. Live v0.0.3 and main refs remain at
their previously reviewed commits; no new gate is ready to enable.

The current source-test map has 192 owners, 344 runtime relationships, and 150
test files. Because the checkout is dirty, the profile returned 194 information
records (193 unverified and one incomplete aggregate, zero checked, and none
missing or excluded). This is not revision-bound coverage evidence.

Existing Alphus pain points were refreshed in the separate external ledger
v373. No new complaint ID was established, no project gate policy changed, and
no upstream contact was sent. Full consumer CI and exact native KiCad were not
run.

Receipt: `build/alphus-v0.0.2/prepared-peer-projection-final-resniff-20261206T191413Z/`.

## Current gate snapshot (2026-12-06 19:36 UTC)

All twelve configured profiles completed on the installed Alphus v0.0.2 pin,
commit 3435f81aff7abac7716a5780d26319e8f314d61d. Results remain 44 runtime-type
errors, 238 Python-style errors, 53 architecture advisories, 23 complexity
warnings, and three module-size initializer advisories. Six profiles had no
findings. The pinned catalog has 62 rules. Live refs for v0.0.2, v0.0.3, and
main match the preceding review; no new gate is ready to enable.

The source-test policy now has 194 owners, 348 runtime relationships, and 152
test files. The dirty checkout returned 196 information records (195
unverified and one incomplete aggregate; zero checked, missing, or excluded).
This does not establish revision-bound coverage.

The PCB candidate-projection route and its architecture owner tests were
updated. Existing Alphus pain points are carried in the separate external
ledger v374. No new complaint ID was established, no project gate policy
changed, and no upstream contact was sent. Full consumer CI and exact native
KiCad were not run.

Receipt: `build/alphus-v0.0.2/pcb-candidate-projection-final-resniff-20261206T193621Z/`.

## Current gate snapshot (2026-12-06 20:10 UTC)

The installed development dependency remains Alphus v0.0.2 at commit
3435f81aff7abac7716a5780d26319e8f314d61d. All twelve configured profile
plans and runs completed with Python 3.11.18 and checkout Ruff 0.16.1. The
catalog has 62 selectors. Runtime types reported 44 errors, Python style 238,
architecture candidates 53 advisories, complexity candidates 23 warnings, and
module-size candidates three initializer advisories. Six profiles had no
findings.

The source/test map has 197 owners, 354 relationships, and 153 test files. The
dirty-tree run returned 199 informational findings: 198 unverified and one
incomplete aggregate, zero checked, missing, or excluded. It does not provide
revision-bound coverage.

The live v0.0.3 release catalog has 62 selectors, matching the pinned v0.0.2
catalog. Current upstream `main` has 65, with three main-only selectors:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
None is ready to enable in this consumer. No project gate policy changed.
Existing complaints and pain points are carried in external ledger v375; no
new complaint ID or upstream contact.

Receipt: `build/alphus-v0.0.2/prepared-policy-projection-final-resniff-20261206T2013Z/`.

## Current gate snapshot (2026-12-06 20:32 UTC)

The installed dependency remains Alphus v0.0.2 at commit
3435f81aff7abac7716a5780d26319e8f314d61d. All twelve configured profiles
completed with Python 3.11.18 and checkout Ruff 0.16.1. The pinned catalog has
62 selectors. Results: 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity warnings, and three module initializer
advisories; six profiles had no findings.

The source/test map has 201 owners, 358 relationships, and 153 test files. The
dirty-tree run returned 203 informational findings (202 unverified and one
incomplete aggregate; zero checked, missing, or excluded). This is not
revision-bound coverage.

Fresh remote tag/branch refs remain unchanged: v0.0.3 is tag
997e4641c25339dcf31a510c3122aa50f8309ef1, and `main` is
8dd8d8e5285b538f6bfdaf8b824c341fd2513924. The v0.0.3 tag catalog has the same
62 selectors as v0.0.2. Main has 65, with three additional selectors:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
GitHub's Releases page lists
no formal Releases; none of the main-only selectors is available from a newer
tag. No gate is ready to enable in this consumer.

The first scan after the code change briefly counted one new
`type-checking-imports` style finding; replacing the typing-only import restored
the final profile to 238 Python-style findings. This was a local implementation
trial, not a new Alphus complaint. Existing pain points are in the separate
external ledger v376. No upstream contact was sent. Full consumer CI and exact
native KiCad were not run.

Receipt: `build/alphus-v0.0.2/prepared-resolved-coverage-final-resniff-20261206T2032Z/`.

## Geometry projection re-sniff and gate catalog check — 2026-12-06 20:59 UTC

The dependency remains pinned to Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the active venv reports the same
version and commit. A full v0.0.2 scan and a separate v0.0.3 tag scan both
completed all twelve profiles on the geometry-projection change and returned
identical counts: 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity warnings, three initializer
advisories, and 203 dirty-checkout source/test information findings. The
complexity gate used checkout Ruff 0.16.1; an initial attempt that resolved
ambient Ruff 0.17.4 was discarded as an invalid toolchain run.

The v0.0.3 tag retains the v0.0.2 catalog's 62 selectors. Current upstream
`main` has 65, adding `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. A temporary broad-scope trial of the first returned
60 `unassessed` informational findings and no precedence candidates.
Environment-boundary requires an exact consumer-owned setting/function/child
contract; the current source has no bounded contract ready for that policy.
The Euler selector targets a configured ZYX matrix formula that this consumer
does not implement. No new gate is ready to enable, and the project policy and
v0.0.2 pin remain unchanged.

Existing Alphus pain points were refreshed in the separate external ledger
v377. No new complaint ID was assigned: the trial's unassessed results are
captured as a gate-adoption limitation, not treated as a consumer defect.

Receipts: `build/alphus-v0.0.2/geometry-source-binding-final-resniff-20261206T205833Z/`
and `build/alphus-v0.0.3/geometry-source-binding-final-resniff-20261206T205833Z/`.

## Peer evidence source route re-sniff — 2026-12-06 21:33 UTC

The dependency remains pinned in `pyproject.toml` to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the active virtual environment
reports version 0.0.2 and the same exact VCS commit. All twelve configured
profiles completed with Python 3.11.18 and checkout Ruff 0.16.1. Findings
remain 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity warnings, and three initializer advisories; six
profiles had no findings.

The source/test policy map still has 201 owners, 358 relationships, and 153
unique test files. On this dirty checkout, its profile returned 203
informational findings: 202 unverified and one incomplete aggregate, with no
checked, missing, or excluded relationships. It does not establish
revision-bound coverage.

The refreshed v0.0.2 catalog has 62 selectors. Live refs are unchanged:
v0.0.3 remains `997e4641c25339dcf31a510c3122aa50f8309ef1` and upstream `main`
remains `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The latest main catalog
still has 65 selectors, with only `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` beyond the tagged catalog.
The prior consumer review remains applicable: none is ready to enable. No
project quality-gate policy changed.

The same reported pain points remain: 66 local-import errors without a
lazy-boundary classification, 44 runtime-type findings whose structured path
and line fields are null despite source coordinates in their messages, 53
source-family advisories that are not split mandates, and the
`Mapping[...] = Field(default_factory=dict)` classification at
`pin_connectivity_models.py:40`. The separate external complaint ledger
continues these as APL-KT-001, APL-KT-002, APL-KT-003, and APL-KT-007;
APL-KT-016, APL-KT-018, APL-KT-033, and APL-KT-038 remain carried. This
consumer-side peer source-binding repair produced no new Alphus complaint.
No upstream issue, pull request, or maintainer message was sent.

Receipt: `build/alphus-v0.0.2/peer-evidence-source-route-resniff-20261206T2133Z/`.

## Finding identity report validation re-sniff — 2026-12-06 22:00 UTC

The dev dependency is still Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the active environment reports
the same version and VCS commit. All twelve configured profiles completed on
the final code and source/test map. Runtime-types and python-style returned
findings (44 and 238 errors). Other profile counts are 53 source-family
advisories, 23 complexity warnings, and three initializer advisories. There
were no Pydantic-practices, input-contract, test-quality, module-role, CI, or
shared-utility findings. The 238 style findings contain 66 local imports, 154
legacy-Pydantic-field classifications, 15 mutable module constants, one
`os.path` finding, and two unslotted dataclasses. These are review findings;
the reported `default_factory=dict` case remains in the separate complaint
ledger without treating every legacy-field result as a false positive.

The source/test map now has 203 owners, 366 relationships, and 155 unique test
files. The dirty checkout produced 205 informational records: 204 unverified
relationships and one incomplete aggregate, with zero checked, missing, or
excluded. The result is not revision-bound coverage. Alphus reported three
initializer advisories and no physical file-size violation; no line-driven
split was made.

Fresh remote refs remain v0.0.3 tag
`997e4641c25339dcf31a510c3122aa50f8309ef1`, main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and release/v0.1.0
`d25ded12d33a07858a34a784b9d9e73631dd249a`. The v0.0.2 and v0.0.3 catalogs
remain at 62 selectors; main has 65, adding only `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. The argparse gate still
produces unassessed scopes in the earlier trial, environment-boundary lacks
consumer-authored setting and child contracts, and no configured source
matches the Euler ZYX matrix rule. No new gate is ready to enable and the v0.0.2
pin stays in place.

The finding identity fix closes a KiCad report-boundary gap, not an Alphus
defect. Complaint dispositions and pain-point history remain in the separate
external feedback ledger v379; this re-sniff justified no new complaint ID
and sent no upstream message. The report-consumer selection passed 221 tests
with two skips using the clean public KiCad-Test checkout; Ruff passed and
strict Pyright reported zero diagnostics. Exact native KiCad and full consumer
CI were not run.

Receipt: `build/alphus-v0.0.2/finding-identity-report-validation-resniff-20261206T2200Z/`.

## Peer coverage report assembly re-sniff — 2026-12-06 22:28 UTC

All twelve pinned v0.0.2 profiles completed after the peer coverage handoff
change, using Python 3.11 and checkout Ruff 0.16.1. The established totals
remain 44 runtime-type errors, 238 Python-style errors, 53 source-family
advisories, 23 complexity warnings, and three initializer advisories. Six
profiles are clear: Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication.

The first implementation used a runtime `isinstance` probe to recover typed
peer candidates from the base candidate collection; Alphus flagged that check.
The final implementation retains the scanner's typed peer-candidate subset in
the evaluation result and validates it against the candidate group. The final
runtime-types findings match the prior 44; no new finding remains in the
changed modules. The source/test map now declares 205 owners, 369 relationships,
and 156 unique test files. The dirty checkout returned 207 informational
records: 206 unverified and one incomplete aggregate, with no checked, missing,
or excluded relationships. This is not revision-bound coverage.

The installed and pinned dependency remains v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs are unchanged:
v0.0.3 is `997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and v0.0.3 catalogs
still have 62 selectors; `main` has 65, adding only `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. Their prior consumer-fit
reviews still apply, so no new gate is ready to enable and no thresholds
changed. No new Alphus complaint ID was established; the separate external
complaint ledger remains the home for upstream feedback.

The focused peer/report selection passed 121 tests. Ruff, strict Pyright,
`git diff --check`, and the routing-document markdown check passed. Full
consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/peer-coverage-report-assembly-resniff-20261206T2228Z/`.

## Current pin and gate re-sniff — 2026-12-06 22:44 UTC

The optional development dependency is still pinned in pyproject.toml to
Alphus v0.0.2 tag commit 3435f81aff7abac7716a5780d26319e8f314d61d, and the
installed distribution reports 0.0.2. No dependency change was needed. All
twelve configured profiles completed; their diagnostics exactly match the
22:28 UTC full run, with no added or removed findings.

Current totals are 44 runtime-type errors, 238 Python-style errors, 53
source-family advisories, 23 complexity warnings, and three initializer
advisories. Six profiles are clear: Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication.
The source/test profile reports 207 informational records: 206 unverified and
one incomplete aggregate. The map declares 205 owners, 369 relationships, and
156 unique test files. The dirty checkout does not provide revision-bound
coverage.

Live tag and branch refs are unchanged: v0.0.3 remains the latest published
tag; main is 8dd8d8e5285b538f6bfdaf8b824c341fd2513924, and release/v0.1.0 is
d25ded12d33a07858a34a784b9d9e73631dd249a. The v0.0.2 and v0.0.3 catalogs
remain at 62 selectors, while main has 65. Its only additional selectors are
argparse-precedence, environment-boundary, and euler-rotation-matrix. Their
previous consumer-fit reviews still apply. No new gate is ready to enable and
no profile policy changed.

Existing complaints and the default_factory/opaque-mapping pain points were
carried forward in the separate external feedback ledger v380. The full scan
did not add a complaint ID or send upstream contact. Full consumer CI and
exact native KiCad were not run.

Receipt: build/alphus-v0.0.2/active-architecture-current-resniff-20261206T224408Z/. Updated external
bundle: Alphus-Feedback-KiCad-Tooling-2026-12-06-v0.0.2-active-architecture-resniff-v380.zip.

## Report surface route and final post-change re-sniff — 2026-12-06 23:09 UTC

The development dependency remains pinned to Alphus v0.0.2 at tag commit
3435f81aff7abac7716a5780d26319e8f314d61d. All twelve profiles completed
after the CLI text-report change and test-helper typing update. Runtime-types,
python-style, Pydantic, input-contract, complexity, test-quality, module-role,
CI-workflow, shared-utility, and module-size results match the 22:44 scan.
Runtime types remain at 44 errors, Python style at 238, complexity at 23
warnings, and module-size candidates at three initializer advisories.

The source-family profile still reports the same 53 family identities, but
all 53 diagnostic strings differ. Its shared import-parse budget moved from
7,866,779 to 7,866,818 of 8,388,608 bytes, a 39-byte increase; the
design_lint_* family also reflects the renderer's added output line. This
reproduces the message-stability concern already tracked as APL-KT-003 and
does not establish 53 new architecture defects. The dirty source/test profile
now reports 208 information records (207 unverified, one incomplete); its map
contains 206 owners, 370 relationships, and 157 unique test files.

The route review found that JSON CLI and MCP responses retained the typed
DesignLintReport, while CLI text omitted each finding's rule mode. Text output
now prints mode beside disposition, and the existing CLI/MCP parity regression
checks it. The source/test map links that regression to the text renderer and
tool-surfaces.json records the output contract. One focused parity test passed;
Ruff, formatting, and strict Pyright over the touched modules passed. The
test's surface-registration check also passed. Full consumer CI and exact
native KiCad were not run.

Fresh refs remain unchanged: the latest tag is v0.0.3, main is
8dd8d8e5285b538f6bfdaf8b824c341fd2513924, and release/v0.1.0 is
d25ded12d33a07858a34a784b9d9e73631dd249a. Catalogs remain at 62 selectors on
v0.0.2 and v0.0.3 and 65 on main. The three main-only selectors remain
unready for this consumer; no gate or threshold changed.

The separate external complaint ledger is v381. APL-KT-003 gained fresh
message-churn evidence; no new complaint ID was assigned and no upstream
contact was sent.

Receipt: build/alphus-v0.0.2/design-lint-text-policy-mode-route-final-resniff-20261206T230905Z/.
Updated external bundle:
`Alphus-Feedback-KiCad-Tooling-2026-12-06-v0.0.2-design-lint-text-policy-mode-route-v381.zip`.

## Saved-report input route and final re-sniff — 2026-12-06 23:26 UTC

The installed development dependency remains Alphus v0.0.2 at tag commit
3435f81aff7abac7716a5780d26319e8f314d61d. All twelve configured profiles
completed on the saved-report input-limit change with the documented venv
PATH and Ruff 0.16.1. Runtime-types remains at 44 errors, Python style at 238,
source-family review at 53 advisories, complexity at 23 warnings, and
module-size candidates at three initializer advisories. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication are clear. The first wrapper attempt omitted the
venv PATH and selected host Ruff 0.17.4; that operational-failure receipt was
discarded and the full scan was repeated with the configured toolchain.

Compared with 23:09, runtime-types, Python style, Pydantic, input contracts,
complexity, test quality, module roles, CI workflows, shared utilities, and
module size are unchanged. The same 53 source-family identities remain and all
53 diagnostic strings changed as the shared import-parse budget moved from
7,866,818 to 7,867,310 of 8,388,608 bytes (+492). This is fresh evidence for
APL-KT-003, not 53 new architecture complaints. The source/test profile has
209 informational records (208 unverified, one incomplete; zero checked,
missing, or excluded). Its map now declares 207 owners, 372 source/test edges,
and 157 unique test files; the dirty checkout cannot provide revision-bound
coverage.

The v0.0.2 catalog remains at 62 selectors with no selector additions or
removals. Live remote refs are unchanged: v0.0.3 is
997e4641c25339dcf31a510c3122aa50f8309ef1, main is
8dd8d8e5285b538f6bfdaf8b824c341fd2513924, and release/v0.1.0 is
d25ded12d33a07858a34a784b9d9e73631dd249a. Main's three additional selectors
remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; their consumer-fit reviews remain unready. No gate or
profile threshold is newly enabled, and no complaint ID was added.

The report-reconciliation input now shares a typed 10 MiB baseline parser
between CLI and MCP. Oversized CLI input is bounded and rejected before native
inspection; focused unit/catalog tests passed (30), and CLI/MCP reconciliation
parity passed (4). Ruff, formatting, interpreter-aware strict Pyright, and
`git diff --check` passed. Full consumer CI and exact native KiCad were not
run. No upstream contact was sent.

Receipt: `build/alphus-v0.0.2/baseline-report-limit-final-resniff-20261206T2326Z/`.
Updated external bundle:
`Alphus-Feedback-KiCad-Tooling-2026-12-06-v0.0.2-baseline-report-input-route-v382.zip`.

## Typed reconciliation evidence digests and re-sniff — 2026-12-06 23:54 UTC

The development dependency and installed package remain pinned to Alphus
v0.0.2 at tag commit 3435f81aff7abac7716a5780d26319e8f314d61d, with Ruff
0.16.1. All twelve configured profiles completed. Runtime types remain at 44
errors, Python style at 238, source-family review at 53 advisories, complexity
at 23 warnings, and module-size candidates at three initializer advisories.
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication are clear. Source/test coverage
remains informational: 209 records (208 unverified, one incomplete; none
checked, missing, or excluded), with 207 owners, 372 relationships, and 157
unique test files. This dirty checkout does not establish revision-bound
coverage.

Compared with the 23:26 run, ten profile reports are byte-for-byte unchanged.
Python-style remains at 238 findings; two existing legacy-Pydantic field
messages moved with the reconciliation model edits, with no new rule or path.
All 53 source-family identities remain, while all 53 diagnostic messages
changed as the shared import-parse budget moved from 7,867,310 to 7,871,709 of
8,388,608 bytes (+4,399). The source-family inventory has no identity delta;
this diagnostic context change does not establish 53 new architecture findings.

The reconciliation report now emits typed, field-level evidence changes with
before/after SHA-256 digests, and the text CLI exposes those changes. Focused
reconciliation and architecture selections passed (51 and 39 tests), and
CLI/MCP reconciliation parity passed (4 tests) after setting the documented
external public template checkout. Ruff, formatting, interpreter-aware strict
Pyright, Markdown checks, and `git diff --check` passed. Full consumer CI and
exact native KiCad were not run.

The pinned v0.0.2 catalog remains at 62 selectors; v0.0.3 also has 62 and main
has 65. Live refs remain v0.0.2 at 3435f81aff7abac7716a5780d26319e8f314d61d,
v0.0.3 at 997e4641c25339dcf31a510c3122aa50f8309ef1, main at
8dd8d8e5285b538f6bfdaf8b824c341fd2513924, and release/v0.1.0 at
d25ded12d33a07858a34a784b9d9e73631dd249a. The three main-only selectors
(`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`)
remain unready for this consumer. No new gate or threshold was enabled. User
complaint and pain-point details remain in the external feedback bundle,
separate from this repository. No upstream contact was sent.

Receipt: `build/alphus-v0.0.2/design-lint-reconciliation-evidence-digest-resniff-20261206T235448Z/`.
Updated external bundle:
`Alphus-Feedback-KiCad-Tooling-2026-12-06-v0.0.2-typed-reconciliation-evidence-digests-v383.zip`.

## User-requested pin, complaint, and gate re-sniff — 2026-12-07 00:23 UTC

The development dependency is pinned to Alphus v0.0.2's exact commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata confirms the
same commit. All twelve configured profiles completed with Ruff 0.16.1 on
dirty HEAD `b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`. Every profile report is
byte-for-byte identical to the 23:54 UTC scan: 44 runtime-type errors, 238
Python-style errors, 53 source-family advisories, 23 complexity warnings,
three initializer advisories, and 209 source/test information records. The
source/test report remains 208 unverified and one incomplete, with no checked,
missing, or excluded relationships; this dirty checkout does not provide
revision-bound coverage.

The fresh v0.0.2 catalog has 62 selectors. Live remote refs still resolve
v0.0.2 to `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 to
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` to
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The reviewed v0.0.3 catalog also
has 62 selectors; `main` has 65, with only `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` beyond the tagged catalog.
Their consumer-fit reviews remain unready, so no gate or threshold was
enabled.

The separate external complaint ledger was refreshed with this scan. No new
complaint was added and no upstream contact was sent. Full consumer CI and
exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/user-requested-resniff-20261207T002336Z/`.
External complaint bundle (outside this repository):
`Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-user-requested-complaint-gate-resniff-v384.zip`.

## Architecture readback implementation re-sniff — 2026-12-07 01:01 UTC

All twelve configured profiles were rerun on dirty HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94` with the pinned Alphus v0.0.2
environment and Ruff 0.16.1. The selector catalog remains at 62. Counts stayed
at 44 runtime-type errors, 238 Python-style errors, 53 architecture advisories,
23 complexity warnings, and three initializer advisories. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication reported no findings.

The source-test profile now reports 213 informational records: 212 unverified
relationships and one incomplete summary, with no checked, missing, or
excluded relationships. Four newly declared source/test relationships for
the reconciliation readback remain unverified because their files are
modified or untracked in this checkout. Alphus emitted no new runtime, style,
complexity, or module-size finding for the readback modules, and no new
reconciliation-family architecture advisory.

The live Alphus refs are unchanged from the prior re-sniff. v0.0.2 still has
62 selectors; v0.0.3 has 62, and main has 65. The three additional main
selectors remain unready for this consumer, so no new gate or threshold was
enabled. No new Alphus complaint candidate emerged; complaint details remain
in the separate external ledger, which was not republished. Full consumer CI
and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/architecture-readback-resniff-20261207T010119Z/`.

## Final architecture readback and typed-projection re-sniff — 2026-12-07 01:14 UTC

The consumer remains configured and installed from Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profiles
completed with Ruff 0.16.1. Results: 44 runtime-type errors, 238 Python-style
errors, 53 architecture advisories, 23 complexity warnings, three initializer
advisories, and 214 source/test information records. Source/test coverage is
213 unverified relationships plus one incomplete aggregate; none are checked,
missing, or excluded. This dirty checkout does not establish revision-bound
coverage. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication remain clear.

Live refs remain v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and `release/v0.1.0` at
`d25ded12d33a07858a34a784b9d9e73631dd249a`. v0.0.2 and v0.0.3 remain at
62 selectors; main remains at 65 with the same three unready additions. No new
release-backed gate or threshold is ready to enable.

The CAN projection change adds an explicit local `TypedDict` contract while
preserving its stable serialized mapping. The external cumulative feedback
bundle v385 carries the user-requested complaint and pain-point ledger together
with the current scan evidence; those details remain outside this repository.
No new complaint ID was added and no upstream contact was sent. Full consumer CI
and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/final-architecture-resniff-20261207T011459Z/`.

## Typed LED report projection and corrected full re-sniff — 2026-12-07 01:37 UTC

The development dependency and installed package remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profiles
completed with Ruff 0.16.1 selected from the project virtual environment. The
final counts are 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity advisories, three initializer
advisories, and 215 source/test information records (214 unverified and one
incomplete; zero checked, missing, or excluded). This dirty checkout cannot
establish revision-bound coverage.

An initial runner invocation inherited ambient Ruff 0.17.4 and Alphus rejected
that backend version. The final scan was rerun with `.venv/bin` first on the
runner path, selecting the configured Ruff 0.16.1; all twelve final profile
reports completed.

`design_lint_led_current_candidate_evidence.py` now declares a typed contract
for all stable mapped-current report fields and adapts it to the established
generic finding-evidence map. The source/test relationship is recorded, but its
coverage remains unverified on this modified checkout. The final catalog still
contains 62 selectors. Live published refs are unchanged: v0.0.2 and v0.0.3
remain at 62 selectors; main remains at 65 with the same three unready
additions. No new gate or threshold is ready to enable.

The user-requested complaint/pain-point ledger and current scan evidence were
refreshed in external cumulative bundle v386 and remain outside this repository.
No new complaint ID was added and no upstream contact was sent. Focused
validation passed 20 LED behavior/architecture tests and four quality-gate
catalog tests. Ruff, formatting, and strict production Pyright passed. Full
consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/led-current-report-fields-final-resniff-20261207T013743Z/`.

## PCB required-fit projection and full v0.0.2 re-sniff — 2026-12-07 01:51 UTC

The development dependency remains Alphus v0.0.2 at exact tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the final run used Ruff 0.16.1
from `.venv/bin`. All twelve configured profiles completed. Counts: 44
runtime-type errors, 238 Python-style errors, 53 architecture advisories, 23
complexity advisories, three initializer advisories, and 216 source/test
information records (215 unverified and one incomplete; zero checked, missing,
or excluded). Coverage remains informational on this dirty checkout and is not
revision-bound.

The mapped PCB required-fitted-reference projector now declares separate typed
contracts for mismatch and blocked-coverage report fields, including the
optional named-variant pair. The updated source/test relationship appears in
the profile but remains unverified until a clean revision-bound run. The v0.0.2
catalog remains at 62 selectors. Live published refs and prior catalog
comparisons remain unchanged: v0.0.3 has 62 selectors and main has 65, with
its three extra selectors still unready. No new gate or threshold is ready to
enable.

Focused PCB behavior, variant, determinism, and architecture validation passed
24 tests; the quality-gate catalog suite passed four. Ruff, formatting, strict
production Pyright, and diff checks passed. The separate external complaint
bundle was refreshed; complaint details remain outside this repository. No new
complaint ID or upstream contact was added. Full consumer CI and exact native
KiCad were not run.

Receipt: `build/alphus-v0.0.2/pcb-required-fitted-report-fields-final-resniff-20261207T015146Z/`.

## User-requested v0.0.2 pin and live-gate re-sniff — 2026-12-07 02:00 UTC

The development dependency and installed distribution remain pinned to
Alphus v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh
catalog, plan, and run completed for all twelve configured profiles with Ruff
0.16.1 from `.venv/bin`. The semantic profile results match the 01:51 UTC scan:
44 runtime-type errors, 238 Python-style errors, 53 architecture advisories,
23 complexity advisories, three module-size advisories, and 216 source/test
information records (215 unverified and one incomplete). The expected
threshold exits are limited to runtime-types and python-style; every profile
plan completed successfully and the other profile runs returned zero.

Fresh live ref inspection found no version tag newer than the previously
reviewed v0.0.3 tag and no formal GitHub release.
v0.0.2 remains `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 remains
`997e4641c25339dcf31a510c3122aa50f8309ef1`, `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and `release/v0.1.0` remains
`d25ded12d33a07858a34a784b9d9e73631dd249a`. The catalog counts remain 62 for
v0.0.2 and v0.0.3, 65 for `main`, and 60 for `release/v0.1.0`. The three
main-only selectors (`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`) are unchanged and still unready for this consumer.
The reviewed `quality-gate/*` tags are already ancestors of the pinned v0.0.2
commit, so they do not identify a newer upstream revision to install. No new
gate or threshold is ready to enable.

No project quality-gate policy changed. The current profile outputs have no
semantic delta from the prior scan, so no new complaint candidate was added;
the cumulative complaint and pain-point bundle remains outside this repository
at v387. Full consumer CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/user-requested-current-tag-and-gate-resniff-20261207T0158Z/`.

## Crystal-network report-binding re-sniff — 2026-12-07 02:51 UTC

The dependency remains pinned in `pyproject.toml` and the active environment
to the exact v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`.
All twelve configured profile plans and runs completed with Ruff 0.16.1.
Counts are 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity advisories, three initializer advisories, and 221
source/test information records (220 unverified, one incomplete). The three
new source/test relationships are unverified because their source is in a
dirty checkout.

The scan includes three supported `Field(default_factory=dict)` assignments
from the crystal-network source model under Alphus' Python-style
`legacy-pydantic-fields` result. The Pydantic-practices profile remains clear.
This is additional evidence for existing external complaints APL-KT-007 and
APL-KT-016, kept separate in cumulative bundle v388. It does not create a new
complaint ID.

Live v0.0.2, v0.0.3, `main`, and `release/v0.1.0` refs remain unchanged from
the last catalog audit; selector counts remain 62, 62, 65, and 60. The same
three main-only selectors remain unready, so no gate or threshold is enabled.
The consumer policy is unchanged. No upstream issue, pull request, or message
was sent. Full CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.2/crystal-network-report-binding-resniff-20261207T0249Z/`. External
bundle:
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-crystal-network-report-binding-resniff-v388.zip`.

## Regulator-feedback report-binding re-sniff — 2026-12-07 03:30 UTC

The dependency remains pinned in `pyproject.toml` and the active environment
to the exact v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`.
All twelve configured profile plans and runs completed with Ruff 0.16.1.
Counts remain 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity advisories, three initializer advisories, and 225
source/test information records (224 unverified, one incomplete). No
source/test relationship is revision-verified on the dirty checkout.

The style report includes five regulator-feedback coverage fields using
`Field(default_factory=dict)` under `legacy pydantic fields`; the
Pydantic-practices profile reports zero findings. This is evidence for
existing external complaints APL-KT-007 and APL-KT-016, carried separately in
v389. No new complaint ID was created.

The live v0.0.2, v0.0.3, `main`, and `release/v0.1.0` refs remain unchanged.
The previously audited catalogs remain at 62, 62, 65, and 60 selectors. The
same three main-only selectors remain unready. No gate or threshold was
enabled and project policy did not change. Focused route validation passed 75
tests; Ruff, formatting, and strict Pyright across 1,489 production files
passed. Full pytest and exact native KiCad were not run. No upstream issue,
pull request, or maintainer message was sent.

Receipt: `build/alphus-v0.0.2/regulator-feedback-report-binding-final-resniff-20261207T0328Z/`.
External bundle:
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-regulator-feedback-report-binding-v389.zip`.

## Signal-divider route and v0.0.2 gate re-sniff — 2026-12-07 03:49 UTC

`pyproject.toml` and the active project environment both resolve Alphus v0.0.2
at tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The installed
distribution metadata records that exact VCS commit. All twelve configured
profile plans and runs completed with checkout Ruff 0.16.1. Results remain 44
runtime-type errors, 238 Python-style errors, 53 architecture advisories, 23
complexity advisories, and three module-initializer advisories. The source/test
profile now emits 228 informational findings (227 unverified relationships
and one incomplete aggregate); the dirty checkout does not establish
revision-bound coverage.

Four `legacy-pydantic-fields` findings point to supported mapping factories in
`signal_divider_models.py:35,36,39,48`. `pydantic-practices` remains clear and
the overall Python-style count is unchanged. This adds consumer evidence to
existing complaints APL-KT-007 and APL-KT-016 in the separate external bundle
v390. It does not create a new complaint ID or combine the classification
complaint with the user's distinct request for actionable default-versus-
factory guidance.

The fresh remote ref check found no version tag newer than v0.0.3: the live
refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and `release/v0.1.0`
`d25ded12d33a07858a34a784b9d9e73631dd249a`. Catalog counts remain 62, 62,
65, and 60 respectively. The three main-only selectors
(`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`)
remain unready for this consumer. No gate, threshold, or project policy was
changed. GitHub lists no formal release on its Alphus releases
page.

Focused route and architecture validation passed 60 tests. Ruff and formatting
passed; strict Pyright passed across 1,490 production files with zero
diagnostics, and `git diff --check` passed. Full consumer CI and exact native
KiCad were not run. No upstream issue, pull request, or maintainer message was
sent.

Receipt:
`build/alphus-v0.0.2/signal-divider-route-final-resniff-20261207T034848Z/`.
External complaint bundle v390:
`Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-signal-divider-route-resniff-v390.zip`
in `feedback-bundle/`.

## SA-08 — RC-filter route and current gate re-sniff (2026-12-07 04:30 UTC)

The checkout and active `.venv` remain pinned to Alphus v0.0.2 tag target
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profiles
and the pinned catalog completed with Python 3.11.18 and Ruff 0.16.1. The
catalog contains 62 selectors. Current results are 44 runtime-type errors,
238 Python-style errors, 53 architecture advisories, 23 complexity advisories,
three initializer advisories, and 232 source/test information findings (231
unverified relationships and one incomplete aggregate). Pydantic-practices,
input-contracts, test-quality, module-role-boundaries, CI-workflows, and
shared-utility-duplication report no findings. The source/test results cannot
establish revision-bound freshness while the checkout is dirty.

The current source/test map records 230 source owners, 429 edges, and 181
unique test modules. Its SHA-256 is
`184ef608b2b50ddac4cc1f4724e7a8e15a6dfe9cda769bcae449fe8a71f068ca`.

The fresh upstream catalog comparison remains 62 selectors for v0.0.2 and
v0.0.3, 65 for main, and 60 for `release/v0.1.0`. Main adds only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
these are absent from the pinned catalog. The current consumer policy also
fails validation against main and `release/v0.1.0`, so those moving or
unselected candidates are not ready to enable here. The two
`quality-gate/*` refs found on the remote predate v0.0.2 and do not expose the
catalog command. No newer version tag or formal GitHub release was found. No
gate, rollout mode, or enforcement threshold was changed.

The RC-filter `python-style` result adds another
`Field(default_factory=dict)` location at `rc_filter_models.py:41` to the
separate external Alphus feedback bundle v391. It is additional evidence for
an existing classification and user-guidance concern, not a new complaint ID.
No upstream issue, pull request, or maintainer message was sent.

Ninety focused RC-filter, report-evidence, marker, source-map, and quality
policy tests passed. Ruff and formatting passed; strict Pyright passed across
1,491 files with zero diagnostics; `git diff --check` passed. Full consumer CI
and exact native KiCad were not run.

Receipts:
`build/alphus-v0.0.2/rc-filter-route-full-resniff-20261207T0410Z/` and
`build/alphus-upstream-gate-resniff-20261207T0410Z/`.

## External-protection route final re-sniff — 2026-12-07 05:10 UTC

The development dependency and active environment resolve to Alphus v0.0.2,
commit `3435f81aff7abac7716a5780d26319e8f314d61d`, which is the live
`v0.0.2` tag target. The checkout continues to pin that exact commit hash for
repeatable installs.

All twelve configured profiles were planned and run with Python 3.11.18 and
Ruff 0.16.1. Final results are 44 runtime-type errors, 238 Python-style
errors, 53 architecture advisories, 23 complexity advisories, three
initializer advisories, and 237 source/test information findings (236
unverified relationships and one incomplete aggregate). Pydantic-practices,
input-contracts, test-quality, module-role-boundaries, CI-workflows, and
shared-utility-duplication remain clear. The source/test evidence cannot verify
relationships on this dirty checkout. The 234-owner map has 442 edges and 187
test modules; its SHA-256 is
`cdf9e59ed95092ac645a7d73a28971afaec05c35b05b99462292d4e12aeb6605`.

The final all-profile run used the checkout's `.venv/bin` first on `PATH`;
complexity reported the 23 existing advisories. No edited route file added a
runtime-type, Python-style, architecture, complexity, or module-size finding.
The Alphus complaint bundle remains external to this repository. This route
reproduced no new upstream complaint, so no complaint ID or bundle version was
added and no maintainer was contacted.

The live refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and `release/v0.1.0`
`d25ded12d33a07858a34a784b9d9e73631dd249a`. Catalogs remain at 62, 62, 65,
and 60 selectors. The three main-only selectors (`argparse-precedence`,
`environment-boundary`, `euler-rotation-matrix`) remain unready for this
consumer. No new gate or threshold was enabled.

The focused route and architecture selection passed 77 tests. Ruff,
formatting, strict Pyright, and `git diff --check` passed. Full consumer CI and
exact native KiCad were not run. Receipts are under
`build/alphus-v0.0.2/external-protection-route-final-resniff-20261207T051037Z/`.

## I2C map finding route re-sniff — 2026-12-07 05:28 UTC

The checkout remains pinned in `pyproject.toml` to Alphus commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The active `.venv` reports version
0.0.2 and the same direct VCS commit; the live `v0.0.2` tag still resolves to
that commit. Live `v0.0.3`, `main`, and `release/v0.1.0` refs also match the
prior gate comparison. The v0.0.2 catalog contains 62 selectors; the latest
main-only selectors remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. The existing comparison found no new gate ready to
enable, and the unchanged upstream refs mean that result remains current.

All twelve configured profiles were run with the pinned Ruff on
Python 3.11.18. Results: 44 runtime-type errors, 238 Python-style errors, 53
architecture warnings, 23 complexity warnings, three module-size advisories,
and 238 source/test information findings (237 unverified relationships and one
incomplete aggregate row). Pydantic-practices, input-contracts, test-quality,
module-role-boundaries, CI-workflows, and shared-utility duplication were
clear. Dirty or untracked files prevent the source/test profile from
establishing fresh execution evidence; its incomplete-row diagnostic also
explicitly means missing evidence, not proof that the test is absent. The new
I2C report validator and coordinator added no runtime-type, Python-style,
architecture, complexity, or module-size findings. Their two source/test
records are unverified because those files are modified or untracked in this
checkout. No new actionable Alphus complaint was reproduced on the changed
route, so the separate external feedback bundle was not changed.

The source/test map contains 235 owners, 445 edges, and 188 test modules; its
SHA-256 is `7b34746983ab43bbacd9a17c61cd8c59b7af132df7bfd4405608e3024e85fb8a`.
The focused I2C and architecture selection passed 45 tests. Ruff and formatting
passed, strict Pyright reported zero diagnostics, and `git diff --check`
passed. Full consumer CI and native KiCad were not run.

Receipt: `build/alphus-v0.0.2/i2c-address-report-binding-resniff-20261207T052439Z/`.
It includes the fresh profile results, installed dependency identity, source/test
map digest, and an upstream catalog comparison tied to the unchanged live refs.

## I2C unmapped-responder route and current gate re-sniff — 2026-12-07 06:10 UTC

The project and active environment remain pinned to the Alphus v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured
profile plans and runs completed with Python 3.11.18 and Ruff 0.16.1. Results
are 44 runtime-type errors, 239 Python-style errors, 53 architecture warnings,
23 complexity warnings, three module-size warnings, and 249 source/test
information findings (248 unverified and one incomplete). The dirty checkout
does not establish revision-bound source/test evidence. The source/test map
now declares 246 owners, 473 edges, and 194 test modules.

The only new Python-style finding is `legacy-pydantic-fields` on the I2C
coverage model's `Field(default_factory=I2cUnmappedResponderCoverage)` at line
204. The Pydantic-practices profile is clear. An initial dump/revalidation
advisory was removed by rebuilding the coverage report with explicit typed
fields. Complaint and pain-point discussion remains in the separate external
feedback bundle; the bundle was refreshed without creating a new complaint ID.

Live refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and release/v0.1.0
`d25ded12d33a07858a34a784b9d9e73631dd249a`. Their catalog counts remain 62,
62, 65, and 60. The three main-only selectors remain unready for this
consumer, so no new gate or threshold was enabled.

The focused I2C, report, and architecture selection passed 110 tests. Ruff,
formatting, Markdown checks, `git diff --check`, and strict Pyright passed;
Pyright reported zero diagnostics. Full consumer CI and exact native KiCad
were not run. No upstream issue, pull request, or maintainer message was sent.

Receipt: `build/alphus-v0.0.2/i2c-unmapped-responder-report-final-resniff-20261207T0610Z/`. External
cumulative feedback bundle (outside this repository):
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-i2c-unmapped-responder-report-resniff-v392.zip`.

## Digital peer-voltage report route and current gate re-sniff — 2026-12-07 07:07 UTC

The consumer remains pinned to Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the active `.venv` reports version
0.0.2 from that VCS commit. All twelve configured profile plans and runs
completed with Ruff 0.16.1. Counts are 44 runtime-type errors, 239
Python-style errors, 53 architecture warnings, 23 complexity warnings, three
module-size warnings, and 257 source/test information rows (256 unverified and
one incomplete). The complete Python-style finding identities match the
previous scan; line shifts from the current changes did not add or remove a
finding. The source/test profile is not revision-bound coverage on this dirty
checkout. The source/test map records 254 owners, 498 edges, and 199 test
modules.

The pinned v0.0.2 selector catalog remains at 62. Live `main` is now
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` and has 65 selectors; the only
additional selectors are `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. The latest upstream main commit adds the opt-in
argparse advisory. The upstream releases page currently lists no
formal release. The argparse trial against
`kicad_tooling/ci_hosted.py` returned an unassessed finding because parser
metadata is dynamic. The environment-boundary rule needs explicit setting to
child-process contracts; none are declared for this consumer. The Euler rule
targets configured ZYX Euler matrices, while this code uses quaternion-based
placement records and does not contain a configured matching formula. No new
gate is ready to enable under the pinned dependency.

The changed source produced no new stable Alphus finding identity, so the
separate external complaint bundle remains v392. No complaint entry, feedback
zip, upstream issue, pull request, or maintainer message was added or sent.
The corrected twelve-profile receipt and upstream catalog comparison are in
`build/alphus-v0.0.2/digital-peer-voltage-report-final-resniff-20261207T0710Z/`.

## Serial peer-reference report route and current gate re-sniff — 2026-12-07 07:44 UTC

The development dependency and `pyproject.toml` still resolve Alphus v0.0.2
tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured
profile plans and runs completed with Python 3.11.18 and Ruff 0.16.1. Results
remain at 44 runtime-type errors, 239 Python-style errors, 53 architecture
warnings, 23 complexity warnings, three module-size warnings, and 260
source/test information rows (259 unverified and one incomplete). Runtime-type,
style, complexity, policy, and module-size diagnostic identities match the
pre-change scan. All 53 advisory family names are unchanged; source-size and
import-count context reflects the new report owner. The dirty checkout does
not establish revision-bound coverage. The source/test map contains 257 owners,
507 edges, and 201 test modules.

The published v0.0.3 tag remains at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and its catalog has the same 62
selectors as v0.0.2. Current `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65 selectors. Its only extra
selectors are `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; none is ready to enable for this consumer. No gate or
threshold changed.

No new Alphus complaint candidate emerged and the separate consumer-feedback
bundle remains v392. The source/test configuration rejected the first scan
attempt because one source owner was duplicated; the source row was merged
into its existing entry and the successful scan ran after policy validation.
No upstream issue, pull request, or maintainer message was sent.

The focused serial report, source-compatibility, and architecture selection
passed 55 tests. Ruff passed for the changed Python owners, strict Pyright
reported zero diagnostics, and `git diff --check` passed. Full consumer CI and
exact native KiCad were not run. The receipt is
`build/alphus-v0.0.2/serial-peer-reference-report-final-resniff-20261207T0744Z/`.

## CAN peer-reference report route and current gate re-sniff — 2026-12-07 08:22 UTC

The checkout remains pinned to Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and the active environment's
installed direct URL matches that commit. All twelve profile plans and runs
completed with Python 3.11.18 and Ruff 0.16.1. Counts are unchanged for the
existing source findings: 44 runtime-type errors, 239 Python-style errors, 53
architecture warnings, 23 complexity warnings, and three module-size warnings.
The Pydantic-practices, input-contract, test-quality, module-role, CI-workflow,
and shared-utility profiles report no findings. Source/test coverage now has
264 information rows: 263 unverified relationships and one incomplete
aggregate. The declared map contains 261 source owners, 520 edges, and 203 test
modules. Its four CAN route sources are present, but the dirty checkout cannot
establish revision-bound execution evidence.

The first profile-only invocation resolved the system Ruff 0.17.4 and returned
an operational error against the configured 0.16.1 backend. No project policy
or dependency pin changed. The final twelve-profile scan placed `.venv/bin`
first on `PATH`, selected Ruff 0.16.1, and restored the prior 23 complexity
advisories.

The v0.0.3 tag remains at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; its catalog still has the same 62
selectors as the pinned v0.0.2 package. Live `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65 selectors. The three
main-only selectors remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; none is ready for this consumer. No gate or threshold
was enabled.

The Python-style and runtime-type finding identities match the prior scan; the
new report route adds no new Alphus complaint candidate. The external feedback
bundle remains v392. No complaint ID was added, and no upstream issue, pull
request, or maintainer message was sent.

The focused report, CAN behavior, compatibility, and architecture selection
passed 85 tests. Ruff check/format and scoped Pyright passed, and
`git diff --check` passed. Full consumer CI and exact native KiCad were not
run. Receipt:
`build/alphus-v0.0.2/can-peer-reference-report-final-resniff-20261207T0822Z/`.

## RS-485 peer-reference report route and current gate re-sniff — 2026-12-07 09:07 UTC

The checkout remains pinned and installed from Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve profile plans and runs
completed with Python 3.11.18 and Ruff 0.16.1. Counts are 44 runtime-type
errors, 239 Python-style errors, 53 architecture warnings, 23 complexity
warnings, and three module-size warnings. The Pydantic-practices,
input-contracts, test-quality, module-role, CI-workflow, and shared-utility
profiles report no findings. Source/test coverage reports 269 information
rows: 268 unverified relationships and one incomplete aggregate. Five new
RS-485 source owners are represented, but the dirty checkout cannot establish
revision-bound execution evidence. The map declares 266 source owners, 537
relationship edges, and 207 test modules.

Runtime-type, Python-style, complexity, and module-size diagnostic identities
match the 08:40 UTC pre-change scan. All 53 architecture family identities
match, but every diagnostic message changed as the selected source inventory
grew from 1,205 to 1,206 files. This adds current evidence to existing
source-family diagnostic volatility; it does not establish that any family
needs a module split or create 53 separate findings.

The pinned selector catalog has 62 entries. Live refs remain v0.0.2
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3
`997e4641c25339dcf31a510c3122aa50f8309ef1`, main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and release/v0.1.0
`d25ded12d33a07858a34a784b9d9e73631dd249a`. The v0.0.3 catalog still has 62
selectors; main still has 65. The three main-only selectors remain
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`,
and remain unready for this consumer. No gate or threshold was enabled.

No gate or threshold changed. Complaint evidence and any upstream feedback
request are maintained outside the KiCad repository.

The RS-485 source-row, report-compatibility, source/test map, marker, and policy
selection passed 107 focused tests. Ruff and formatting passed, scoped strict
Pyright reported zero diagnostics, and `git diff --check` passed. Full consumer
CI and exact native KiCad were not run. Receipt:
`build/alphus-v0.0.2/architecture-progress-final-resniff-20261207T090747Z/`.

## I2C/SPI peer-reference report route and current gate re-sniff — 2026-12-07 09:50 UTC

The checkout remains pinned and installed from the Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve profile plans and runs
completed against a stable 3,395-file Python inventory. The profiles report
45 runtime-type errors, 239 Python-style errors, 53 architecture warnings, 23
complexity warnings, and three module-size warnings. Pydantic-practices,
input-contracts, test-quality, module-role, CI-workflow, and shared-utility
profiles report no findings. Source/test coverage reports 276 informational
rows (275 unverified and one incomplete); its map declares 273 owners, 571
edges, and 211 test modules. The dirty checkout does not provide
revision-bound execution evidence.

Python-style, architecture-family, complexity, and module-size finding
identities match the previous scan. All 53 architecture warning messages
changed as the selected source inventory context changed. Runtime-types has
one net additional finding in `electrical_runner.py`. These profile counts are
review evidence, not a directive to split files by line count.

The pinned catalog and published v0.0.3 each contain 62 selectors. Live main
remains at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65 selectors. Its
three additional selectors remain `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`; none is ready to enable
for this consumer. No gate or threshold changed.

The I2C/SPI source-row, report-compatibility, source/test map, marker, and
architecture selection passed 104 focused tests. Ruff check/format and scoped
strict Pyright passed with zero diagnostics, and `git diff --check` passed.
Full consumer CI and exact native KiCad were not run. Receipt:
`build/alphus-v0.0.2/i2c-spi-peer-reference-report-verified-resniff-20261207T0950Z/`.

## Gate review snapshot (2026-12-07 10:41 UTC)

The project requirement and installed development package still resolve to
Alphus v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The
published v0.0.3 tag remains at `997e4641c25339dcf31a510c3122aa50f8309ef1`
with 62 selectors. Live `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65 selectors. Its three
additional selectors remain `argparse-precedence`, `environment-boundary`,
and `euler-rotation-matrix`; they are not in a published tag, so this consumer
cannot enable them while pinned to v0.0.2. No new released selector is ready
to enable, and no gate or threshold changed.

All twelve pinned profile plans and runs completed against a stable Python
inventory of 3,402 files using Ruff 0.16.1. Results are 49 runtime-type
errors, 239 Python-style errors, 53 architecture warnings, 23 complexity
warnings, three initializer warnings, and 284 source/test information rows
(283 source rows unverified and one incomplete aggregate). Six profiles are
clear: Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication. Runtime-types still
returns null structured `path` and `line` fields for all 49 findings even
though the source coordinate appears in each message; this refreshes APL-KT-002.

The 53 architecture family identities are unchanged from the 09:50 scan, but
all 53 message bodies changed as selected Python inventory context grew from
1,210 to 1,214 source files. This refreshes APL-KT-003; it does not establish
that any family needs splitting. Python-style remains at 239 findings, with
66 local-import findings. The unnecessary local import introduced in the USB
route was removed, returning that category to its prior count; this carries
forward APL-KT-001 rather than adding a new complaint. The new typed USB
source route itself has no remaining Alphus finding.

Source/test coverage remains informational on this dirty checkout: no
relationship was checked, and the 283 declared source rows are unverified.
This is not clean-revision coverage evidence. The exact focused route,
compatibility, source/test-map, and architecture selection passed 132 tests;
Ruff check/format passed and strict Pyright reported zero diagnostics. Full
consumer CI and exact native KiCad were not run. Complaint evidence stays in
the external ledger. Raw outputs are under
`build/alphus-v0.0.2/usb-peer-reference-report-route-final-resniff-20261207T1040Z/`.

## User-requested pin, profile, and tag re-sniff — 2026-12-07 11:00 UTC

The project dependency still pins Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed `.venv` metadata reports
the same version and VCS commit. All twelve configured profile plans and runs
completed with Ruff 0.16.1 against a stable 3,404-file Python inventory.
Counts are 49 runtime-type errors, 239 Python-style errors, 53 architecture
warnings, 23 complexity warnings, three initializer warnings, and 289
source/test information rows (288 unverified and one incomplete aggregate).
The source/test profile checked zero relationships on this dirty checkout.
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication reported zero findings. The touch-pad
report route adds no surviving Alphus diagnostic.

**Correction:** the exact v0.0.3 Git tag points to
`186323772564aab918a3519265b4043762f50200` and contains `test-layout`, making
63 catalog entries versus 62 in v0.0.2. The prior 10:41 UTC note incorrectly
reported 62 for v0.0.3. An isolated Python 3.11 install of that tag planned and
ran the gate against the current checkout. It returned 1,503 error-severity
findings: 1,274 `test-directory-unmirrored` and 229 `test-module-misplaced`.
The provisional profile exits successfully, but its source-mirroring rule
misclassifies behavior-organized suites, so the existing APL-KT-006 consumer-fit
complaint remains and the selector stays disabled.

GitHub's formal Releases page is empty; this comparison is about the existing
v0.0.3 tag rather than a published GitHub Release.

Current upstream `main` is `8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with 65
selectors. Its three selectors absent from the v0.0.3 tag are
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
none is in a version tag. No gate or threshold was enabled. APL-KT-001 remains
at 66 local-import findings, APL-KT-002 at 49 runtime-type findings with null
structured locations, and APL-KT-003 at the same 53 architecture families
whose messages changed with inventory context. No new complaint ID was opened.

Raw pinned profiles and catalog are in
`build/alphus-v0.0.2/user-requested-tag-gates-resniff-20261207T1100Z/`; the
isolated exact-tag test-layout trial is in
`build/alphus-v0.0.3/test-layout-current-20261207T1100Z/`. The external
complaint bundle is v396. Full consumer CI and exact native KiCad were not run.

## User-requested connector-route and live-tag re-sniff — 2026-12-07 12:30 UTC

The project requirement and installed `.venv` package both remain on Alphus
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve profile plans
and runs completed with Ruff 0.16.1 against 3,408 unique selected Python
paths. Counts are 51 runtime-type errors, 239 Python-style errors, 53
architecture warnings, 23 complexity warnings, three module-size warnings,
and 299 source/test coverage information rows (298 unverified and one
incomplete aggregate). The coverage profile checked zero relationships on
this dirty checkout. Six profiles remain clear: Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication.

The two route-local runtime-type findings are on an explicit
`Candidate | ConnectorAllOpenPeerPinCandidate` union. Strict Pyright accepts
it. Alphus v0.0.2's checker does not resolve package-relative imports in its
type facts; an absolute-import-only control produces no such findings. This
recurs APL-KT-018 and APL-KT-030, and refreshes APL-KT-002 because the profile
still returns null structured `path` and `line` fields for all 51 runtime
findings. The consumer keeps its established relative-import style; these are
upstream tool findings, not a missing annotation. No new complaint ID was
opened.

**Live tag correction:** `refs/tags/v0.0.3` now points to
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Its catalog has 62 selectors,
exactly the same set as the pinned v0.0.2 catalog; `test-layout` is absent from
both the catalog and tag source. The prior 1,503-finding test-layout trial
used the former v0.0.3 tag target
`186323772564aab918a3519265b4043762f50200`; that trial is retained as
historical evidence and no longer describes the current tag. This supersedes
the earlier v396 APL-KT-006 status for that gate. Live `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` with three untagged selectors:
`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No released selector is a fit to enable now, and no
gate or threshold changed.

The focused connector, coverage, report, and architecture selection passed
102 tests; Ruff check and format, scoped strict Pyright, and `git diff --check`
passed. Full consumer CI and exact native KiCad were not run. The cumulative
external Alphus complaint bundle is v397. Receipts are in
`build/alphus-v0.0.2/connector-peer-report-route-final-resniff-20261207T122615Z/`
and `build/alphus-v0.0.3-current-tag-resniff-20261207T120101Z/`.

## User-requested pin, profile, and gate re-sniff — 2026-12-07 12:48 UTC

`pyproject.toml` and installed `.venv` metadata still resolve to the v0.0.2
tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured
profile plans and runs completed with Python 3.11.18 and Ruff 0.16.1. Their
finding identities are unchanged from the 12:30 UTC scan: 51 runtime-type
errors, 239 Python-style errors, 53 architecture warnings, 23 complexity
warnings, three initializer advisories, and 299 source/test information rows.
The source/test profile checked zero relationships on this dirty checkout.
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication remain clear.

Live refs remain v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned v0.0.2 and current
v0.0.3 catalogs each contain 62 selectors. `main` still has three untagged
selectors: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new release-backed selector is ready to enable;
the consumer configuration and thresholds are unchanged.

The pinned `input-contracts` rule already includes its opt-in domain-mapping
review. Its `domain_mapping_types` and `domain_mapping_contracts` settings
require consumer-declared model names or exact boundary contracts. The current
production signatures contain no domain-model union with a generic JSON
mapping, and no exact mapping boundary is enabled from type syntax alone. No
new selector or broad mapping scope was added.

The external Alphus complaint bundle remains v397; this scan produced no new
complaint ID and no upstream issue, pull request, or maintainer message. Full
consumer CI and exact native KiCad were not run. Raw plans and reports are in
`build/alphus-v0.0.2/user-requested-pin-gates-resniff-20261207T1247Z/`.

## Connector peer-pin outlier route re-sniff — 2026-12-07 13:20 UTC

The pin remains Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profile
plans and runs completed with Python 3.11.18 and checkout Ruff 0.16.1. Counts
are 55 runtime-type errors, 239 Python-style errors, 53 architecture warnings,
23 complexity warnings, three initializer advisories, and 301 source/test
information rows. The source/test profile checked zero relationships because
this checkout is dirty; its rows are 300 unverified plus one incomplete
aggregate. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication remain clear. The
module-size profile retains its existing three initializer advisories; the
connector peer-pin model is 494 lines and remains below its architecture test
ceiling.

Four additional runtime-type sites appeared in the connector outlier route's
relative-import union narrowing. Strict project Pyright reports zero
diagnostics. These reproduce existing APL-KT-018 and APL-KT-030 checker
behavior; their null structured source coordinates again refresh APL-KT-002.
The route keeps the package's established relative imports. No new complaint
ID was opened. An initial profile attempt used system Ruff 0.17.4 and failed
the pinned complexity backend; that receipt is superseded by the corrected
run with `.venv/bin` first on `PATH`.

The v0.0.2 and current v0.0.3 catalogs remain at 62 selectors. Current
`main` has three untagged selectors; no new release-backed gate is ready to
enable, and no consumer gate or threshold changed. No upstream issue, pull
request, or maintainer message was sent. Raw profiles and the catalog are in
`build/alphus-v0.0.2/connector-peer-report-route-corrected-path-resniff-20261207T1328Z/`.
The separate cumulative complaint bundle is v398, with no new complaint ID.

## Connector numeric peer-open route re-sniff — 2026-12-07 14:06 UTC

`pyproject.toml`, installed metadata, and the live Alphus tag confirm the
v0.0.2 pin at `3435f81aff7abac7716a5780d26319e8f314d61d`. Live v0.0.3 remains
at `997e4641c25339dcf31a510c3122aa50f8309ef1`; `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. All twelve configured profile
plans and runs completed with Python 3.11.18 and the checkout's Ruff 0.16.1.
The pinned catalog contains 62 selectors. No new released gate was found or
enabled; previously reviewed main-only candidates remain unsuitable for the
pinned consumer configuration.

The fresh counts are 56 runtime-type errors, 239 Python-style errors, 53
architecture warnings, 23 complexity warnings, three module-size advisories,
and 302 source/test information records. The source/test profile checked zero
relationships: 301 mapped owners are unverified on this dirty checkout and
one aggregate is incomplete. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
remain clear. One redundant runtime narrowing check was removed since the
13:59 run, lowering that profile from 57 to 56 findings. The remaining
relative-import union diagnostics recur in existing consumer feedback; scoped
strict Pyright reports zero diagnostics. No new complaint ID was opened.
Detailed complaint tracking remains in the separate external bundle, revision
v399; no upstream issue, pull request, or maintainer message was sent.

Focused connector, report, and architecture tests passed 33 cases. Ruff
check/format and scoped Pyright passed. Full consumer CI and exact native
KiCad were not run. Raw plans, reports, and the pinned catalog are under
`build/alphus-v0.0.2/numeric-peer-open-route-confirmation-20261207T140602Z/`.

## Generic component-peer report route re-sniff — 2026-12-07 14:48 UTC

The editable install and `pyproject.toml` resolve Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The catalog still exposes 62
selectors. All twelve configured profiles planned and ran with the checkout's
Ruff 0.16.1. Runtime types reported 56 errors, Python style 239 errors,
architecture candidates 53 warnings, complexity candidates 23 warnings, and
module size three warnings. Source-test coverage returned 309 informational
records (308 unverified and one incomplete aggregate) because this checkout is
dirty. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication reported no findings.

The first draft of the peer candidate-count adapter added two runtime-type
findings. An explicit candidate union using canonical imports removed both;
the final profile returned to the previous 56 findings. The architecture
profile sees the 12-file `component_peer_pin_*` family as a low-confidence
source-family advisory. Its module sizes range from 37 to 476 lines, and the
warning does not identify a concrete ownership defect or justify another
split. No newly released gate is ready to enable, and no complaint ID was
opened. The separate external complaint archive remains at v399; no upstream
issue, PR, or maintainer message was sent.

The focused report and architecture selection passed 170 tests. Ruff passed
and scoped strict Pyright reported zero diagnostics. Full consumer CI and
exact native KiCad were not run. Catalog, plans, and profile receipts are under
`build/alphus-v0.0.2/component-peer-assignment-route-final-resniff-20261207T144804Z/`.

## Connector repeated-pin report route re-sniff — 2026-12-07 15:31 UTC

The installed development dependency and `pyproject.toml` remain pinned to
Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Live GitHub
refs still point to v0.0.3 commit
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` commit
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and v0.0.3 catalogs
both expose the same 62 selectors. Current `main` has 65 under its own config,
with only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` beyond the pinned catalog. None is a newly
release-backed gate ready to enable.

All twelve configured profile plans and runs completed with Python 3.11.18 and
checkout Ruff 0.16.1. Results are 56 runtime-type errors, 239 Python-style
errors, 53 architecture warnings, 23 complexity warnings, three module-size
advisories, and 309 source/test information rows (308 unverified and one
incomplete aggregate because the checkout is dirty). Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear.

The first repeated-pin candidate filter added one runtime-types warning.
Replacing the guard with an explicit `match` over the typed candidate union
preserved the runtime rejection and returned the final profile to 56 findings.
No new complaint ID was opened; the external complaint bundle is now v401 with
additional evidence for existing provisional APL-KT-037. No issue, pull
request, or maintainer message was sent. The connector
footprint source-family warning remains a low-confidence advisory and does not
justify a file split by itself.

The focused report, connector, and architecture selection passed 45 tests.
Ruff check/format, strict project Pyright, and `git diff --check` passed. Full
consumer CI and exact native KiCad were not run. All profile receipts are in
`build/alphus-v0.0.2/connector-repeated-pin-function-final-resniff-20261207T1531Z/`.

## Passive-return report route re-sniff — 2026-12-07 16:22 UTC

The development dependency remains pinned to the v0.0.2 tag target,
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed package metadata
matches it. Live refs still resolve v0.0.3 to
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` to
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog remains at 62
selectors and its SHA-256 matches the v0.0.3 catalog under the same consumer
config. Current main has 65 selectors, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
those selectors remain unreleased, and GitHub currently lists no formal
Alphus releases. No new gate is ready to enable.

All twelve configured profile plans and runs completed with Python 3.11.18 and
checkout Ruff 0.16.1. Results: 56 runtime-type errors, 239 Python-style
errors, 53 architecture warnings, 23 complexity warnings, three module-size
advisories, and 312 source-test information rows (311 unverified and one
incomplete because this checkout is dirty). Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear. The first scan of the passive-return
route added one runtime-type diagnostic for its candidate guard; changing that
guard to explicit typed `match` dispatch restored the previous 56-count
baseline.

The route now retains typed connector peer identity, inventory, passive return
role, net assignment, common-anchor, and reviewed peer-assignment evidence in
the report. Schema 28 requires those rows; schema 27 remains readable through
the count-compatible path. This records reviewer context without changing the
rule's default-off policy. The source/test map added the route and source
owners; the dirty checkout prevents revision-matched coverage conclusions.
The same 53 low-confidence architecture family warnings remain advisory; they
do not assess responsibility or establish file-splitting work.

The focused report, passive-return, architecture, and gate-catalog tests
passed 132 cases. Ruff check and formatting passed. Strict project Pyright and
the Windows/Python 3.11 Pyright lane each returned zero diagnostics. Full
consumer CI and exact native KiCad were not run. Detailed Alphus consumer
feedback and supporting receipts remain in the separate external bundle; no
issue, pull request, or maintainer message was sent.

Receipts are under
`build/alphus-v0.0.2/passive-return-report-route-final-resniff-20261207T162202Z/`.

## Named connector footprint-alias report route re-sniff — 2026-12-07 17:19 UTC

The dependency and installed metadata still resolve Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The v0.0.2 and v0.0.3 catalogs
both contain the same 62 selectors. Current main contains 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
these remain unreleased and are not ready to enable. No selector or gate
threshold changed.

All twelve configured profile plans and runs completed on Python 3.11.18 with
the checkout's Ruff 0.16.1 first on `PATH`. Results: runtime-types 56 errors,
python-style 238 errors, architecture-candidates 53 warnings,
complexity-candidates 23 warnings, module-size-candidates three advisories,
and source-test-coverage 320 informational records (319 unverified owners and
one incomplete aggregate; zero relationships checked because the checkout is
dirty). Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication reported no findings.

The route now retains typed evidence for five named connector footprint-alias
divergence rules through report schema 29. The first route scan found two
mutable module maps; both are now read-only, and the final Python-style report
has no finding for either map. Six runtime-type diagnostics remain in the
connector candidate-results module at revised line locations, with no count
increase; scoped strict Pyright reports zero diagnostics. The
`connector_footprint_named_*` source-family advisory now sees 11 modules,
including the two report owners. Its low-confidence output still does not
describe the scan-to-report capability route or establish a responsibility
problem, so no split follows from it. This adds evidence to provisional
APL-KT-037 in the separate external complaint bundle; no new complaint ID was
opened.

The focused report and architecture selection passed 142 tests; the separate
quality-gate catalog suite passed four. Ruff check, Ruff format, scoped strict
Pyright, and `git diff --check` passed. Full consumer CI and exact native
KiCad were not run. The external Alphus complaint bundle is v403; no issue,
pull request, or maintainer message was sent. The corrected receipt is
`build/alphus-v0.0.2/connector-named-footprint-divergence-corrected-path-resniff-20261207T171924Z/`.

## Named connector all-open report route re-sniff — 2026-12-07 18:06 UTC

The development dependency and installed metadata still resolve the v0.0.2 tag
target `3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh v0.0.2 catalog
contains the same 62 selectors as the prior scan. The twelve configured
profiles remain unchanged; no new gate surfaced and none is ready to enable.

All twelve plans and runs completed with Python 3.11.18 and checkout Ruff
0.16.1 on `PATH`. Results: runtime-types 56 errors, python-style 237 errors,
architecture-candidates 53 warnings, complexity-candidates 23 warnings,
module-size-candidates three advisories, and source-test-coverage 327
informational records (326 unverified and one incomplete aggregate; zero
relationships checked on this dirty tree). Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication returned no findings. The named all-open report
route now captures its scan evidence in typed source models and restores the
same four findings through the report path. The architecture profile still
describes `connector_footprint_named_*` as an 11-file family and the broader
`connector_footprint_*` family as 13 files; its import evidence remains
syntactic and does not decide capability ownership or responsibility.

Python-style decreased by one finding. Runtime-types stayed at 56; six
diagnostics relocated within the existing connector candidate-results module.
Scoped strict Pyright reported zero diagnostics for the route-related modules.
The focused report, connector, architecture, parity, marker, and catalog
selection passed 77 tests. Ruff check/format and scoped strict Pyright passed.
Full consumer CI and exact native KiCad were not run. All profile and catalog
receipts are under
`build/alphus-v0.0.2/named-all-open-report-route-resniff-20261207T1806Z/`.

## Generic connector peer-assignment divergence route re-sniff — 2026-12-07 18:48 UTC

The development dependency remains pinned to Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed distribution
metadata reports `0.0.2`. A fresh pinned catalog contains 62 selectors. The
live v0.0.3 and `main` refs remain at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. Their previously checked catalogs
remain 62 and 65 selectors respectively; the three main-only selectors are
still unreleased and none is ready to enable. GitHub currently lists no formal
Alphus releases. No selector or gate threshold changed.

All twelve configured profile plans and runs completed with Python 3.11.18 and
checkout Ruff 0.16.1 first on `PATH`. Results: runtime-types 56 errors,
python-style 237 errors, architecture-candidates 53 warnings,
complexity-candidates 23 warnings, module-size-candidates three advisories,
and source-test-coverage 329 informational rows (328 unverified and one
incomplete aggregate; zero relationships checked because the checkout is
dirty). Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication were clear. The
python-style report still contains 155 `legacy-pydantic-fields` findings, 113
on current lines using `Field(default_factory=...)`; this adds current evidence
to APL-KT-038. The architecture output still describes source families by
names and import edges without semantic capability-route ownership, adding
evidence to provisional APL-KT-037. No new complaint ID was opened.

The generic connector peer-assignment divergence report now preserves typed
source rows through schema 31 and validates the full restored finding; schema
30 remains count-compatible. Its first scan added one runtime-types report on
an `isinstance` union guard. The adapter now narrows that source with typed
pattern matching, and the final scan returned to the prior 56-error baseline.
The route remains review context and did not change the rule policy.

The report, schema, marker, and gate-catalog selection passed 119 tests; the
architecture-map contract selection passed four more, for 123 total. Ruff and
scoped strict Pyright passed. The separate model-owner architecture suite
reported three 500-line ceiling failures across two existing connector owners:
`connector_peer_pin_models.py` (580 lines) and
`connector_peer_pin_report_source_models.py` (519 lines). This is recorded as
an ownership review; no size-driven split was made. Full consumer CI and exact
native KiCad were not run. The separate external complaint bundle is v405; no
upstream issue, pull request, or maintainer message was sent.

Receipts are under
`build/alphus-v0.0.2/connector-peer-pin-divergence-report-route-final-resniff-20261207T1848Z/`.

## Schematic geometry report-count route re-sniff — 2026-12-07 19:24 UTC

The development dependency remains pinned and installed from the v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh pinned catalog has
62 selectors. Live v0.0.3 and `main` refs match the previous catalog review;
their catalogs remain at 62 and 65 selectors. GitHub currently lists no formal
releases, and no newly released gate is ready to enable.

All twelve configured profile plans and runs completed on Python 3.11.18. The
authoritative complexity run used checkout Ruff 0.16.1 first on `PATH`; an
initial attempt selected system Ruff 0.17.4 and is retained under
`build/alphus-v0.0.2/schematic-geometry-report-count-resniff-20261207T1913Z/`.
Final results: runtime-types 56 errors,
python-style 237 errors, architecture-candidates 53 warnings,
complexity-candidates 23 warnings, module-size-candidates three advisories,
and source-test-coverage 330 informational rows (329 unverified and one
incomplete aggregate; zero relationships checked because the checkout is
dirty). Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication were clear. The
scoped geometry report validator introduced no runtime-type or architecture
finding; overall Python-style findings remain at 237.

The report now reconciles scanned schematic geometry's aggregate candidate
count with serialized findings for the closed geometry-rule set. Disabled
coverage is excluded because its candidate count remains zero while rule-off
findings can still be visible. The focused report, schematic, catalog, and
architecture-map selection passed 29 tests; Ruff and scoped strict Pyright
passed. No report schema, rule policy, or gate threshold changed. The external
complaint bundle is v407 with follow-up evidence for APL-KT-037 and the current
APL-KT-038 count; no new complaint ID or upstream submission was made.

Receipt: `build/alphus-v0.0.2/schematic-geometry-report-count-final-resniff-20261207T1926Z/`.

## User-requested current-state re-sniff — 2026-12-07 19:35 UTC

The development pin and installed metadata still resolve Alphus v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The fresh catalog still has
62 selectors. All twelve configured profile plans and runs completed on
Python 3.11.18 with checkout Ruff 0.16.1 first on `PATH`.

Results are unchanged from the prior final scan: runtime-types 56 errors,
python-style 237 errors, architecture-candidates 53 warnings,
complexity-candidates 23 warnings, module-size-candidates three warnings, and
source-test-coverage 330 informational records (329 unverified and one
incomplete because this checkout is dirty). Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear. Every profile's finding records and
diagnostics match the prior final scan exactly; the two error-threshold exits
are findings, not scan failures.

Live v0.0.3 and `main` refs are unchanged. The v0.0.3 catalog remains at 62
selectors and `main` at 65; the three main-only selectors remain unreleased.
The `quality-gate/*` refs point to commits already in the v0.0.2 history. No
new version tag or gate is ready to enable, and no gate policy changed.

Receipt: `build/alphus-v0.0.2/user-current-resniff-20261207T193510Z/`.

## Component power-input source route re-sniff — 2026-12-07 20:23 UTC

The project pin and installed distribution both resolve Alphus v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the live tag is unchanged.
All twelve configured profile plans and runs completed on Python 3.11.18 with
checkout Ruff 0.16.1 first on `PATH`.

Results match the prior final scan's finding identities: runtime-types 56
errors, python-style 237 errors, architecture-candidates 53 warnings,
complexity-candidates 23 warnings, and module-size-candidates three
advisories. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication are clear. The
source/test profile reports 331 information rows (330 unverified, one
incomplete aggregate, zero checked on this dirty checkout). The policy map
declares 326 owners, 822 edges, and 258 unique test modules; the newly added
component candidate owner is present but remains unverified until a clean
revision is scanned.

The pinned catalog remains at 62 selectors; live refs for v0.0.3 and `main`
match the prior comparison, whose catalogs remain at 62 and 65. The three
main-only selectors remain unreleased and unready. No gate or threshold
changed. APL-KT-037 gains another route example; APL-KT-038 remains at 155
legacy-field findings, including 113 `Field(default_factory=...)` lines. No
new complaint ID was opened.

The component power-input divergence report now retains typed source rows and
requires them in schema 32 while preserving schema 31 compatibility. The first
resniff surfaced a local runtime-types warning in the candidate adapter; a
typed `match` fixed it, and final runtime-types findings exactly match the
prior scan. The focused route/schema/architecture selection passed 110 tests;
Ruff and strict project Pyright passed. Full consumer CI and exact native
KiCad were not run.

Receipt: `build/alphus-v0.0.2/component-peer-power-input-divergence-final-resniff-20261207T2019Z/`.

## SA-08 — same-voltage power-input route re-sniff and gate review — 2026-12-07 21:26 UTC

The development dependency remains pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed distribution metadata
resolves to the same commit. Live refs were checked: v0.0.3 is
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and v0.0.3 catalogs
both have 62 selectors; current `main` has 65, with three main-only selectors:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Those selectors are not released through the pinned/current tags. No newly
released gate or threshold change is ready to enable.

All twelve configured profile plans and runs completed on Python 3.11.18 with
checkout Ruff 0.16.1. The final findings are:

- `runtime-types`: 56 errors. All 56 have null structured `path` and `line`
  while the messages contain source coordinates; this refreshes APL-KT-002.
- `python-style`: 237 errors: 155 legacy Pydantic fields (113 on
  `Field(default_factory=...)` lines), 66 local imports, 13 mutable module
  constants, one `os.path` use, and two unslotted dataclasses. The supported
  default-factory classification refreshes APL-KT-007. One current example is
  `pin_connectivity_models.py:40`.
- `architecture-candidates`: 53 warning-level source-family candidates.
  The count remains stable, while candidate identities/messages change with
  the inventory; none establishes that a family should be split. This
  refreshes APL-KT-003.
- `complexity-candidates`: 23 warnings; `module-size-candidates`: three
  advisories.
- `source-test-coverage`: 337 information rows, of which 336 are unverified
  and one is an incomplete aggregate; zero were checked because the checkout
  is dirty. The current map declares 332 owners, 846 edges, and 262 unique
  test files.

Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication are clear. Pydantic practices has
zero findings, but that scan does not resolve APL-KT-016: the user's separate
request for one clear `default` versus `default_factory` decision path in the
guidance. No behavior probe of that documentation was run in this pass.

Comparison with the prior final receipt confirms runtime finding identities
and the complexity, module-size, and six clear-profile results. Python-style
has the same total with 22 current and 22 prior identity differences;
architecture has 53 current and 53 prior identity differences at the same
count. Source/test coverage grew from 331 to 337 rows as the map grew; the
dirty checkout leaves the relationships unverified. The initial pass exposed
one consumer runtime-type issue and three consumer style findings; these were
fixed before the final scan. The final totals above reflect the corrected
route. Error-threshold exits on the two findings profiles represent findings,
not failed scan execution.

The same-voltage component power-input report now retains native pin functions,
canonical function keys, assigned nets, and source netlist digest through
schema 33; schema 32 remains readable. Its focused selection passed 46 tests,
Ruff check/format passed, and strict project Pyright reported zero diagnostics.
This route did not change Alphus gate policy or electrical review policy.

The separate feedback archive is v399. It refreshes APL-KT-002, APL-KT-003, and APL-KT-007; no new
complaint ID was opened and no upstream issue, pull request, or maintainer message was sent. A prior
project note cited a v409 archive, but no v409 artifact was present on disk. The verified v398
archive and stage were preserved; v399 was built from the v398 stage and passed CRC, manifest, and
exact staged-member checks. The full archive remains outside the KiCad repository at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-power-input-function-context-resniff-v399.zip`.

Receipt: `build/alphus-v0.0.2/power-input-function-context-resniff-20261207T2051Z/`.

## Schematic geometry source-route re-sniff — 2026-12-07 22:09 UTC

The dependency remains pinned by immutable commit to the exact v0.0.2 tag
target, `3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata matches.
The live tag inventory has no newer semver tag than v0.0.3. The current v0.0.3
tag target is `997e4641c25339dcf31a510c3122aa50f8309ef1`. An older local v0.0.3
candidate environment resolves a previous tag target, so this comparison used a
fresh isolated install of the live target. The current v0.0.2 and v0.0.3
catalogs contain the same 62 selectors. Current `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` has 65, with three untagged
selectors: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. The two `quality-gate/*` refs are ancestors of the
pinned v0.0.2 commit. No newly released gate is ready to enable.

All twelve configured profile plans and runs completed with Python 3.11.18 and
Ruff 0.16.1. `runtime-types` reported 56 errors and `python-style` reported 237
errors; those profiles exited nonzero at their configured finding thresholds.
The other ten profile runs completed without threshold failures. Counts are 53
architecture warnings, 23 complexity warnings, three module-size advisories,
and 339 source/test information rows (338 unverified and one incomplete, zero
checked because this checkout is dirty). The six clear profiles remain
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication.

The 56 runtime-type findings have null structured `path` and `line` values,
while their message text carries source coordinates; identities exactly match
the prior scan. `python-style` still has 155 legacy Pydantic field findings,
including 113 on `Field(default_factory=...)` lines, alongside 66 local-import
findings, 13 mutable module constants, one `os.path` use, and two unslotted
dataclasses. Its category counts match the prior scan, though 16 line identities
shifted with source edits. The 53 architecture candidates retain the same
family names; their full messages change with source inventory context. These
remain review prompts and do not prescribe file splits. The two additional
source/test rows are unverified schematic geometry source modules; the dirty
checkout prevents coverage evidence from establishing current relationships.

This re-sniff refreshes APL-KT-002, APL-KT-003, and APL-KT-007 in the separate
external complaint ledger. The user's default-versus-default_factory guidance
request APL-KT-016 remains open; this scan did not behavior-probe the guidance.
The opaque-mapping coverage request APL-KT-033 remains open; this scan supplied
no opaque-mapping finding or new tagged general-purpose gate. No new complaint
ID was opened and no upstream issue, pull request, or maintainer message was
sent.

The schematic geometry report now carries typed, source-bound rows for all
eleven geometry finding families in schema 34 while preserving schema 33
compatibility. The focused report and architecture selection passed 177 tests;
Ruff and strict project Pyright passed. Full consumer CI and exact native
KiCad were not run. This is consumer architecture progress, not an Alphus
complaint.

The cumulative external feedback archive is v400. Raw plans, profile results, catalogs, tag refs,
and comparisons are in
`build/alphus-v0.0.2/schematic-geometry-source-route-resniff-20261207T2209Z/`. The separate bundle
is
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-schematic-geometry-source-route-resniff-v400.zip`
(SHA-256 `b6e96657eb8525fc0a5142c9dced83a31981430e81cc95c4a47faa45db4aec5f`).

## Gate re-sniff — I2C pull-up source route — 2026-12-07 23:13 UTC

The development requirement and installed metadata still resolve to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The live v0.0.3 tag
still points to `997e4641c25339dcf31a510c3122aa50f8309ef1`, and current `main`
still points to `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The v0.0.2 catalog
run reports 62 selectors. Fresh isolated catalogs collected in the same-turn
pre-change scan report 62 for v0.0.3 and 65 for `main`; the three `main`-only
selectors remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released gate is ready to enable.

All twelve pinned profile plans and runs completed on Python 3.11.18 with
Ruff 0.16.1. Results: 56 runtime-type errors, 237 Python-style errors, 53
architecture warnings, 23 complexity warnings, three module-size advisories,
and 344 source/test information rows (343 unverified and one incomplete, with
zero relationships checked on the dirty checkout). Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear. The two finding-profile threshold
exits are findings, not execution errors.

Compared with the 22:36 UTC baseline, runtime-type count and diagnostic
identities are unchanged. Python-style remains at 237 findings; 13 location
identities moved as report fields changed. The architecture profile retains
the same 53 family names, with descriptions reflecting the current source
inventory. These remain diagnostic and advisory gate results; they do not
direct module splits.

Detailed complaint IDs, evidence, and status remain in the separate Alphus
feedback ledger outside this repository. The bundle carries the refreshed
diagnostics and the still-open guidance/coverage questions. No new complaint
ID was opened and no upstream contact was made. The first attempted scan after
editing the source/test map was rejected because five mapping rows had been
placed under `module_roles`; the rows were moved into the coverage table, the
policy validated, and the authoritative scan above completed. This was a
consumer config mistake, not an Alphus product complaint.

The schema-35 I2C pull-up report route passed 94 focused tests. Ruff
check/format passed and project-configured strict Pyright reported zero
diagnostics. Full consumer CI and exact native KiCad were not run. This is
consumer architecture progress, not a new Alphus complaint.

Raw profile results and corrected config validation are under
`build/alphus-v0.0.2/i2c-pullup-report-source-final-resniff-20261207T231349Z/`.
The separate v401 feedback archive and checksum are recorded in the sibling
`alphus-feedback` directory. Its SHA-256 is
`ddcc243970c42c04b5a052512a491bf2e5f0765093b86f8021f968f4b3a94f3f`.

## Pin and gate re-sniff — 2026-12-07 23:28 UTC

`pyproject.toml` and the active `.venv` both resolve Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh run planned and ran all
twelve configured profiles against the current dirty checkout. Counts and
diagnostic identities exactly match the immediately prior scan: 56 runtime-type
errors, 237 Python-style errors, 53 architecture warnings, 23 complexity
warnings, three module-size advisories, and 344 source/test information rows.
The six clear profiles remain Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication. The two
error-threshold exits represent findings, not scan execution failures.

Live Alphus refs are unchanged: v0.0.3 remains
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and v0.0.3 catalogs
remain at 62 selectors. `main` has 65, with three untagged additions:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`. No
newly released gate is ready to enable; no selector or threshold changed.

The separate Alphus feedback ledger refreshed evidence for its existing structured-diagnostic,
source-family, Pydantic-label, and opaque-mapping coverage pain points. The `default` versus
`default_factory` guidance request remains open. No new complaint ID was opened and no upstream
contact was made. The current external archive is v402 at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-07-v0.0.2-user-requested-gate-resniff-v402.zip`
(SHA-256 `6d351157c8b0d4d4282aa67e53eee16fc3f5a9773eadc1275ae6b144c4d50da4`).

Raw plans, reports, pin metadata, and live refs are in
`build/alphus-v0.0.2/user-requested-gate-resniff-20261207T232803Z/`.

## Control-input report-source route and v0.0.2 re-sniff — 2026-12-08 00:11 UTC

The development pin and installed distribution remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The fresh catalog still has 62
selectors. Live v0.0.3 and `main` refs are unchanged from the previous
comparison: v0.0.3 has 62 selectors and `main` has 65, with only the three
unreleased candidates `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` added on `main`. No newly released gate is ready to
enable.

All twelve configured profile plans and runs completed on Python 3.11.18 with
Ruff 0.16.1 available on `PATH`. The counts are 54 runtime-type errors, 237
Python-style errors, 54 low-confidence architecture warnings, 23 complexity
warnings, three package-initializer architecture advisories, and 349
source/test information rows.
The source/test map contains 344 declared owners. Its profile reports 348
unverified items, zero missing relationships, zero checked relationships, and
one incomplete aggregate because this checkout is dirty. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication are clear. The source-family profile now includes a
`control_*` family; that warning is an inventory prompt and does not direct a split. The
`file-size` profile reported no physical-line-size findings. Its three
findings identify definitions in package initializers. The configured code
review limit is 1,500 physical lines, with a 2,000-line hard marker and a
100-line initializer limit.

Two runtime-type diagnostics present in v402 were removed after replacing the
corresponding `isinstance` branches in `design_lint_control_candidate_evidence.py`
with typed pattern matching; no new runtime-type identity appeared. The
Python-style count is unchanged, with 13 location identities shifted as
report fields changed. An initial scan without the project virtualenv on
`PATH` could not start the Ruff complexity backend; the verified run added
`.venv/bin` to `PATH` and completed with 23 warnings. The initial result is
classified as an environment setup issue.

The separate external ledger refreshed APL-KT-002, APL-KT-003, APL-KT-007,
and APL-KT-014. APL-KT-016 remains open and APL-KT-033 remains provisional;
neither was behavior-probed by this route. No new complaint ID was opened and
no upstream contact was made. The v403 bundle preserves v402 and passed its
CRC, member, and hash validation. Its SHA-256 is
`a2dabc3263791a65afe3b1c13d4ba20378335c7d6f9770beee5930bde9b96388`.

The schema-36 control-input source route passed 29 focused tests; Ruff
check/format passed and scoped strict Pyright reported zero diagnostics. Full
consumer CI and exact native KiCad were not run. Raw profile results, plans,
pin metadata, and live refs are in
`build/alphus-v0.0.2/control-input-report-source-route-verified-resniff-20261208T001132Z/`.

## Fresh v0.0.2 pin and gate re-sniff — 2026-12-08 00:30 UTC

The development dependency and installed distribution still resolve Alphus
v0.0.2 at the exact tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh run planned and ran all
twelve configured profiles on Python 3.11.18 with Ruff 0.16.1 on `PATH`.
Finding identities and counts match the 00:11 UTC receipt: 54 runtime-type
errors, 237 Python-style errors, 54 low-confidence source-family prompts, 23
complexity warnings, three package-initializer advisories, and 349 source/test
information rows. Six profiles have no findings; source-test coverage reports
information about revision freshness only (348 unverified rows, one incomplete
aggregate, and zero missing or checked relationships across 344 declared
owners). The two error-threshold exits are findings, not scan execution errors.

The `file-size` profile still reports no physical-line-size findings. Its
three advisories are package-initializer architecture findings. The consumer
policy remains 1,500 physical lines for review, 2,000 hard, and 100 for
initializers; these results do not call for line-count-driven module splits.

The pinned and live v0.0.3 catalogs remain at 62 selectors. The live v0.0.3
tag is `997e4641c25339dcf31a510c3122aa50f8309ef1`; current `main` is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` and adds only the three untagged
selectors `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released gate fits the current consumer needs,
so no gate or threshold changed and the v0.0.2 dependency remains pinned.

The separate external ledger refreshed APL-KT-002, APL-KT-003, APL-KT-007,
and APL-KT-014. APL-KT-016 remains open and APL-KT-033 remains provisional;
the scan did not behavior-check the default guidance or establish complete
opaque-mapping coverage. No new complaint ID or upstream contact. The
cumulative v404 bundle and checksum are in the sibling `alphus-feedback`
directory.

Raw plans, reports, pin metadata, and live refs are in
`build/alphus-v0.0.2/user-requested-gate-resniff-20261208T003044Z/`.

## Current-tree re-sniff — 2026-12-08 00:54 UTC

The development requirement remains pinned to Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and installed metadata matches.
All twelve configured profiles were planned and run against the current dirty
checkout on Python 3.11.18 with Ruff 0.16.1. Results retain the prior complaint
counts: 54 runtime-type errors, 237 Python-style errors, 54 low-confidence
source-family warnings, 23 complexity warnings, three package-initializer
advisories, and 349 source/test information rows. The source/test profile still
has 348 unverified rows and one incomplete aggregate across 344 declared
owners; this dirty checkout does not establish clean-revision coverage.

Finding identities did not increase. Python-style source coordinates moved
with the edited report models, and the architecture advisory text reflects
updated source inventory/import evidence; the set of 54 candidate families is
unchanged. The three main-only selectors remain
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Live refs are unchanged from the last catalog comparison, so no new released
gate is ready to enable. No threshold or profile changed.

The separate feedback ledger refreshes existing APL-KT-002, APL-KT-003,
APL-KT-007, and APL-KT-014 evidence. APL-KT-016 remains open and APL-KT-033
remains provisional. No new complaint ID or upstream contact. Raw results,
plans, pin metadata, and refs are under
`build/alphus-v0.0.2/user-requested-resniff-20261208T005407Z/`.
The cumulative v405 feedback archive is outside this repository at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-user-requested-resniff-v405.zip`
(SHA-256 `22157140dd3435b17ce0b5fbe059d6c8bec63fe852f0c94388f3ce84f34f0007`).

## Mapped power-path source route re-sniff — 2026-12-08 01:31 UTC

The development dependency and installed distribution still resolve Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`, matching the live
tag. All twelve configured profiles were planned and run with the project
virtualenv first on `PATH`, using Python 3.11.18 and Ruff 0.16.1. An initial
attempt inherited system Ruff 0.17.4 and was discarded after Alphus correctly
rejected the complexity profile's backend version; that was local command
resolution, not an Alphus complaint.

The final scan reports 54 runtime-type errors, 237 Python-style errors, 54
low-confidence architecture/source-family warnings, 23 complexity warnings,
three package-initializer architecture advisories, and 353 source/test
information rows. Normalized diagnostic identities match the preceding scan:
no additions or removals in runtime types, Python style, source-family
candidates, complexity, or module-size advisories. The three module-size
advisories still identify package initializer definitions; physical-line-size
findings remain zero. The configured 1,500-line review limit, 2,000-line hard
marker, and 100-line initializer limit did not change.

The source/test profile reports 352 unverified rows and one incomplete
aggregate, with zero checked or missing relationships. The source/test map
contains 348 source owners, 919 edges, and 271 unique test files. Four source
owners were added for the mapped power-path report route; this is expected
coverage-map growth. The dirty checkout prevents revision-bound freshness and
does not establish missing tests. Pydantic practices, input contracts, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
remain clear.

Live refs remain unchanged: v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The released catalogs each have 62
selectors; `main` has 65 and the same three unreleased candidates:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
No newly released gate is ready to enable, so no gate, threshold, or profile
changed.

APL-KT-002, -003, -007, and -014 received fresh evidence. APL-KT-016 remains
open and APL-KT-033 remains provisional; this route does not test the
`default`/`default_factory` decision path or establish broad opaque-mapping
gate coverage. No new complaint ID or upstream contact. Raw profile results,
plans, pin metadata, live refs, and identity comparisons are under
`build/alphus-v0.0.2/mapped-power-path-final-resniff-20261208T013113Z/`.
The cumulative v406 archive is in the sibling `alphus-feedback` directory
(SHA-256 `10221ac2f2ab4234a413630d9d7a3d676303df2ff411e6f4536addbacc3daae0`).

## Connector return-distribution replay re-sniff — 2026-12-08 01:50 UTC

The development dependency and installed distribution remain pinned to
Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve
configured profile plans and runs completed with Python 3.11.18 and Ruff
0.16.1 from the project virtualenv.

The scan remains at 54 runtime-type errors, 237 Python-style errors, 54
low-confidence source-family warnings, 23 complexity warnings, three
package-initializer advisories, and 353 source/test information rows. All
normalized diagnostic identities match v406. There are no physical line-size
findings; the 1,500-line review, 2,000-line hard, and 100-line initializer
limits remain unchanged. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication remain
clear.

The source/test map remains at 348 owners and 271 unique test files; the new
architecture regression adds one edge, for 920 total. The profile reports 352
unverified rows and one incomplete aggregate, with zero checked or missing
relationships. This is dirty-checkout freshness information, not evidence of
missing tests.

Live v0.0.2, v0.0.3, and `main` refs and selector catalogs remain unchanged:
62 selectors in each release, 65 on `main`, and the same three unreleased
candidates `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No newly released gate is ready to enable. APL-KT-002,
-003, -007, and -014 received refreshed evidence; APL-KT-016 remains open and
APL-KT-033 remains provisional. No new complaint ID or upstream contact.

Raw profile plans and results are under
`build/alphus-v0.0.2/return-distribution-final-resniff-20261208T015036Z/`.
The separate cumulative v407 archive is in the sibling `alphus-feedback`
directory (SHA-256
`567fd75d9f88f99117bcce2259d615abb63f6fcf3fce4e6a97ba4f803607b6a5`).

## Component-peer unconnected-pin report re-sniff — 2026-12-08 02:34 UTC

The consumer requirement, installed Alphus distribution, and live `v0.0.2`
tag still resolve to `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve
configured profiles were planned and run with Python 3.11.18 and Ruff 0.16.1.
The final profile counts match the prior scan: 54 runtime-type errors, 237
Python-style errors, 54 source-family warnings, 23 complexity warnings, three
package-initializer advisories, and 353 informational source/test records.
All normalized diagnostic identities match the prior receipt. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflow
reuse, and shared-utility duplication remain clear.

The first route scan temporarily introduced one runtime-type finding at
`component_peer_pin_candidate_types.py:80`: its class-pattern match narrowed a
broad candidate input without listing the matched candidate type in the
declared union. Alphus surfaced it; the input union now explicitly includes
`UnconnectedPeerPinCandidate`. The corrected scan returned to the baseline 54
findings with no normalized identity additions or removals. This follow-up
refreshes the existing APL-KT-002 coordinate complaint in the separate
feedback ledger; it adds no new complaint ID.

The source/test map has 348 owners, 931 source/test edges, and 272 unique test
files. These are declared relationships in a dirty checkout, not evidence of
clean-revision execution. The file-size profile still has three package
initializer advisories and no physical line-size findings. Existing 1,500-line
review and 2,000-line hard thresholds remain unchanged; no module was split to
address size.

Live refs are unchanged: the v0.0.2 and v0.0.3 releases each expose 62
selectors; `main` exposes 65, with only `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` beyond the released
catalog. No newly released gate is ready to enable. APL-KT-016 remains open
for the separate `default`/`default_factory` guidance request; APL-KT-033
remains provisional for opaque-mapping gate coverage. No upstream contact was
made.

The full live tag listing also contains `quality-gate/alphus-quality-closure`
and `quality-gate/module-role-assignments`. Both tagged commits are ancestors
of v0.0.3, so they do not add a gate beyond the released catalog.

The focused report and architecture selection passed 183 tests. Ruff and
project-configured strict Pyright passed (1,534 files analyzed, zero
diagnostics). An initial broad selection exposed a stale route-order
expectation for the existing power-path validator; its expected route list
was updated, after which all 183 tests passed. The separate interface suite's
existing 580-line connector-model size assertion remains untouched. Full
consumer CI and exact native KiCad were not run.

Raw plans and results are under
`build/alphus-v0.0.2/component-peer-unconnected-final-resniff-20261208T023434Z/`. The cumulative
complaint bundle remains outside this repository at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-component-peer-unconnected-final-resniff-v408.zip`
(SHA-256 `467e23b5f3c07c65d5492b734a72a9a1e1ecffc55219a5062e765635ef1e253b`).

## STM32 report projection re-sniff — 2026-12-08 03:01 UTC

The development requirement and installed distribution still resolve to the
live v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve
configured profile plans and runs completed with Python 3.11.18 and Ruff
0.16.1. The two exit-code-1 profiles reached their existing error thresholds:
runtime-types reported 54 errors and python-style reported 237. The other ten
profiles exited zero; six had no findings.

The counts are 54 runtime-type errors, 237 Python-style errors, 54
low-confidence source-family warnings, 23 complexity warnings, three
package-initializer advisories, and 356 informational source/test rows. All 54
runtime-type findings again have null structured `path` and `line` fields, so
APL-KT-002 remains reproducible. Python-style count is unchanged; 20
legacy-Pydantic finding coordinates moved because the report model changed.
Family-warning count is unchanged while messages reflect the expanded source
inventory. These remain advisory evidence, not directions to split files.

The source/test map now declares 351 owners, 941 edges, and 273 unique tests.
The profile reports 355 unverified relationships, zero missing, and one
incomplete aggregate because this checkout is dirty. It does not establish
clean-revision test execution. The physical file-size count remains zero;
three initializer advisories remain. The configured 1,500-line review, 2,000
hard, and 100-line initializer thresholds are unchanged. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear.

The pinned catalog and live v0.0.3 tag each have 62 selectors. Current `main`
has 65, with the same three unreleased additions: `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. The `release/v0.1.0`
reference is an untagged branch. The two non-semver quality-gate tags remain
ancestors of v0.0.3. No newly released gate is ready to enable.

APL-KT-002, -003, -007, and -014 receive refreshed evidence. APL-KT-016 remains open because this
scan does not test whether the `default` versus `default_factory` guidance is clear. APL-KT-033
remains provisional because no general opaque-mapping gate or coverage evidence was established. No
new complaint ID was opened and no upstream contact was made. The separate cumulative feedback
bundle is v409 at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-stm32-report-projection-resniff-v409.zip`
(SHA-256 `85db80fdb131f232f1e3de092d8a576bbf30ebe6b7c3dc91ec3b3789e6c4d156`).

Raw plans and results are under
`build/alphus-v0.0.2/stm32-report-projection-resniff-20261208T0301Z/`.

## Power-sequence report replay re-sniff — 2026-12-08 04:05 UTC

The optional development dependency remains pinned to the exact v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the installed distribution
is 0.0.2 and the live tag still resolves to that commit. All twelve profile
plans exited zero. The runtime-types and python-style runs reached their
configured error thresholds (54 and 237 findings); the other ten profile runs
exited zero.

The final counts are 54 runtime-type errors, 237 Python-style errors, 54
low-confidence source-family warnings, 23 complexity warnings, three
initializer advisories, and 367 informational source/test rows. Runtime-type
identities match v409 exactly, and all 54 finding objects still have null
structured `path` and `line` values while their messages embed source
coordinates. Python-style count is unchanged with 24 line-coordinate identity
moves. The 155 legacy-Pydantic findings include 113 `default_factory` lines;
the other categories remain 66 local imports, 13 mutable module constants,
one `os.path` use, and two unslotted dataclasses. The 54 source-family messages
reflect the expanded inventory and remain review prompts, not split requests.
Module-size reports still contain no physical-line-size findings; the three
advisories are package initializer findings, and the 1,500-line review,
2,000-line hard, and 100-line initializer thresholds are unchanged.

The source/test map now declares 359 owners, 978 edges, and 277 unique test
files. Its 367 informational rows comprise 366 unverified relationships and
one incomplete aggregate: zero relationships were checked because the
checkout is dirty. This is not clean-revision execution evidence. Six profiles
remain clear: Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication.

The live v0.0.2, v0.0.3, and `main` refs remain at their prior commits. The
released catalogs still have 62 selectors each; `main` has 65 with the same
unreleased `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` candidates. All 83 live branch/tag refs match the
previous re-sniff, including the existing quality-gate tags. No new released
gate is available to enable.

The first scan of the new route added two runtime-type findings at imported
candidate/evidence checks. The types were explicitly declared, but the
v0.0.2 analyzer did not resolve their package-relative imports. The source
route now states both unions at the boundary and uses absolute imports for
those checked types; it relies on the candidate model's declared union instead
of repeating a runtime check that strict Pyright identifies as unnecessary.
The corrected final scan returned to 54 findings with no added or removed
runtime-type identities. This reproduces existing APL-KT-018 and APL-KT-030,
and refreshes APL-KT-002; it adds no complaint ID. APL-KT-003, -007, and -014
also receive refreshed evidence. APL-KT-016 remains open for the separate
`default` versus `default_factory` guidance request; APL-KT-033 remains
provisional because this scan does not establish general opaque-mapping gate
coverage. No upstream contact was made.

The focused report and architecture selection passed 237 tests. Targeted Ruff and project-configured
strict Pyright passed. Full consumer CI and exact native KiCad were not run. Raw plans and reports
are under `build/alphus-v0.0.2/power-sequence-report-source-route-final-resniff-20261208T040535Z/`.
The cumulative feedback archive v410 is separate from this repository at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-power-sequence-report-source-replay-resniff-v410.zip`
(SHA-256 `356b53ef094afe3c9f8e4cf461925810e542630962089a9653bdf2c26d8032e9`). It preserves all 7,330
v409 archive members and adds 98 v410 evidence members (7,428 total); the ZIP CRC check passed.

## User-requested pinned re-sniff and release-catalog check — 2026-12-08 04:17 UTC

`pyproject.toml` still pins Alphus to v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and the installed development
distribution reports 0.0.2. All twelve configured profile plans and runs
were repeated on `b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`. The
runtime-types and python-style runs reached their existing error thresholds
(54 and 237); the other ten profile runs exited zero.

Finding identities and counts exactly match the final v410 scan: 54
runtime-type errors, 237 Python-style errors, 54 low-confidence source-family
warnings, 23 complexity warnings, three initializer advisories, and 367
source/test information rows. The six profiles for Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication remain clear. Runtime-type findings still have null
structured `path` and `line` values, refreshing APL-KT-002. The source/test
profile reports 366 unverified relationships and one incomplete aggregate;
zero relationships were checked because this checkout is dirty. It is not
clean-revision execution evidence.

The live v0.0.2 and v0.0.3 catalogs each contain the same 62 selectors. Current
`main` has 65, adding only the unreleased `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` selectors. None adds
general opaque-mapping coverage, and no newly released selector is ready to
enable. Keep the v0.0.2 pin and current profile thresholds. APL-KT-016 remains
open because this scan does not behavior-test the `default` versus
`default_factory` guidance; APL-KT-033 remains provisional because zero
findings do not establish opaque-mapping gate coverage. No complaint ID was
opened and no upstream contact was made.

Raw plans, reports, catalogs, and live-ref evidence are under
`build/alphus-v0.0.2/user-requested-resniff-20261208T041704Z/`. The cumulative
external ledger is
`feedback-bundle/ALPHUS-COMPLAINT-LEDGER-v411.md`.
The v411 feedback archive is
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-user-requested-resniff-v411.zip`
(SHA-256
`59f08938fb04ebd09cde0a0bc7763e6a36fd1f6600c652b1abf2609d55600253`). It
preserves all 7,428 v410 members and adds 63 evidence members (7,491 total);
the ZIP CRC check passed.

## v412 — regulator report replay and corrected pinned re-sniff (2026-12-08 05:01 UTC)

The KiCad consumer added schema-41 replay for regulator-feedback findings.
The first scan invocation selected system Ruff 0.17.4 for Alphus's complexity
step, which the pinned profile rejected. That invocation is retained only as
environment-diagnosis evidence. The authoritative rerun put the project venv
first on `PATH` and used Ruff 0.16.1. All twelve profile plans and runs
completed on KiCad-Tooling HEAD `b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`.

The runtime-types and python-style profiles again reached their configured
thresholds with 54 and 237 findings. Their diagnostic identities exactly match
v411. The other ten runs exited zero. The 54 low-confidence source-family
warnings, 23 complexity warnings, and three initializer advisories remain
unchanged in count. Source-family diagnostic text changed with the expanded
source inventory and still does not establish module splits.

- **APL-KT-002 — structured diagnostic coordinates:** the same 54 runtime-type findings remain;
  structured path and line coordinates are still absent.
- **APL-KT-003 — source-family prompts:** 54 review candidates remain. Changed family context
  reflects the larger inventory and is not a split recommendation.
- **APL-KT-007 — Python style and Pydantic:** 237 findings remain with identities unchanged;
  default versus default_factory guidance has not been behavior-tested.
- **APL-KT-014 — module-size scope:** there are no physical-line-size findings and three
  package-initializer advisories. The consumer's review, hard, and initializer limits did not
  change.
- **APL-KT-016 — default guidance:** remains open; static findings do not show whether
  contributor-facing guidance is actionable.
- **APL-KT-018 / APL-KT-030 — imported union resolution:** the final runtime profile remains at
  the v411 identity set after explicit boundary unions and absolute imports. This does not
  establish analyzer support for relative imports or imported TypeAlias unions.
- **APL-KT-033 — opaque mappings:** remains provisional. No general opaque-mapping selector or
  completeness evidence was established.

The source/test profile reports 368 informational rows: 367 unverified and one
incomplete, with zero missing or checked relationships. The current map has
359 owners, 981 edges, and 277 unique test files. These relationships remain
unverified because the checkout is dirty; this is not missing-test evidence.

The dependency remains pinned to the exact v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and the installed distribution is
0.0.2. Live refs confirm v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, main at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, and the untagged
`release/v0.1.0` branch at `d25ded12d33a07858a34a784b9d9e73631dd249a`.
The v0.0.2 and v0.0.3 catalogs still contain 62 selectors each. Current main
has 65, with only the same three untagged additions: `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. No v0.0.4 tag exists and
no newly tagged selector is ready to enable. No gate or threshold changed.

The focused report and architecture selection passed 296 tests. Ruff check and
format passed; project-configured strict Pyright reported zero diagnostics
using the CI interpreter argument. Full consumer CI and exact native KiCad
were not run. No complaint ID was added, and no upstream contact was made.

Raw plans, profile results, catalogs, refs, and Pyright JSON are under
`build/alphus-v0.0.2/architecture-regulator-report-resniff-path-corrected-20261208T050125Z/`.
The cumulative external ledger is
`feedback-bundle/ALPHUS-COMPLAINT-LEDGER-v412.md`;
the matching v412 feedback archive is stored at:

~~~text
feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-regulator-report-projection-resniff-v412.zip
~~~

The archive's SHA-256 and ZIP integrity result are recorded in its adjacent
`v412-validation-final-20261208T050125Z.txt` sidecar.

## v413 — schema-42 signal-divider report replay re-sniff (2026-12-08 05:32 UTC)

The consumer added full signal-divider finding replay at report schema 42. The
fresh pinned Alphus v0.0.2 scan completed all twelve profile plans and runs
with the development Ruff 0.16.1 first on `PATH`. Runtime-types and
python-style remain at 54 and 237 findings with identities unchanged from
v412; the other ten runs exited zero. The 54 source-family warnings, 23
complexity warnings, and three initializer advisories remain. No physical
line-size finding appeared.

APL-KT-002, -003, -007, and -014 receive refreshed evidence. The 237
Python-style findings retain their five categories: 155 legacy Pydantic fields,
66 local imports, 13 mutable module constants, one `os.path` use, and two
unslotted dataclasses. APL-KT-016 remains open because static output does not
test the default versus default_factory guidance. APL-KT-018/-030 identities
are unchanged, and APL-KT-033 remains provisional; this scan provides no
general opaque-mapping coverage. No complaint ID was added.

The source/test profile again reports 367 unverified relationships and one
incomplete aggregate. The map remains at 359 owners, 981 edges, and 277 unique
test files; dirty-checkout status prevents freshness claims. Live remote refs
remain unchanged: v0.0.2 and v0.0.3 are the released tags, with 62 selectors
each; main still has the same three untagged candidates. No v0.0.4 tag or new
released gate is available, so no gate or threshold was enabled.

The focused report and architecture selection passed 201 tests. Ruff check and
format passed, strict Pyright reported zero diagnostics, and `git diff --check`
passed. Full consumer CI and exact native KiCad were not run. Raw plans, runs,
live refs, and identity comparisons are under
`build/alphus-v0.0.2/signal-divider-report-projection-final-resniff-20261208T053218Z/`.
The external cumulative complaint bundle is v413 at:

~~~text
feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-signal-divider-report-projection-resniff-v413.zip
~~~

Its checksum and ZIP validation are recorded in the adjacent
`v413-validation-final-20261208T053218Z.txt` sidecar.

## v414 — schema-43 RC-filter and crystal report replay re-sniff (2026-12-08 06:05 UTC)

After the schema-43 RC-filter and crystal-network report replay change, all
twelve configured profile plans and runs completed with pinned Alphus v0.0.2,
Python 3.11.18, and Ruff 0.16.1 first on `PATH`. Runtime-types and python-style
remain at 54 and 237 findings with diagnostic rows unchanged from v413. The
other ten profiles exited zero. Architecture source-family warnings remain at
54, complexity warnings at 23, and initializer advisories at three; no physical
module-size finding appeared.

The source/test profile reports 370 informational rows: 369 unverified and one
incomplete, with zero checked or missing relationships. The map contains 360
owner rows, 989 edges, and 279 unique test files. The checkout remains dirty,
so these relationships do not establish freshness or missing-test evidence.

The dependency and installed distribution remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live refs confirm v0.0.3 as the
latest tag and `main` at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`; no v0.0.4
tag appeared. The previously compared released catalogs remain at 62 selectors
each, and current `main` remains at 65 with the same three untagged candidates.
No newly released gate is ready to enable; no gate or threshold changed.

The focused report and architecture selection passed 37 tests. Ruff check and
format passed, and strict project Pyright reported zero diagnostics. Full
consumer CI and exact native KiCad were not run. Plans, runs, catalog, and
metadata are under
`build/alphus-v0.0.2/rc-crystal-schema43-resniff-20261208T055811Z/`. The
separate cumulative complaint bundle is v414 at:

~~~text
feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-rc-crystal-report-replay-resniff-v414.zip
~~~

The external v414 ledger and archive integrity details are kept in the
`alphus-feedback` directory beside the archive.

## Pinned gate re-sniff — schema-44 PCB inventory replay (2026-12-08 06:37 UTC)

The checkout still pins optional development dependency Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata confirms the
same commit. The current remote refs still identify v0.0.3
(`997e4641c25339dcf31a510c3122aa50f8309ef1`) as the latest release and `main`
as `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and latest released
catalogs remain at 62 selectors. Main remains at 65 with the same three
untagged candidates; there is no new released gate to enable. No profile,
selector, or threshold changed.

All twelve configured profile plans and runs completed with valid JSON using
Python 3.11.18, pinned Ruff 0.16.1, and the project virtual environment.
Runtime-types reports 54 errors, Python style 237 errors, source-family
architecture 54 warnings, complexity 23 warnings, and module-size three
initializer advisories. Exact diagnostic rows for runtime-types, Python style,
complexity, and module-size match the prior scan. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflow reuse, and shared
utility duplication remain clear. No physical module-size finding appeared.

Source/test coverage reports 372 informational rows: 371 unverified
relationships and one incomplete aggregate, with zero missing or checked
relationships. The map declares 362 owners, 997 edges, and 282 test files.
This is not clean-revision execution evidence because the checkout is dirty.
The report-route owner and behavior regression were added to the map.

Receipts are under
`build/alphus-v0.0.2/pcb-inventory-schema44-resniff-20261208T063213Z/`. Full
consumer CI and exact native KiCad were not run.

## v416 — RF antenna report replay and pinned gate re-sniff (2026-12-08 07:16 UTC)

The development dependency remains pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata and the live tag
resolve to that same commit. The latest released tag remains v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`. Its catalog and pinned v0.0.2
catalog each expose 62 selectors. Current `main` remains
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`, with 65 selectors and the same
three unreleased candidates: `argparse-precedence`, `environment-boundary`,
and `euler-rotation-matrix`. No new released gate is available to enable; no
selector, profile, or threshold changed.

All twelve configured profile plans and runs completed with valid JSON using
the project's Python 3.11 environment and pinned Ruff. Runtime-types reports
54 errors and Python style reports 237 errors; their diagnostic identities
match the preceding scan. The other ten profiles exit zero. Source-family
reports 54 warnings, complexity 23, and module-size three package-initializer
advisories. Source-family message identities change with inventory context, so
the raw add/remove counts are not treated as new rule findings. No physical
module-size finding appeared.

Source/test coverage reports 378 informational rows: 377 unverified and one
incomplete aggregate, with zero missing or checked relationships. The map
contains 366 source-owner rows, 1,009 edges, and 284 unique test files, up from
362 owners, 997 edges, and 282 files in the prior receipt. These are mapping
relationships, not evidence of fresh test execution; the checkout remains
dirty.

APL-KT-002, -003, -007, and -014 receive refreshed evidence. APL-KT-016
remains open because these static checks do not evaluate the `default` versus
`default_factory` guidance. APL-KT-018/-030 remain scoped to imported-type
resolution; this route adds no new finding. APL-KT-033 remains provisional:
the scan does not establish broad opaque-mapping coverage. APL-KT-034 remains
provisional because the public catalog still omits morphology metadata. No new
complaint ID was opened and no upstream contact was made.

The schema-45 RF antenna report replay change passed 84 focused tests, Ruff check/format, strict
project Pyright with zero diagnostics, and `git diff --check`. Full consumer CI and exact native
KiCad were not run. Raw plans, runs, catalogs, refs, and comparison are under
`build/alphus-v0.0.2/rf-antenna-schema45-report-replay-resniff-20261208T0709Z/`. The cumulative
complaint bundle is v416 at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-rf-antenna-schema45-report-replay-resniff-v416.zip`
(SHA-256 `1a7b0b3313b923eb2da650bf4a2944f02363703ccace14fb0fb77edaf4ae5a62`); its CRC check and
archive contents are recorded in the adjacent v416 validation sidecar outside this repository.

## v417 — connector footprint-peer replay and pinned gate re-sniff (2026-12-08 08:00 UTC)

The consumer added schema-46 typed source rows and exact replay for generic
connector footprint-peer divergence and all-open findings. The new route
initially exposed five runtime-type diagnostics in the implementation; the
checks now use typed pattern matching, and report assignment rows construct
their explicit model. The final run adds no runtime-type diagnostic identity
and removes two existing rows compared with v416.

All twelve profile plans and runs emitted valid JSON using Python 3.11.18,
Alphus v0.0.2, and Ruff 0.16.1. Runtime-types reports 52 errors, down from 54;
Python-style remains at 237 with the same diagnostic identities and categories:
155 legacy Pydantic fields, 66 local imports, 13 mutable module constants, one
`os.path` use, and two unslotted dataclasses. No opaque-mapping finding was
reported. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication exit zero. Source
family reports 54 advisory warnings, complexity 23, and module-size three
initializer advisories; no physical module-size finding appeared. One existing
complexity warning moved with `ConnectorFootprintPeerPinCoverage` to its
footprint-owned model module and now measures 39 rather than 36; the total
remains 23.

The source/test profile reports 383 informational rows: 382 unverified and one
incomplete aggregate, with zero checked or missing relationships. The updated
map has 371 owners, 1,028 edges, and 286 unique test files. The checkout has
2,114 dirty status rows, so this report does not establish revision-matched
execution evidence or missing tests.

The installed distribution and dependency pin remain v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` as the newest SemVer tag and main
at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`; no v0.0.4 tag exists. The
pinned and v0.0.3 catalogs both contain 62 selectors. Main has 65, with only
three additional untagged candidates: `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. The catalog still omits
morphology metadata. No released gate is ready to enable; no gate or threshold
changed.

APL-KT-002, -003, -007, and -014 receive refreshed evidence. APL-KT-016 remains
open because static lint does not test whether `default` versus
`default_factory` guidance leads to the right choice. APL-KT-018/-030 remain
scoped to imported-type resolution. APL-KT-033 remains provisional because
there is no general opaque-mapping completeness evidence, and APL-KT-034
remains provisional because the public catalog omits morphology metadata. No
new Alphus complaint ID was opened; the five transient diagnostics were
consumer implementation issues and are absent from the final scan. No upstream
issue, pull request, or maintainer message was sent.

The focused report and architecture selection passed 22 tests. Ruff check and format passed,
project-configured strict Pyright reported zero diagnostics, and `git diff --check` passed. Full
consumer CI and exact native KiCad were not run. Raw plans, runs, catalogs, refs, and comparisons
are under `build/alphus-v0.0.2/connector-footprint-peer-schema46-final-resniff-20261208T075913Z/`.
The cumulative external complaint bundle is v417 at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-connector-footprint-schema46-resniff-v417.zip`
Its CRC check, entry count, and SHA-256 are recorded in the adjacent v417 validation sidecar outside
this repository.

## Schema 47 re-sniff and live-ref correction (2026-12-08)

The dependency remains pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed direct-url metadata
and live v0.0.2 tag agree. All twelve configured profile plans and runs
produced valid JSON. Runtime-types remains at 52 errors and Python-style at
237 with unchanged diagnostic identities; pydantic-practices, input-contracts,
test-quality, module-role-boundaries, ci-workflows, and
shared-utility-duplication remain clear. Architecture candidates remains at 54
advisories, complexity at 23, and module-size at three package-initializer
advisories with no physical module-size finding. The footprint coverage
complexity advisory fell from 39 to 36. Source/test coverage is 384
informational rows: 383 unverified and one incomplete aggregate. Its map has
372 owners, 1,029 edges, and 286 unique test files; the dirty checkout cannot
establish revision-matched execution evidence.

Fresh remote refs are v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned and live released
catalogs both contain 62 selectors; `main` contains 65, adding only the
unreleased `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` candidates. No newly released gate is ready to enable.

The local Alphus mirror has a stale `v0.0.3` tag pointing at
`186323772564aab918a3519265b4043762f50200`. That older candidate contains
`test-layout`; the live remote v0.0.3 tag and current `main` do not. Its exact
tree trial produced 1,503 findings on this behavior-organized test suite, so it
remains a disabled candidate, not a released gate. The separate external
complaint ledger corrects the earlier tag attribution and remains the record
for unresolved consumer feedback. No new complaint ID or upstream contact was
made.

The focused report and architecture selection passed 56 tests. Ruff check and
format passed, strict Pyright reported zero diagnostics, and `git diff --check`
passed. Full consumer CI and exact native KiCad were not run. Raw plans, runs,
catalogs, live refs, and identity comparison are under
`build/alphus-v0.0.2/connector-footprint-peer-schema47-final-resniff-20261208T0827Z/`.
The cumulative external feedback bundle is v418; the external ledger remains
separate from this repository.

## Schema 48 re-sniff and release-gate review (2026-12-08)

The consumer remains pinned in `pyproject.toml` to Alphus v0.0.2's exact tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the installed distribution
reports 0.0.2 and matching direct-url metadata. Fresh remote refs still show
v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`) as the latest SemVer tag
and main at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. GitHub's Releases page
has no formal release entries.

All twelve configured profile plans and runs emitted valid JSON using Python
3.11.18, Alphus 0.0.2, and Ruff 0.16.1. Runtime-types reports 52 errors and
Python-style 237; both retain the same normalized diagnostic identities as the
schema-47 checkpoint. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflows, and shared-utility duplication remain
clear. Architecture candidates has 54 warnings across 54 family identities;
the `connector_footprint_named_*` inventory changed from 11 to 14 logical
units as these source owners were added. Complexity remains at 23 warnings and
module-size at three initializer advisories, with no physical module-size
finding.

Source/test coverage reports 388 information rows (387 unverified and one
incomplete aggregate), zero checked or missing rows. The map contains 376
owners, 1,048 edges, and 289 unique test files. The checkout has 2,118 dirty
status rows, so this profile does not establish revision-matched coverage.
Both released catalogs contain 62 selectors; current main contains 65, with
the same three untagged candidates: `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. No new release-backed gate
is ready to enable, and no gate, profile, selector, or threshold changed.

The focused schema-48 report and owner selection passed 26 tests. Two unrelated
architecture assertions fail when run directly: the legacy compatibility
registry lacks `ConnectorFootprintPeerAssignmentSource`, and the existing
connector peer source-model module is 519 lines. Ruff check passed; the
schema-48 source owner passed its architecture check. Strict Pyright and final
diff validation are recorded in the v419 external evidence bundle. Full
consumer CI and exact native KiCad were not run.

APL-KT-002, -003, -007, and -014 receive refreshed evidence. APL-KT-016 remains
open around actionable `default` versus `default_factory` guidance; APL-KT-018
and -030 remain scoped to imported-type resolution; APL-KT-033 remains
provisional for opaque-mapping completeness; APL-KT-034 remains provisional for
catalog morphology. No new complaint ID was opened and no upstream contact was
made. The cumulative complaint ledger and evidence bundle are v419 and remain
outside this repository.

## Schema 49 re-sniff and gate review (2026-12-08 10:40 UTC)

The consumer remains pinned in `pyproject.toml` to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-url metadata
matches. Fresh remote refs are v0.0.2 at that commit, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The two tagged catalogs expose 62
selectors each. The unchanged main catalog exposes 65, adding only the same
three untagged candidates: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new tagged gate is ready to enable. The previous
consumer-fit probes for these same main-only candidates remain current because
the live refs are unchanged. The v0.0.2 pin, profiles, selectors, thresholds,
and gate policy remain unchanged.

All twelve configured profile plans and runs emitted valid JSON with Python
3.11.18, Alphus 0.0.2, and Ruff 0.16.1. Runtime-types reports 52 errors and
Python-style 237, with no diagnostic identity changes from schema 48. Their
run exit codes are threshold results, not scan or configuration failures.
Pydantic practices, input contracts, test quality, module-role boundaries, CI
workflows, and shared-utility duplication remain clear. Architecture
candidates remains at 54 family advisories; the component, component-peer-pin,
and design-lint-report inventories grow from 28/12/40 to 31/13/41 units as the
schema-49 owners are added. Complexity remains at 23 with unchanged finding
identities. Module-size remains at three package-initializer advisories and no
physical module-size finding.

Source/test coverage reports 393 informational rows (392 unverified and one
incomplete aggregate), with zero checked or missing rows. The map contains 381
owners, 1,065 edges, and 290 unique test files. The scan saw 2,124 dirty status
rows, so it cannot establish revision-matched execution coverage. A transient
complexity finding during implementation was removed by assigning the named
row consistency check to its report-model owner; the final profile is back at
the prior 23-warning baseline. This was consumer implementation feedback, not a
new Alphus complaint.

The report/architecture/catalog selection passed 31 tests. Full project strict Pyright reported zero
diagnostics; Ruff check and format passed for the edited owners. Full consumer CI and exact native
KiCad were not run. Existing complaint evidence was refreshed; no new complaint ID or upstream
contact was made. The cumulative external feedback bundle is v420 and remains outside this
repository at
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-named-component-power-input-schema49-resniff-v420.zip`.
Raw plans, runs, catalog, live refs, and comparison are under
`build/alphus-v0.0.2/named-power-input-schema49-postformat-final-resniff-20261208T1040Z/`.

## Schema 50 replay and source-family budget re-sniff (2026-12-08 11:35 UTC)

The checkout remains pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed distribution metadata
matches that commit. Fresh remote refs identify v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and current main at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. Both tagged catalogs expose 62
selectors; main exposes 65 with the same three untagged candidates:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
No new release-backed gate is ready to enable. No profile, selector,
finding-severity threshold, or dependency pin changed; the source-family import
analysis budget is now explicitly 12 MiB for this inventory.

All twelve configured profile plans and runs emitted valid JSON with Python
3.11.18, Alphus 0.0.2, and Ruff 0.16.1; the architecture profile was then
planned and rerun with the explicit 12 MiB budget. Runtime-types reports 52 and
Python-style 237 with unchanged diagnostic identities. Pydantic practices,
input contracts, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear. Architecture candidates remain at 54
family advisories. Complexity is 22 warnings, one fewer than schema 49;
module-size remains at three initializer advisories with no physical
module-size finding.

The source-family profile initially exhausted its default 8 MiB budget twice
in a repeatable check. The selected inventory is 8,403,054 bytes, and the
incomplete warning reported two unparsed Python files without their paths. A
12 MiB probe parsed the full inventory; `quality-gates.toml` now sets that
explicit bound. The final plan and run use 8,403,054 of 12,582,912 bytes and
report all 54 family advisories without an incomplete-scan warning. This
repo-specific budget resolves the current omission. Missing-path reporting is
recorded as provisional APL-KT-035 in the separate external complaint ledger;
no upstream issue, PR, or maintainer message was sent.

Source/test coverage reports 399 information records (398 unverified and one
incomplete aggregate), with zero checked or missing. The map contains 387
owners, 1,079 edges, and 293 unique test files. The checkout has 2,131 dirty
status rows, so this profile does not establish revision-matched execution
coverage. The focused schema-50 report and owner selection passed 95 tests;
Ruff check/format and strict Pyright passed. Full consumer CI and exact native
KiCad were not run. Raw plans, runs, the repeated budget-exhaustion report, the
12 MiB probe, live refs, and final budget-configured architecture plan/run are
under `build/alphus-v0.0.2/part-id-coverage-schema50-final-resniff-20261208T112442Z/`.

## v422 — user-requested pin verification and gate re-sniff (2026-12-08 12:03 UTC)

The development dependency is already pinned in `pyproject.toml` to Alphus
v0.0.2's exact tag commit, `3435f81aff7abac7716a5780d26319e8f314d61d`. The
project Python 3.11 environment reports version 0.0.2 and direct-url metadata
for that same commit. Fresh remote refs show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` remains the latest SemVer tag and
`main` remains `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned v0.0.2
catalog has 62 selectors; the last release comparison found the same 62 in
v0.0.3 and 65 on `main`, with only the same three main-only candidates:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Remote refs are unchanged from that comparison, so there is no newly released
gate to enable. No gate, profile, selector, or threshold changed.

All twelve configured v0.0.2 profiles were planned and run again against HEAD
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`; every command emitted valid JSON.
Runtime-types remains at 52 errors and Python-style at 237, with no diagnostic
identity changes from the prior complete run. Pydantic practices, input
contracts, test quality, module-role boundaries, CI workflows, and shared
utility duplication remain clear. Architecture candidates remains at 54
advisories with the complete 12 MiB import budget; complexity remains at 22
warnings; module-size remains at three initializer advisories. Source/test
coverage remains at 399 information records (398 unverified and one incomplete,
with zero checked or missing relationships). The checkout has 2,131 dirty
status rows, so this profile does not establish revision-matched test
execution.

The first complexity invocation inherited a global Ruff 0.17.4 from `PATH`,
which the configured v0.0.2 backend correctly rejected because this consumer
pins Ruff 0.16.1. That attempt is retained as an environment diagnostic; the
profile was rerun with the project's `.venv/bin` first on `PATH`, confirmed
Ruff 0.16.1, and reproduced all 22 warnings with valid JSON. This invocation
correction is not an Alphus complaint.

APL-KT-002, -003, -007, and -014 receive refreshed unchanged scan evidence. APL-KT-016 remains open
pending behavior-level evidence that `default` versus `default_factory` guidance leads contributors
to the right choice. APL-KT-018 and -030 remain scoped to imported runtime-type resolution.
APL-KT-033 remains provisional for general opaque-mapping completeness; APL-KT-034 remains
provisional for missing catalog morphology metadata. APL-KT-035 remains provisional: the consumer's
explicit 12 MiB budget covers this inventory, but the upstream missing-path reporting behavior
remains relevant to other inventories. No new complaint ID was opened and no upstream issue, pull
request, or maintainer message was sent. Raw plans, runs, live refs, the corrected complexity run,
and comparison metadata are under `build/alphus-v0.0.2/user-requested-resniff-20261208T1156Z/`. The
cumulative external feedback bundle is
`feedback-bundle/Alphus-Feedback-KiCad-Tooling-2026-12-08-v0.0.2-user-requested-gate-resniff-v422.zip`.

## v423 — schema 51 route re-sniff (2026-12-08 12:42 UTC)

The installed consumer remains pinned to Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; its installed direct-url metadata
matches. Fresh remote refs are unchanged: v0.0.3 is
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main is
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The v0.0.2 and v0.0.3 catalogs
still expose 62 selectors each; main has 65 with the same three untagged
candidates. No new release-backed gate is ready to enable. No gate, profile,
selector, threshold, or pin changed.

All twelve configured profile plans and runs emitted valid JSON with Python
3.11.18, Alphus 0.0.2, and Ruff 0.16.1. Runtime-types remains at 52 errors and
Python-style at 237; their normalized diagnostic identities match v422.
Architecture candidates remains at 54 families, complexity at 22 warnings,
and module-size at three initializer advisories, each with unchanged normalized
identities. Pydantic practices, input contracts, test quality, module roles, CI
workflows, and shared-utility duplication remain without findings.

Source/test coverage reports 405 informational findings: 404 unverified
relationships and one incomplete aggregate, with no checked or missing rows.
The scan saw 2,149 dirty status rows, so it cannot establish revision-matched
execution coverage. During implementation, the gate caught a missing explicit
candidate-union member and one added complexity warning; both were corrected
before the final sweep and neither remains in the final profile identities.

The external complaint ledger remains outside this repository and was refreshed
with this scan; no new Alphus complaint ID or upstream contact resulted. Raw
plans, runs, pinned catalog, and current remote refs are under
`build/alphus-v0.0.2/schema51-peer-open-final-resniff-20261208T124200Z/`.

## v424 — schema 52 route and imported-type complaint re-sniff (2026-12-08 13:22 UTC)

The consumer was already pinned to Alphus v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`; the
installed 0.0.2 distribution and direct-url metadata match. Fresh remote refs still show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and main at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`.
The v0.0.2 and v0.0.3 catalogs each expose 62 selectors, while main exposes the same 65 selectors
seen in the prior review, including only the same three unreleased candidates. No new released gate
is ready to enable. No dependency, gate, profile, selector, or threshold changed.

All twelve configured profile plans and runs emitted valid JSON on Python 3.11.18 with Alphus 0.0.2
and Ruff 0.16.1 against dirty HEAD `c2560f62b1f3e1cb350044b2b4919c7a42bc2cb5`. Runtime-types reports
55 errors and Python-style 241; their nonzero statuses are the configured finding thresholds.
Compared with v423, normalized diagnostic identities add one runtime-type finding in the new
schema-52 source adapter and findings in the separately dirty `electrical_contract_consistency.py`
(two runtime-type checks and four concrete-input checks). The latter file was already dirty outside
this route and was left untouched. Pydantic practices, test quality, module-role boundaries, CI
workflows, and shared-utility duplication remain clear; input-contracts has two warnings, complexity
has 22 warnings, architecture candidates has 54 family advisories, and module-size has three
initializer advisories with no physical module-size finding.

Source/test coverage reports 409 informational rows (408 unverified and one incomplete aggregate),
with zero checked or missing. The scan observed 2,155 dirty status rows, so it does not establish
revision-matched test execution. The schema-52 adapter still demonstrates APL-KT-018/-030: despite
an explicit `Iterable[Candidate | OscillatorOutputPathCandidate]` input contract, the runtime-types
gate reports the `isinstance` check on the loop candidate as lacking an explicit union. This is a
recurrence of the existing imported-type-resolution complaint, not a new complaint ID. The source
map and report route are consumer architecture evidence, not an Alphus defect.

The final post-fix report, architecture, validator, and gate-catalog selection passed 23 tests; the
expanded report/architecture/catalog suite passed 324 tests before the final explicit-union
adjustment. Ruff check/format passed and strict Pyright reported zero diagnostics after the
adjustment. Full consumer CI and exact native KiCad were not run. Final raw profile plans/runs and
summary are under `build/alphus-v0.0.2/oscillator-report-schema52-final-resniff-20261208T1322Z/`;
the cumulative external complaint ledger and refreshed evidence bundle remain outside this
repository.

## v425 — current-HEAD follow-up after contract consistency commit (2026-12-08 13:43 UTC)

The branch advanced from scan HEAD `c2560f62` to `1327aabbd441f2247aa539f3a76801f25a377884` while
the v424 evidence was being packaged. The new HEAD commit adds power and pin contract consistency
checks; I reran all twelve v0.0.2 profiles on the current HEAD. Every plan and run emitted valid
JSON. Runtime-types is 56 errors, Python-style is 242 errors, input-contracts is three warnings,
architecture candidates is 54 warnings, complexity is 22 warnings, module-size is three initializer
advisories, and source/test coverage is 409 info (408 unverified, one incomplete). Pydantic
practices, test quality, module-role boundaries, CI workflow reuse, and shared-utility duplication
remain clear. Runtime-types and Python-style exit 1 at their configured thresholds.

The oscillator report adapter still reproduces APL-KT-018/-030: Alphus reports its explicit imported
union as missing at the `isinstance` check on the iterable loop target. The new committed
`electrical_contract_consistency.py` owner also has consumer-side findings: three runtime-type
checks, five concrete-input style findings, and three input-contract warnings. These are recorded as
code findings for contract review, not as Alphus product complaints; no source was changed in this
follow-up.

The prescribed project Pyright command,
`.venv/bin/python -I -m pyright --pythonpath .venv/bin/python`, reports zero errors, warnings, or
information across 1,567 files. A preliminary bare launcher omitted `--pythonpath` and produced
Pydantic unknown-type errors; the project command corrected the environment and passed, so the
preliminary result is not treated as a source regression or Alphus complaint. The v424 focused
pytest selection passed 23 tests before HEAD advanced; no tests or full CI were run against the new
HEAD in this follow-up.

Source/test coverage remains unverified on this 2,155-row dirty checkout and does not establish
revision-matched execution. Fresh refs still show v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`,
and main at `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The released catalogs remain at 62 selectors
each and main at the same 65 candidates; no new released gate is ready to enable. No dependency,
gate, profile, selector, or threshold changed. Raw current-HEAD plans/runs and the Pyright JSON
receipt are under `build/alphus-v0.0.2/schema52-post-head-advance-resniff-20261208T1330Z/`. Existing
imported-type complaints APL-KT-018/-030 receive refreshed evidence; no new ID or upstream contact
resulted.

## v426 — latest contract consistency commit re-sniff (2026-12-08 13:48 UTC)

The branch advanced again from `1327aabb` to `32266901245dcbc064725c0631f777afef79be1c`
(`Check grounding and power map consistency`) while v425 was being packaged. I reran all twelve
pinned Alphus v0.0.2 profiles against this latest HEAD; the scan summary HEAD matches the current
branch, with 2,153 dirty status rows. Every plan and run emitted valid JSON. Counts remain 56
runtime-type errors, 242 Python-style errors, three input-contract warnings, 54 architecture
advisories, 22 complexity warnings, three initializer advisories, and 409 source/test info rows (408
unverified, one incomplete). The five other profiles are clear.

The schema-52 adapter still shows the APL-KT-018/-030 imported-union complaint. The current
`electrical_contract_consistency.py` findings remain three runtime-type checks, five concrete-input
style findings, and three input-contract warnings. These are consumer code review signals, kept
separate from the Alphus product complaint record. The project Pyright invocation passes with 1,567
files and zero diagnostics. No tests or full consumer CI were run after the latest commit; the
focused schema-52 selection passed 23 tests before these contract consistency commits.

Fresh remote refs are unchanged: v0.0.2 is `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 is
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main is `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`.
The tagged catalogs still contain 62 selectors each, and main has the same 65 selectors including
three unreleased candidates. No new released gate is ready to enable; no pin, profile, gate,
selector, or threshold changed. Raw plans/runs and Pyright output are under
`build/alphus-v0.0.2/schema52-current-head-resniff-20261208T1344Z/`. No new complaint ID or upstream
contact resulted.

## v433 — schema-55 current-tree re-sniff (2026-12-08 17:24 UTC)

The installed dependency and `pyproject.toml` remain pinned to Alphus v0.0.2
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh remote-ref check confirms v0.0.2 and
v0.0.3 tags and main have not moved. All twelve profile plans and runs emitted
valid JSON against stable HEAD `499c8c029bb9cda13158b3dbb16690f9554b7de1`, with
2,169 dirty status rows unchanged. `.venv/bin` was
first on `PATH`, so the complexity profile used the project-pinned Ruff 0.16.1.
Runtime-types reports 70 errors and Python-style 237 at configured thresholds;
architecture candidates reports 55 warnings, complexity 23 warnings, module-size
three initializer advisories, and source/test coverage 424 informational rows
(423 unverified, one incomplete, zero checked or missing). Pydantic practices,
input contracts, test quality, module roles, CI workflows, and shared-utility
duplication are clear.

The 62-rule catalogs for v0.0.2 and v0.0.3 are unchanged; main still has 65,
including only the same three unreleased candidates. No newly released gate is
ready to enable. Architecture warning families are unchanged from v432. The
RS-485 imported-union occurrence at
`electrical_rs485_contract_assignments.py:15` reproduces existing APL-KT-018/-030;
it does not create a new complaint ID. A preliminary scan that selected global
Ruff 0.17.4 was superseded by the valid project-Ruff scan. Complaint evidence
remains in the external cumulative ledger and v433 bundle, outside this
repository. No upstream contact was made.

The full project Pyright command reports zero errors, warnings, or informations;
the focused report/architecture/route/catalog selection passed 338 tests, and
Ruff check/format passed. Full consumer CI and exact native KiCad were not run.
Raw plans, runs, catalog, and stable-tree summary are in
`build/alphus/resniff-v0.0.2-schema55-venv-path/`.

## v434 — schema-56 current-tree re-sniff (2026-12-08 18:29 UTC)

The development dependency remains pinned in `pyproject.toml` to Alphus v0.0.2
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the installed package and
direct-URL metadata match. A live ref check still reports v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and main at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The current v0.0.2 catalog has 62
selectors. The exact v0.0.3 catalog remains identical; main has 65 with only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
beyond the tagged catalog. No new released gate is ready to enable. No
dependency, profile, gate, selector, or threshold changed.

All twelve profile plans and runs emitted valid JSON against frozen HEAD
`2256bc183876392f9263fe69edddea8a67b7b41c`. The checkout had 2,212 dirty
status rows; both the status hash and the Python-source tree hash matched
before and after the scan. Runtime-types reports 77 errors and Python-style
238 errors at configured thresholds. Pydantic practices, test quality,
module-role boundaries, CI workflows, and shared-utility duplication are
clear. Input-contracts has one warning, architecture candidates 55 warnings,
complexity 23 warnings, module-size three initializer advisories, and
source/test coverage 428 informational rows (427 unverified, one incomplete,
zero checked or missing). Dirty-checkout freshness means source/test coverage
does not establish revision-matched test execution.

Seven imported-union runtime findings were added across
`electrical_digital_peer_voltage_contract_assignments.py`,
`electrical_serial_peer_contract_assignments.py`, and
`electrical_spi_contract_assignments.py`. These are recurrences of
APL-KT-018/-030, not new complaint IDs. The one argument-mutation warning in
the SPI assignment adapter concerns its private helper's local row builder;
it is retained as a consumer finding and not promoted to a product complaint.
APL-KT-016 remains open pending behavior-level evidence for the
`default`/`default_factory` guidance, and APL-KT-033 remains provisional for
general opaque-mapping completeness. Other existing complaints receive
refreshed scan evidence; no upstream issue, pull request, or maintainer message
was sent.

The schema-56 connector report route passed its focused 51-test selection, and
Ruff check/format passed. Full consumer CI and exact native KiCad were not run.
Raw plans, runs, catalog, and stable-tree metadata are under
`build/alphus-v0.0.2/schema56-final-current-tree-20261208T184058Z`. The
cumulative complaint ledger and refreshed v434 zip are external to this
repository.

## v435 — schema-56 latest-head re-sniff and source/test-map correction (2026-12-08)

The development dependency remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed distribution and
direct-URL metadata match. Live refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The released v0.0.2 and v0.0.3
catalogs each expose 62 selectors; main exposes 65, with only three
unreleased candidates. No new release-backed gate is ready to enable.

All twelve configured profile plans and runs plus the catalog emitted valid
JSON from a Git-aware frozen snapshot of HEAD
`b26be2ea0fad0ea5dc1f8b596534410c48429082`, using Python 3.11, Alphus 0.0.2,
and project Ruff 0.16.1. The Python/config tree digest matched before and
after. The checkout had 2,208 status rows at both captures; the status hash
changed during the scan and returned to the original value after worktree
cleanup, so this capture does not claim the wider Git index state was stable.
The scan operated on the frozen source snapshot.

Runtime-types reports 77 errors and Python-style 238 errors at their
configured thresholds. Architecture candidates reports 55 low-confidence
family advisories; input-contracts one warning; complexity 23 warnings; and
module-size three initializer advisories with no physical module-size
finding. Source/test coverage reports 430 information rows (429 unverified,
one incomplete, zero checked or missing). Pydantic practices, test quality,
module-role boundaries, CI workflows, and shared-utility duplication remain
clear.

The latest committed electrical assignment owner was absent from the
consumer's source/test relationship map. The map now links
`electrical_digital_peer_voltage_contract_assignments.py` to its focused
regression and architecture tests. This was a consumer mapping omission found
during review; the coverage profile reports declared relationships but does
not establish that every source owner was declared. It strengthens the
existing map-completeness pain point tracked outside this repository under
APL-KT-033; it is not a new Alphus defect or complaint ID. The seven imported
union findings and one local SPI row-builder warning recur as in v434.

The digital-peer consistency, electrical consistency architecture, and gate
catalog selection passed 30 tests. Ruff check and format passed. Full consumer
CI and exact native KiCad were not run. Raw scan evidence is under
`build/alphus-v0.0.2/schema56-project-env-resniff-20261208T185741Z/`; the
cumulative complaint ledger and v435 bundle remain outside this repository.

## v436 — electrical assignment owner-map completeness re-sniff (2026-12-08)

The consumer remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed version and direct-URL
metadata match. Fresh refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog still exposes
62 selectors. No new release-backed gate is ready to enable.

All twelve profile plans and runs plus the catalog emitted valid JSON from a
Git-aware frozen snapshot of HEAD `d3528a3122fd1668f21fc444470dc65ce2815e2f`,
using Python 3.11, Alphus 0.0.2, and project Ruff 0.16.1. The snapshot,
workspace source/config fingerprint, and HEAD matched before and after.
Runtime-types reports 78 errors and Python-style 238 errors at their configured
thresholds. Architecture candidates has 55 advisories, input-contracts one
warning, complexity 23 warnings, and module-size three initializer advisories
with no physical module-size finding. Source/test coverage has 438 information
rows (437 unverified, one incomplete, zero checked or missing). Pydantic
practices, test quality, module-role boundaries, CI workflows, and shared
utility duplication remain clear.

The coverage map now contains all six assignment adapters composed by
`electrical_analysis_contract_models.py`: 420 relationship rows, 1,203 edges,
and 317 unique test files. The architecture guard derives these adapters and
their contract fields from production imports/composition, finds the focused
behavior tests that exercise each field, and requires both those tests and the
guard itself in the source/test map. This closes the discovered omission for
this capability family. Coverage freshness remains unverified on the dirty
checkout, and this scoped inventory does not prove global map completeness.

Compared with v435, the runtime profile adds one net finding in the existing
imported-union context family; line-based identities shifted in the existing
electrical consistency owner. This refreshes APL-KT-018/-030, not a new
complaint ID. The source/test profile increased by eight net information rows
after the map update. APL-KT-033 remains open for broader map completeness.
No upstream issue, pull request, or maintainer message was sent.

The focused adapter behavior/architecture/catalog selection passed 73 tests;
Ruff check and format passed. Full consumer CI and exact native KiCad were not
run. Raw plans and runs are under
`build/alphus-v0.0.2/source-test-map-completeness-20261208T191935Z/`. The
cumulative complaint ledger and v436 bundle remain outside this repository.

## v437 — latest-head re-sniff and released-gate review (2026-12-08 19:36 UTC)

The consumer remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed version and direct-URL
metadata match. Fresh refs remain v0.0.2 `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The pinned catalog and v0.0.3
declare the same 62 selectors. Main declares 65, with only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
added. These remain outside the published v0.0.3 tag and the v0.0.2 pin; no
new release-backed gate is ready to enable. No pin or quality-gate policy
changed.

All twelve profile plans and runs plus the catalog emitted valid JSON with
empty stderr using Python 3.11.18, Alphus 0.0.2, and Ruff 0.16.1. The
Git-aware live checkout was stable at HEAD
`2cd6f4c51f3241877bb08a728b0978bda7936324`: 2,209 Git status rows, unchanged
index hash, and unchanged source/config inventory of 4,779 files. Runtime-types
reports 78 errors and Python-style 238 errors at their configured thresholds.
Architecture candidates has 55 warnings, input-contracts one warning,
complexity 23 warnings, and module-size three initializer advisories with no
physical module-size finding. Pydantic practices, test quality, module-role
boundaries, CI workflows, and shared-utility duplication remain clear.

Compared with v436, every finding identity outside source/test coverage is
unchanged. Coverage reports 440 information rows (439 unverified, one
incomplete, zero checked or missing); the increase from 438 includes changes
between unavailable and stale evidence states in this dirty checkout. It does
not establish that more tests ran or that source/test mapping is complete.
APL-KT-033 remains open for broader map completeness.

The 78 runtime-type findings exactly reproduce the existing imported-union
context under APL-KT-018/-030. The existing SPI local-row-builder input-contract
warning also recurs. This scan creates no new Alphus complaint ID. No upstream
issue, pull request, or maintainer message was sent. Full consumer CI and exact
native KiCad were not run. Raw plans and runs are under
`build/alphus-v0.0.2/latest-head-resniff-20261208T193658Z-2cd6f4c5/`; the
cumulative complaint ledger and v437 bundle remain outside this repository.

## v438 — power rule owner/test-map checkpoint (2026-12-08 19:59 UTC)

The consumer remains pinned to the installed Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The pinned catalog emitted 62
selectors. No dependency pin or profile selection changed.

The active design-lint catalog declares 14 power implementation owners and
their fault, valid-control, and metamorphic fixture modules. Only one owner
had been mapped before this change. The source/test map now includes all 14
owners and their catalogued fixture suites, guarded by
`tests/test_design_lint_power_source_test_map_architecture.py`. The map now has
433 relationships, 1,263 edges, and 356 unique test files. This closes the
catalog-to-map omission for the power theme; it does not establish test
execution or global map completeness. APL-KT-033 remains open for broader
coverage.

All twelve configured profile plans/runs plus the catalog emitted valid JSON
with empty stderr using Python 3.11.18, Alphus 0.0.2, and Ruff 0.16.1. The
Git-aware checkout stayed stable at HEAD
`2cd6f4c51f3241877bb08a728b0978bda7936324`: 2,210 status rows, unchanged Git
index/status hashes, and unchanged 4,780-file source/config inventory.
The source/config inventory SHA-256 was
`8d3e890b06fe07a4ced4d1d5ddd9108b038c55717bb7c729feb91c422b66827b`.
Runtime-types reports 78 errors and Python-style 238 errors at their configured
thresholds. Architecture candidates has 55 warnings, input-contracts one
warning, complexity 23 warnings, and module-size three initializer advisories
with no physical module-size finding. Pydantic practices, test quality,
module-role boundaries, CI workflows, and shared-utility duplication remain
clear.

Compared with v437, all finding identities outside source/test coverage are
unchanged. Coverage reports 468 information rows (467 unverified, one
incomplete, zero checked or missing); the map addition increases the rows but
does not turn them into execution evidence. The 78 runtime-type findings
reproduce APL-KT-018/-030, and the existing SPI input-contract warning recurs.
No new Alphus complaint ID was opened, and no upstream issue, pull request, or
maintainer message was sent. Full consumer CI and exact native KiCad were not
run. The focused catalog/marker/map/gate selection passed 29 tests; Ruff check
and format passed.

Raw plans and runs are under
`build/alphus-v0.0.2/power-rule-owner-test-map-final-resniff-20261208T195850Z-2cd6f4c5/`;
the cumulative complaint ledger remains outside this repository.

## v439 — live release and gate-catalog refresh (2026-12-08 20:06 UTC)

The installed dependency and `pyproject.toml` remain pinned to the live v0.0.2
tag at `3435f81aff7abac7716a5780d26319e8f314d61d`. The live v0.0.3 tag is
`997e4641c25339dcf31a510c3122aa50f8309ef1`; current upstream `main` is
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v438 pinned catalog still
contains 62 rules. The current-main registration contract declares three
additional selectors over its pinned baseline:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Those selectors remain unreleased and are not available to the v0.0.2
consumer, so no new gate or profile selection is ready to enable.

This review was first paired with the v438 scan at HEAD
`2cd6f4c51f3241877bb08a728b0978bda7936324`. A fresh checkout check then found
that HEAD had advanced to `08d8d1334f5d8b0b058ff2bac494a1d844b05baa` at 20:04
UTC, with connector rule-catalog and fixture changes. The v438 scan was not a
current-tree scan at that point; the v439 bundle's earlier statement that no
source had changed is corrected here. The full current-HEAD run is recorded
below. Current gate-review evidence and the cumulative complaint ledger are in
the external `alphus-feedback` bundle, outside this repository.

## v440 — connector-footprint source/test route and current-HEAD re-sniff (2026-12-08 20:16 UTC)

The branch is pinned to the live Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and installed direct-URL metadata
matches. The pinned catalog still contains 62 rules. Current upstream main is
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; its registration contract still
declares only three unreleased selectors over its pinned baseline:
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
No new released gate is ready to enable.

The connector-footprint catalog route now covers 27 active rule owners and 59
distinct fixture modules. `quality-gates.toml` grows from 433 to 450
relationships, 1,263 to 1,358 edges, and 356 to 404 unique test modules. The
catalog-derived guard keeps later footprint rules and their fixtures routed;
16 other connector owners remain unmapped for later connector slices.

All twelve pinned profiles plus the catalog were rerun at HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. All 25 outputs were valid JSON
with empty stderr. Git, index, and a 3,579-file source/config inventory were
stable before and after. Findings match the pre-map scan outside source/test
coverage: runtime-types 78 errors, Python-style 238 errors, architecture 55
warnings, input-contracts one warning, complexity 23 warnings, and module-size
three initializer advisories. Pydantic, test-quality, module-role, CI workflow,
and shared-utility profiles remain clear. Source/test coverage reports 506
information rows (505 unverified, one incomplete); these are map/freshness
observations, not proof of execution on this dirty checkout.

The connector-footprint route, prior power route, catalog, pytest-marker, and
gate-catalog selection passed 30 tests; Ruff check/format and `git diff
--check` passed. Full consumer CI and exact native KiCad were not run. Raw
current-HEAD outputs are under
`build/alphus-v0.0.2/connector-footprint-source-test-route-resniff-20261208T201644Z-08d8d133/`.

## v441 — complete connector theme routes and latest pinned re-sniff (2026-12-08 20:29 UTC)

The consumer remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the live v0.0.2 tag and installed
direct-URL metadata still match. The pinned catalog contains 62 rules. Current
main remains at `2d23f9785210131b85be5ebddbea8e7f28c47f92` with three
unreleased selectors, so no new released gate is available to enable.

The connector route now covers all 46 active catalog owners and 146 distinct
fault/control/metamorphic fixture modules. The source/test map has 466
relationships, 1,485 edges, and 481 unique test modules. The connector
architecture guard verifies that these catalog-derived routes remain present.

All twelve pinned profile plans/runs and the catalog emitted valid JSON with
empty stderr on stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`:
2,209 status rows, unchanged index hash, and an unchanged 3,579-file
source/config inventory during the run. Compared with the pre-theme-map scan,
all finding identities outside source/test coverage are unchanged. Runtime
types reports 78 errors and Python style 238 errors; architecture has 55
warnings, input-contracts one warning, complexity 23 warnings, and module-size
three initializer advisories. Pydantic, test quality, module roles, CI
workflows, and shared-utility profiles remain clear. Source/test coverage
reports 560 information rows (559 unverified, one incomplete). Runtime-types
and Python-style exit at configured finding thresholds; output remains valid and
the threshold exit is expected.

The focused map/catalog/marker/gate selection passed 30 tests; Ruff
check/format and `git diff --check` passed. Full consumer CI and exact native
KiCad were not run. Raw outputs are under
`build/alphus-v0.0.2/connector-theme-source-test-route-resniff-20261208T202839Z-08d8d133/`.

## v442 — I²C route and latest pinned re-sniff (2026-12-08 20:41 UTC)

The installed dependency and `pyproject.toml` remain pinned to the live v0.0.2
tag at `3435f81aff7abac7716a5780d26319e8f314d61d`. The pinned catalog has 62
rules. Current main remains at `2d23f9785210131b85be5ebddbea8e7f28c47f92`
with three unreleased selectors, so there is no newly released gate to enable.

The source/test map covers all nine active I²C rule owners and 29 distinct
catalogued fixture modules. Together, the power, connector, and I²C routes bring
the map to 474 relationships, 1,527 edges, and 507 unique test modules. The
three map guards use the validated typed design-lint catalog rather than
independently decoding rule JSON.

All twelve pinned profile plans/runs plus catalog emitted valid JSON with empty
stderr on stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`: 2,210 Git
status rows, unchanged index hash, and an unchanged 3,580-file source/config
inventory. Compared with the prior same-HEAD scan, findings outside
source/test coverage are unchanged. Runtime-types reports 78 errors,
Python-style 238 errors, architecture 55 warnings, input-contracts one warning,
complexity 23 warnings, and module-size three initializer advisories. Pydantic,
test quality, module roles, CI workflows, and shared-utility profiles remain
clear. Source/test coverage has 571 information rows (570 unverified, one
incomplete). Runtime-types and Python-style exit at their configured finding
thresholds; JSON output and stderr checks pass.

The focused map/catalog/marker/gate selection passed 31 tests; Ruff
check/format and `git diff --check` passed. Full consumer CI and exact native
KiCad were not run. Raw outputs are under
`build/alphus-v0.0.2/interface-i2c-source-test-route-resniff-20261208T204154Z-08d8d133/`.

## v443 — SPI route and current pinned re-sniff (2026-12-08 20:56 UTC)

`pyproject.toml` and the installed distribution remain pinned to Alphus v0.0.2
at tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL
metadata matches. Live refs still identify v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 tag
catalogs each contain 62 selectors; current main has 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
since the tagged catalogs. No newly tag-backed gate is available to enable.
These are Git tags; the repository's GitHub Releases page
currently lists no formal releases.

The SPI catalog has 14 active rules and 14 owners, with 34 unique fixture modules
across 35 owner-fixture edges. The source/test map now has 488 relationships,
1,576 edges, and 540 unique test modules. A typed-catalog architecture guard
checks that each SPI owner maps its catalogued fault, control, and metamorphic
fixtures plus the guard itself.

All twelve pinned profile plans/runs plus catalog emitted valid JSON and empty
stderr on stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa` (25 outputs).
Git status, index, and the source/config inventory stayed stable throughout.
Compared with the prior same-HEAD scan, all 398 non-coverage finding
identities are unchanged. Runtime-types reports 78 errors, Python-style 238,
architecture 55 warnings, input-contracts one warning, complexity 23 warnings,
and module-size three initializer advisories. Pydantic practices, test quality,
module roles, CI workflows, and shared-utility duplication remain clear.
Coverage reports 594 information rows (593 unverified, one incomplete; zero
checked or missing). This is map/freshness metadata and does not prove tests
executed on this dirty checkout. Runtime-types and Python-style exit at their
configured thresholds; their JSON output and stderr checks pass.

The SPI map/catalog/marker/gate selection passed 32 tests. Ruff check/format
and `git diff --check` passed. The existing imported-union type findings
APL-KT-018/-030 and the SPI row-builder input-contract warning recur;
APL-KT-033 remains open for cross-theme route completeness. No new complaint ID
was opened. Full consumer CI and exact native KiCad were not run. No upstream
issue, pull request, or maintainer message was sent. Raw outputs are under
`build/alphus-v0.0.2/interface-spi-source-test-route-resniff-20261208T205510Z/`.

## v444 — CAN route and current pinned re-sniff (2026-12-08 21:27 UTC)

`pyproject.toml` and installed direct-URL metadata remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Live tags were
compared by their fetched commit IDs: v0.0.2 and v0.0.3 each have the same 62
selectors; live `main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92` has 65,
adding only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. Those three remain unreleased, so no new tag-backed
gate is available to enable. A stale local v0.0.3 ref was not used for this
comparison.

The CAN route maps all 11 active rule owners, 25 distinct catalog fixture
modules, and 29 owner-fixture edges. Together, the source/test map now contains
499 relationships, 1,616 edges, and 564 unique test modules.

All twelve pinned profile plans/runs plus catalog produced 25 valid JSON
outputs with empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The scan used Python 3.11.18,
Ruff 0.16.1, and `.venv/bin` first on `PATH`; HEAD, index, status, and selected
source inventory stayed stable. Runtime-types reports 78 errors, Python-style
238 errors, architecture-candidates 55 warnings, input-contracts one warning,
complexity-candidates 23 warnings, module-size-candidates three initializer
advisories, and source-test-coverage 613 information rows (612 unverified, one
incomplete). The other profiles returned no findings. Runtime-types and
Python-style exit at their configured thresholds; their JSON and stderr checks
pass. The 398 non-coverage finding identities match the previous same-HEAD
scan; coverage freshness metadata remains separate from test execution.

The focused CAN contract, heuristic, evidence, and map selection passed 53
tests; the separate catalog/marker/map selection passed 14. Ruff check/format
and `git diff --check` passed. No new gate or profile was enabled. The external
complaint ledger was refreshed separately; no new complaint ID was opened and
no upstream contact was made. Full consumer CI and exact native KiCad were not
run. Raw outputs are under
`build/alphus-v0.0.2/can-interface-route-path-corrected-resniff-20261208T212738Z-08d8d133/`.

## v445 — RS-485 route and live-tag gate re-sniff (2026-12-08)

`pyproject.toml` and installed direct-URL metadata remain pinned to the live
Alphus v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh
catalog runs against that exact pin and the live v0.0.3 tag target
`997e4641c25339dcf31a510c3122aa50f8309ef1` each expose 62 selectors. Current
`main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92` exposes 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
these remain unreleased. The prior `test-layout` candidate at
`186323772564aab918a3519265b4043762f50200` is absent from the live v0.0.3 tag
and current main. No newly released gate is available to enable, so the
requested v0.0.2 pin and configured profiles remain unchanged.

The RS-485 route maps all 10 active owners to 27 distinct catalog fixture
modules (27 owner-fixture edges). The full map contains 509 relationships,
1,653 edges, and 590 unique test modules. The RS-485 catalog-fixture and
route-focused selection passed 150 tests, with 20 deselected and exact native
fixtures excluded. Scoped strict Pyright reported zero diagnostics.

All twelve pinned profile plans/runs plus catalog produced 25 valid JSON
outputs with empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`, using Python 3.11.18 and Ruff
0.16.1 with `.venv/bin` first on `PATH`. Runtime-types reports 78 errors,
Python-style 238 errors, architecture-candidates 55 warnings, input-contracts
one warning, complexity-candidates 23 warnings, module-size-candidates three
initializer advisories, and source-test-coverage 629 information rows (628
unverified, one incomplete). Other profiles returned no findings. Runtime and
style exit at their configured thresholds with valid JSON and empty stderr.
The 398 non-coverage identities match the prior same-HEAD scan. Coverage
freshness remains separate from evidence that tests executed.

A broader interface-marker sweep was interrupted after 890 passes, 25
failures, and two skips. Two RS-485 architecture assertions were stale and
were corrected; the focused RS-485 selection passes. Failures in neighboring
connector, CAN, I2C, and USB suites remain unaddressed, so the broad sweep is
not green.

The separate external complaint ledger was refreshed from this scan. Detailed
consumer pain-point descriptions and IDs remain outside this repository; no
new complaint ID was opened and no upstream contact was made. Full consumer CI
and exact native KiCad were not run. Raw outputs are under
`build/alphus-v0.0.2/rs485-interface-route-resniff-20261208T2157Z-08d8d133/`;
the cumulative complaint bundle is kept outside this repository.

## v446 — serial peer-reference route and requested gate re-sniff (2026-12-08 22:30 UTC)

The development extra and installed distribution remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the live v0.0.2 tag
still resolves to that commit. The fresh v0.0.3 tag and current `main` resolve
to `997e4641c25339dcf31a510c3122aa50f8309ef1` and
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The exact released catalogs
remain at 62 selectors each. Current `main` has 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
these are not released. The prior `test-layout` candidate is absent from the
live tag and main. No newly released gate is ready to enable, so the pin and
the twelve configured profiles remain unchanged.

The serial route adds one source row and ten owner-to-test edges: nine
distinct catalog fixture modules and its completeness guard. The map now has
510 relationships, 1,663 edges, and 599 unique test modules. The route guard
checks the typed active rule metadata and fixture references.

All twelve profile plans/runs plus catalog produced 25 valid JSON outputs with
empty stderr at stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`, using
Python 3.11.18 and Ruff 0.16.1. Runtime-types reports 78 errors,
Python-style 238, architecture-candidates 55 warnings, input-contracts one
warning, complexity-candidates 23 warnings, module-size-candidates three
initializer advisories, and source-test-coverage 630 information rows (629
unverified, one incomplete). Other profiles returned no findings. The 398
non-coverage finding identities match the preceding same-HEAD scan. Runtime
and Python-style retain configured threshold exits; JSON and stderr checks
passed. Coverage freshness does not prove execution on this dirty checkout.

The focused serial source/report selection passed 56 tests with nine
deselected; exact native-tool tests were excluded. A stale report-schema
expectation was corrected from 55 to 56. Five broader serial CLI/MCP tests
still fail when their shared startup audit reports 24 stale mappings in
`tool-surfaces.json` and MCP registration drift in `mcp_server.py`. Its core
parity status is PASS. This is an open consumer integration failure, not a new
Alphus finding. The focused serial parity suite passed. Ruff, formatting,
scoped strict Pyright, TOML parsing, and `git diff --check` passed.

The recurring Python-style `concrete inputs` finding at
`electrical_spi_contract_assignments.py:101` remains APL-KT-010's diagnostic
context complaint; it does not show that the mutable `rows` contract is wrong.
All other non-coverage finding identities also match the prior scan, so no new
Alphus complaint ID is justified. The separate external complaint ledger and
cumulative evidence bundle were refreshed as v446. No upstream issue, pull
request, or maintainer message was sent. Full consumer CI and exact native
KiCad were not run. Raw scan outputs are under
`build/alphus-v0.0.2/serial-peer-route-resniff-20261208T2230Z-08d8d133/`.

## v447 — recursive surface discovery and current pinned re-sniff (2026-12-08 22:55 UTC)

`pyproject.toml` pins Alphus v0.0.2 to tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL metadata
matches. Fresh live refs still resolve v0.0.2, v0.0.3, and main to
`3435f81aff7abac7716a5780d26319e8f314d61d`,
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The installed catalog remains at
62 selectors; the two tagged catalogs each have 62, while main has 65 with
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
still untagged. No new released selector is ready to enable.

All twelve pinned profile plans/runs plus catalog produced 25 valid JSON
outputs with empty stderr on a stable dirty-tree snapshot. `.venv/bin` was
first on `PATH`, selecting the configured Ruff 0.16.1 backend. Runtime-types
reports 78 errors, Python-style 238 errors, architecture-candidates 55
warnings, input-contracts one warning, complexity-candidates 23 warnings,
module-size-candidates three advisories, and source-test-coverage 630
information rows (629 unverified, one incomplete). The other profiles are
clear. The 398 normalized non-coverage identities match the previous same-HEAD
scan; architecture family candidates are compared by family key because their
advisory messages include run-order-sensitive import-budget details. Coverage
remains freshness metadata, not proof that tests ran on this dirty revision.

This re-scan also corrected the preceding surface-audit diagnosis. The 24
`stale_surface` and 24 `stale_mapping` records were scanner under-discovery:
all 24 MCP tools existed in both the live server and catalog, and the reported
registration drift reflected the same missing nested visualization
registrars. Recursive called-registrar traversal now discovers all 90 static
MCP tools; the live inventory also has 90, and surface coverage/parity pass.
The catalog required no change. Focused surface/parity/model-architecture
tests passed (34); Ruff check/format, production-module Pyright, and
`git diff --check` passed. A whole-file Pyright run on the test module reports
12 existing import-hook callback typing diagnostics, unrelated to the new
regression test.

Existing Alphus pain points were refreshed in the separate external ledger as
v447; no new non-coverage finding identity or complaint ID was added. No
upstream issue, PR, or maintainer message was sent. Full consumer CI and exact
native KiCad were not run. Raw outputs are under
`build/alphus-v0.0.2/surface-registration-recursive-pinned-resniff-20261208T225529Z/`.

## v448 — USB-C source/test routes and pinned re-sniff (2026-12-08 23:34 UTC)

The development dependency and installed Alphus package remain pinned to
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The live v0.0.2
tag points directly to that commit. The annotated v0.0.3 tag ref is
`997e4641c25339dcf31a510c3122aa50f8309ef1`, which peels to commit
`186323772564aab918a3519265b4043762f50200`; current `main` remains
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
remain at 62 selectors; current `main` remains at 65 with only the same untagged
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
candidates. No new released selector is ready to enable; the pin and twelve
configured profiles remain unchanged.

All twelve profile plans/runs plus catalog produced 25 valid JSON outputs
with empty stderr on a stable dirty-tree snapshot. Runtime-types reports 78
errors, Python-style 238 errors, architecture-candidates 55 warnings,
input-contracts one warning, complexity-candidates 23 warnings, and
module-size-candidates three advisories. The other profiles are clear. After
normalizing source-family diagnostics by family key, all 398 non-coverage
finding identities match the prior same-HEAD scan. The source/test profile
reports 645 informational rows (644 unverified, one incomplete); that is
freshness metadata and does not prove execution at a clean revision.

The source/test map now has 521 source relationships, 1,704 edges, and 623
unique test files. The 11 active USB-C owner sources map to 23 catalogued
fault/control/metamorphic fixture modules and a typed-catalog completeness
guard. Validation passed 86 mapped fixture/architecture tests, 47 focused
source-binding/report tests, and 5 connector-scope report tests; 17 exact
native-tool tests were deselected. Ruff check/format and full strict Pyright
passed. One read-only structural Protocol was made explicit to satisfy strict
Pyright. No native KiCad run or full consumer CI was performed.

Existing complaint identities remain open; the source/test route work refreshes
APL-KT-033's distinction among declared routes, execution, and fresh-revision
evidence but does not establish a new Alphus complaint. The separate external
complaint bundle was refreshed as v448. No upstream issue, pull request, or
maintainer message was sent. Raw outputs are under
`build/alphus-v0.0.2/usb-c-final-resniff-20261208T233301Z/`.

Correction to earlier snapshots: the value reported by
`git ls-remote --tags` for `refs/tags/v0.0.3` is the annotated tag object's ID,
not its peeled commit. Older entries that labeled the tag object
`997e4641c25339dcf31a510c3122aa50f8309ef1` as the commit should be read as
referring to the tag object; the peeled commit
is `186323772564aab918a3519265b4043762f50200`. The v0.0.2 pin is a direct
commit and remains exact.

## v449 — serial routes and released-gate correction (2026-12-09 00:09 UTC)

The development extra and installed Alphus distribution remain pinned to
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The live v0.0.3
tag object is `997e4641c25339dcf31a510c3122aa50f8309ef1` and peels to
`186323772564aab918a3519265b4043762f50200`; current main is
`2d23f9785210131b85be5ebddbea8e7f28c47f92`.

Catalog comparison corrects the v447/v448 selector count: v0.0.2 has 62
selectors, v0.0.3 has 63 and adds `test-layout`, and current main has 65. Main
adds `argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
relative to v0.0.3, and no longer contains `test-layout`. The installed pin
stays v0.0.2. A temporary v0.0.3 environment ran `test-layout` against
`kicad_tooling` and `tests` and reported 1,564 errors: 1,333
`test-directory-unmirrored` and 231 `test-module-misplaced`. The gate enforces
physical source/test mirroring or an integration-root exception; this project
selects behavior suites by markers. Keep the gate disabled and refresh the
existing consumer-fit item in the separate feedback ledger. The trial found no
new Alphus diagnostic candidate.

All twelve pinned profile plans/runs plus catalog emitted 25 valid JSON
outputs with empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Runtime-types reports 78 errors,
Python-style 238 errors, architecture-candidates 55 warnings, input-contracts
one warning, complexity-candidates 23 warnings, and module-size-candidates
three advisories. Other profiles are clear. All 398 normalized non-coverage
finding identities match the same-HEAD v448 scan. Source-test-coverage reports
665 informational records (664 unverified and one incomplete aggregate); this
is freshness metadata and does not prove execution on a clean revision. The
serial route evidence was added to the separate feedback ledger; no new
non-coverage finding identity was found.

The pinned `python-style` gate already registers an `opaque_mappings`
subcategory and `opaque_boundary_paths` policy. This run emitted zero
opaque-mapping findings among 238 style findings: 155 legacy Pydantic field
findings, 66 local imports, 13 mutable module constants, and four other
findings. The same opaque-mapping detector body is present in v0.0.2,
v0.0.3, current main, and the issue-53 mapping branch; none adds a separate
mapping-contract selector. The existing profile remains enabled, and the scan
does not establish that every dynamic mapping in the codebase has a complete
contract.

The source/test map now has 530 source rows, 1,741 edges, and 643 unique test
files. All 10 active serial rule owners now map their catalogued fixture
modules and the serial completeness guard. The shared serial/SPI voltage
owner maps both rule fixture sets and both protocol guards. The two typed
source-map architecture tests passed. The catalog-routed serial/SPI fixture
slice passed 146 tests and 8 subtests, with 21 exact-native tests deselected.
Two stale test setups now construct complete candidate inputs with the current
netlist digest. The first parity attempt lacked `KICAD_TEMPLATE_ROOT`; rerun
against the documented separate public template checkout passed. No
production predicate or exact native KiCad command changed in this slice.

Raw pinned outputs are under
`build/alphus-v0.0.2/serial-interface-source-test-route-resniff-20261208T2356Z/`;
the isolated v0.0.3 catalog and `test-layout` trial are under
`build/alphus-v0.0.2/test-layout-v0.0.3-trial-20261209T0000Z/`. The separate
external feedback bundle records the test-layout fit and source/test route
evidence. Full consumer CI and exact native KiCad were not run; no upstream
issue, PR, or maintainer message was sent.

## v450 — I3C source-test route refresh (2026-12-09 00:38 UTC)

After adding four active I3C owner routes and a catalog-derived completeness
guard, the pinned v0.0.2 `source-test-coverage` profile was planned and run
against the current worktree. Both invocations produced valid JSON with empty
stderr and exit code 0. The run reports 672 informational records: 671
`coverage:unverified`, one incomplete aggregate, zero checked, and zero missing.
The worktree is dirty, so this result checks route/freshness inputs but does not
establish revision-matched test execution.

The updated map declares 534 source rows, 1,759 owner-to-test edges, and 658
unique test files. Its active I3C cohort contains four predicate owners and 14
catalogued fixture modules; the map adds four completeness-guard edges. The
focused mapped behavior/parity/determinism/fixture-registry selection passed 32
tests, with eight exact-native cases deselected. The follow-up is a consumer
architecture change, not a new Alphus diagnostic or complaint. Detailed
complaint records remain in the separate external feedback ledger.

Receipt: `build/alphus-v0.0.2/i3c-owner-route-resniff-20261209T0038Z/`.

## v451 — current release identity and pinned gate re-sniff (2026-12-09 00:55 UTC)

The development extra and installed Alphus distribution remain pinned to
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL
metadata matches that exact commit. A fresh live-ref query and isolated
catalogs correct the recent v0.0.3 notes: the live `v0.0.3` ref points
directly to commit `997e4641c25339dcf31a510c3122aa50f8309ef1`, whose catalog
has 62 selectors, identical to v0.0.2. Current `main` remains at
`2d23f9785210131b85be5ebddbea8e7f28c47f92` with 65 selectors; it adds only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
None is newly released, so no gate is ready to enable and the pin stays put.

The earlier `test-layout` assessment used a stale local Alphus tag: the local
checkout's annotated `v0.0.3` tag object is
`4f81bec17156fb2294234b4518afef642edb41ad` and targets commit
`186323772564aab918a3519265b4043762f50200`, titled “Add generic Python test
layout gate.” The trial's installed metadata confirms that it requested that
exact commit directly. Its 1,564 findings (1,333 unmirrored test directories
and 231 misplaced modules) remain valid evidence about that candidate's fit,
but they are not a finding from the live release. The current live tag and
`main` catalogs both omit `test-layout`. This local-tag divergence is a
provenance correction, not a new Alphus diagnostic; no upstream issue or
complaint ID was opened.

All twelve pinned profile plans/runs plus catalog produced 25 valid JSON
outputs with empty stderr on HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The run used Python 3.11.18 with
`.venv/bin` first on `PATH`, resolving Ruff 0.16.1. Runtime-types reports 78
errors and Python-style 238 errors (the configured threshold exits); the
advisory profiles report 55 source-family warnings, one input-contract
warning, 23 complexity warnings, and three initializer warnings. Pydantic
practices, test quality, module-role boundaries, CI workflow reuse, and
shared-utility duplication are clear. Source-test coverage reports 672
informational rows (671 unverified, one incomplete); the checkout has 2,185
dirty status entries, so this remains route/freshness metadata rather than
revision-matched execution evidence.

The enabled Python-style profile still emits no opaque-mapping findings among
its 238 findings. APL-KT-033 remains open: an empty mapping result does not
establish broad contract coverage. The default/default-factory guidance pain
remains APL-KT-016; this scan did not behavior-probe that guidance. No new
Alphus complaint identity was added. The first scan attempt omitted the
documented `.venv/bin`-first `PATH` and failed to resolve Ruff; that receipt is
superseded by the PATH-corrected run below.

Receipts: `build/alphus-v0.0.2/goal-followup-resniff-pathfixed-20261209T005548Z/`
for the pinned 25 outputs, and
`build/alphus-v0.0.2/goal-followup-resniff-20261209T005208Z/upstream-catalogs/`
for isolated catalogs and tag-provenance evidence. Detailed Alphus feedback
remains in the external complaint ledger.

## v452 — pinned gate re-sniff after architecture routing work (2026-12-09 01:22 UTC)

The development extra and installed Alphus distribution remain pinned to the
published v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL metadata
matches. Fresh live refs remain v0.0.2 at that commit, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. v0.0.3 still has 62 selectors,
identical to v0.0.2. `main` has 65 and adds only the unreleased
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
candidates. No new released selector is available to enable; the pin and
configured profiles remain unchanged.

All twelve profile plans/runs plus catalog produced 25 valid JSON outputs with
empty stderr. The scan used Python 3.11.18, Alphus 0.0.2, and Ruff 0.16.1 on a
stable snapshot: HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`, 2,185 dirty
entries, and the same `quality-gates.toml` digest before and after. Exact
diagnostic strings match the preceding same-HEAD scan in every profile:
78 runtime-types errors, 238 Python-style errors, 55 source-family warnings,
one input-contract warning, 23 complexity warnings, three initializer
advisories, and 672 source-test information records (671 unverified and one
incomplete). The two error profiles returned their configured threshold exit;
the other ten profiles completed with exit code 0.

The Python-style profile still reports zero opaque-mapping findings. That is
not proof of complete mapping contracts; APL-KT-033 remains open. APL-KT-016's
`default` versus `default_factory` guidance remains open because this static
scan does not behavior-probe contributor understanding. Existing findings
receive refreshed evidence, but no new Alphus complaint identity was found.
The dirty checkout's source-test rows remain freshness/declaration metadata,
not revision-matched execution proof. No upstream issue, PR, or maintainer
message was sent. Full raw receipts are under
`build/alphus-v0.0.2/goal-followup-resniff-20261209T012124Z/`.

## v453 — schema-57 I3C route re-sniff (2026-12-09 01:45 UTC)

The development dependency and installed distribution remain pinned to the
published Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The current published gate
inventory remains 62 selectors for v0.0.2 and v0.0.3; `main` has 65 with only
three unreleased candidates. No newly released gate is ready to enable, so the
pin and twelve configured profiles remain unchanged.

After the schema-57 I3C saved-report route and four source/test map rows were
added, the twelve profile plans/runs plus catalog emitted 25 valid JSON outputs
with empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The before/after worktree
fingerprint was stable at 2,222 dirty status rows, and the policy digest was
`9c4f053668f85082e5490271f2b621ccea2aab00da1cb3ce70bc71337c0028ed`. Counts
remain 78 runtime-types errors, 238 Python-style errors, 55 source-family
warnings, one input-contract warning, 23 complexity warnings, and three
initializer advisories. The source-family advisory path/rule keys are unchanged;
their descriptions refreshed to reflect the newly inventoried source members.
Source-test coverage reports 676 information rows (675 unverified, one
incomplete), four more unverified owner rows than the previous receipt. This
is declared-route freshness metadata, not revision-matched test evidence.

The static Python-style run still reports no opaque-mapping findings, so
APL-KT-033 remains open. APL-KT-016's `default` versus `default_factory`
guidance pain remains open because the scan does not test contributor
understanding. No new Alphus complaint identity was added. No upstream issue,
PR, or maintainer message was sent. Raw results are under
`build/alphus-v0.0.2/i3c-schema57-route-resniff-20261209T0145Z/`.

## v454 — schema-58 I3C/Ethernet route and live gate re-sniff (2026-12-09 02:51 UTC)

The consumer remains pinned and installed at Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL metadata
matches the tag. A fresh install of the live v0.0.3 ref
`997e4641c25339dcf31a510c3122aa50f8309ef1` has the same 62 selectors as
v0.0.2. Current `main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92` has 65,
adding only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; none is released. No new gate is ready to enable.
The local Alphus clone still has a stale annotated v0.0.3 tag targeting
`186323772564aab918a3519265b4043762f50200`, the older test-layout trial. Its
1,564 trial findings are not from the current live release catalog.

The final 12-profile plans/runs plus catalog produced 25 valid JSON outputs
with empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa` (2,224 dirty status rows; policy
SHA-256 `af1630944956b535537e929ea060545638bd9f78404895d5192080061a8d99b0`).
Runtime-types reports 78 errors and Python-style 238 errors (the two configured
threshold exits). Pydantic practices, test quality, module roles, CI workflows,
and shared-utility duplication are clear. The advisory profiles report 56
source-family warnings, one input-contract warning, 23 complexity warnings,
and three module-size advisories. Relative to v453, the Python-style findings
match by file/category after normalizing line-number shifts; the existing 55
source-family keys remain and one low-confidence `design_lint_ethernet_*`
family candidate appears. It groups six focused Ethernet modules, the largest
299 lines; this is a cohesion review prompt, not evidence for a size split.
Source-test coverage reports 699 information records (698 unverified, one
incomplete; zero checked or missing), 23 more than v453. This is route/freshness
metadata on a dirty checkout, not revision-matched execution proof.

The source/test map now declares 548 owners, 1,825 edges, and 683 unique test
files. The active interface catalog has 91 owners: 76 mapped and 15 unmapped.
The schema-58 I3C/Ethernet route covers 11 active rule IDs across 10 owners;
its fixture-completeness guard checks catalog-derived routes. Focused report and
route validation passed 372 tests. Ruff check/format passed, and strict
Pyright reported zero diagnostics across 1,590 files. Full consumer CI and
exact native KiCad were not run.

APL-KT-016 (`default` versus `default_factory` guidance) and APL-KT-033
(opaque-mapping and source/test coverage limits) remain open in the external
complaint ledger. The new source-family candidate did not justify a new
complaint identity. No upstream issue, PR, or maintainer message was sent.
Raw receipts are under
`build/alphus-v0.0.2/ethernet-schema58-final-resniff-20261209T025131Z/`.

## v455 — user-requested pin and gate recheck (2026-12-09 03:06 UTC)

The development dependency and installed distribution still resolve to
Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live v0.0.3 remains at
`997e4641c25339dcf31a510c3122aa50f8309ef1` with the same 62 selectors as
v0.0.2. Current `main` remains at
`2d23f9785210131b85be5ebddbea8e7f28c47f92` and adds three unreleased
candidates: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released selector is ready to enable.

All twelve profile plans/runs plus the catalog completed with 25 valid JSON
outputs and empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa` (2,224 dirty status rows).
Finding identities match the immediately preceding same-HEAD scan in every
profile. Counts remain 78 runtime-type errors, 238 Python-style errors, 56
source-family warnings, one input-contract warning, 23 complexity warnings,
three module-size advisories, and 699 source-test information rows (698
unverified and one incomplete). Pydantic practices, test quality,
module-role boundaries, CI workflows, and shared-utility duplication remain
clear. The source-test records are freshness metadata from a dirty checkout,
not revision-matched execution evidence.

The current raw report set and comparison are under
`build/alphus-v0.0.2/user-requested-tag-gate-resniff-20261209T030645Z/`.

## v456 — USB 2.0 route re-sniff (2026-12-09 04:06 UTC)

The development dependency and installed distribution remain pinned to
Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live v0.0.3 still resolves to
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` to
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; no v0.0.4 tag is present. The
pinned and v0.0.3 catalogs each contain 62 selectors. Current `main` contains
65, adding only the unreleased candidates `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. No newly released gate is
ready to enable.

After the USB 2.0 netlist-replay route and three direct source/test rows were
added, all twelve configured profile plans/runs plus catalog completed as 25
valid JSON outputs with empty stderr. Alphus 0.0.2 used Python 3.11.18 and the
project Ruff 0.16.1 on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; before/after worktree snapshots
match at 2,226 dirty rows, SHA-256
`98d2240c953e7e2ffa262d3b8341fe4b2f672cbedb6124976401ae6f9bb3aa55`. The
policy SHA-256 is `8909c1f5eb41aae42917525bedba4bd0ca33e84dab3b038fbb13387df45306c9`.

Runtime-types reports 78 errors; Python-style 238 errors; architecture
candidates 56 warnings; input-contracts one warning; complexity-candidates 23
warnings; module-size-candidates three warnings; and source-test-coverage 707
information rows (706 unverified, one incomplete). The other five profiles are
clear. Finding identities match the immediately preceding same-HEAD scan in
every profile except source-test coverage, which adds exactly the three newly
mapped USB predicate source rows. That profile still cannot establish
revision-matched execution in this dirty checkout.

An initial orchestration attempt resolved system Ruff 0.17.4 and reported a
complexity-backend operational failure. That attempt was superseded by the
complete re-sniff with the project venv first on `PATH`; the corrected run
found no new complexity identity. This is a runner environment correction, not
an Alphus complaint.

APL-KT-016 (`default` versus `default_factory` guidance) and APL-KT-033
(opaque-mapping and source/test coverage limits) remain open. The three new
source-test freshness records do not establish a new complaint identity. No
new upstream gate was enabled, and no issue, pull request, or maintainer
message was sent. The current receipt and identity comparison are under
`build/alphus-v0.0.2/usb-netlist-replay-resniff-20261209T0406Z/`.

## v457 — open-output replay route and gate re-sniff (2026-12-09 04:41 UTC)

The development dependency and installed distribution remain pinned to
Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh `git ls-remote` confirms
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; no v0.0.4 tag exists. The pinned
catalog has 62 selectors, unchanged from v0.0.3. The current `main` catalog
still has only the three unreleased candidates
`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released gate is available to enable.

After separating open-output bias candidate ownership and adding report replay
from retained netlist evidence, all twelve v0.0.2 profile plans/runs plus the
catalog completed with 25 valid JSON outputs and empty stderr. The scan used
Python 3.11.18 and project Ruff 0.16.1 on stable KiCad HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; the before/after snapshot matches
at 2,231 dirty rows and SHA-256
`cab66a5205a743062972c4c56766e2b7f7270ad3aeb36940556d380331c16006`. Policy
SHA-256: `15b3f564eab39ee7cf8a7582a7e3b2e9847a931600b4977dbea4bc46fa984d97`.

Counts: runtime-types 79 errors (one more than the preceding scan); Python-style
238 errors; architecture candidates 56 warnings; input-contracts one warning;
complexity-candidates 23 warnings; module-size-candidates three advisories;
source-test-coverage 711 informational rows (710 unverified and one
incomplete). Pydantic practices, test quality, module-role boundaries, CI
workflows, and shared-utility duplication remain clear. The runtime-types
increase is one imported-union narrowing finding in a changed source adapter;
strict project Pyright reports zero diagnostics. The architecture family set
is unchanged at 56; its diagnostic text changes with the expanded source
inventory. Four additional source-test rows reflect dirty-tree freshness for
the new replay route and do not establish revision-matched test execution.

No consumer gate or dependency pin changed. The project focused suite, Ruff,
and strict Pyright results for this route are recorded in the architecture
execution notes. Detailed Alphus pain-point evidence remains in the external
consumer feedback bundle.

The current receipt and prior-identity comparison are under
`build/alphus-v0.0.2/open-output-replay-resniff-20261209T044109Z/`.

## v458 — USB peer map-and-scope replay re-sniff (2026-12-09 05:24 UTC)

The development dependency and installed distribution still resolve to the
live v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote
refs show v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; no v0.0.4 tag exists. The pinned
and v0.0.3 catalogs each remain at 62 selectors; main remains at 65 with only
the same three unreleased candidates. GitHub has no packaged Alphus releases.
No newly released gate is available to enable, and the v0.0.2 pin remains
unchanged.

After adding schema-58 USB peer replay from the retained normalized netlist,
authored data-path map, and reviewed connector scope, all twelve pinned profile
plans/runs plus catalog produced 25 valid JSON outputs with empty stderr. The
corrected run used Python 3.11.18, Alphus 0.0.2, and Ruff 0.16.1 on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Before/after worktree snapshots
match at 2,202 status rows and SHA-256
`7ee1fe8d0c4761d6bdef29a37daea8dc53a6ed67a764d5347d8af2f25239f843`; the
policy SHA-256 is `a1b8ca4c07a217953a506886c82942f3ef56260ffa534b42ddd494dda3c21027`.

Counts: runtime-types 79 errors with no identity change; Python-style 238
errors with only line-location shifts in the report model; architecture
candidates 57 warnings, including one new low-confidence
`design_lint_usb_peer_*` family candidate; input-contracts one warning;
complexity-candidates 23 warnings; module-size-candidates three advisories;
and source-test-coverage 729 information rows (728 unverified, one incomplete).
Pydantic practices, test quality, module-role boundaries, CI workflows, and
shared-utility duplication remain clear. The new family candidate groups six
cohesive USB peer capability/evidence modules sized 44–438 lines; it prompted
a cohesion review and no file split. The source-test increase is dirty-tree
freshness information, not revision-matched test execution.

The source/test map now declares 566 owners, 1,897 edges, and 702 unique test
files. The focused route selection passed 56 tests; Ruff check/format and full
strict project Pyright passed, with zero Pyright diagnostics. `git diff
--check` passed. The first scan attempt selected system Ruff 0.17.4 and was
superseded by the complete project-venv run; this was an invocation correction,
not an Alphus complaint.

The new source-family advisory adds recurrence evidence for existing
source-family context feedback; no complaint ID was added. Existing Alphus
feedback remains in the separate external v458 bundle. No upstream issue, pull
request, or maintainer message was sent. Full consumer CI and exact native
KiCad were not run.

Raw scan profiles and identity comparison are under
`build/alphus-v0.0.2/usb-peer-map-scope-route-resniff-venv-ruff-20261209T052413Z/`.

## USB peer route-map follow-up re-sniff (2026-12-09 05:50 UTC)

The schema-58 USB peer cohort now maps all four active predicate owners to
their catalogued fixture modules and saved-report replay suites. The focused
architecture guard passed, as did Ruff check/format, TOML parsing, and
`git diff --check`. The route adds two source rows and closes the fixture gaps
on the two already-mapped peer-reference and data-crossing owners. It changes
no rule behavior, report schema, policy disposition, or approval semantics.

The checked-out dependency remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the run used Python 3.11.18 and
Ruff 0.16.1. All twelve profile plans/runs plus catalog produced 25 valid JSON
outputs with empty stderr on stable `HEAD` `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`
and a 2,235-row dirty-tree snapshot (status SHA-256
`505f8d70350a312bbf258b2de31afdae6048b7f7d4dc0969af4eede7fa924f35`).
Runtime-types reported 79 errors; Python-style 238 errors; architecture
candidates 57 warnings; input contracts one warning; complexity 23 warnings;
module size three warnings; source/test coverage 742 information records
(741 unverified, one incomplete). Pydantic, test quality, module roles, CI
workflow reuse, and shared-utility profiles were clear. All non-coverage
finding identities match the preceding same-HEAD scan; source/test coverage
increased by 13 information records.

Current remote refs remain v0.0.2 at the pinned commit, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The pinned catalog contains 62
selectors; no newly released gate is available to enable. The known three
main-only candidates remain unreleased. The recurring source-family advisory
matches existing feedback; no new complaint identity or upstream contact
resulted. The external complaint bundle remains separate from this repository.

The first attempt selected system Ruff 0.17.4 and is superseded; only the
complete venv-Ruff run above is used for the comparison. Raw receipts are under
`build/alphus-v0.0.2/usb-peer-owner-map-resniff-venv-ruff-20261209T0550Z/`.

## Focused source/test route resniff — USB data path (2026-12-09 06:05 UTC)

The source/test coverage profile was rerun after adding the active
`usb_data_paths.py` rule-owner row and its catalog fixture/replay edges. Its
plan and run both emitted valid JSON with empty stderr and exit code 0 on the
stable 2,235-row dirty-tree snapshot. The result contains 743 information
records: 742 unverified and one incomplete. This confirms the declaration
change while preserving the distinction from revision-matched test execution.

The route map now contains 569 sources, 1,942 edges, and 721 unique test files.
This is a source/test metadata update only; it does not alter the pinned
Alphus dependency or the gate catalog. The existing source/test feedback
remains open; the profile produced no new complaint identity. The raw focused
plan/run receipts are under
`build/alphus-v0.0.2/usb-data-path-owner-map-resniff-20261209T0605Z/`.

## Current-tree re-sniff — interface owner route closure (2026-12-09 06:25 UTC)

The dependency in `pyproject.toml` and the installed `.venv` distribution both
resolve to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs show v0.0.2 at
that commit, v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The released catalogs remain at
62 selectors and main has the same three unreleased candidates; no new
release-backed gate is available to enable.

All twelve configured profile plans and runs plus the catalog completed with 25 valid JSON outputs
and empty stderr under Python 3.11. The scan used pinned Ruff 0.16.1 and stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; the dirty snapshot contained 2,203 status entries
(status SHA-256 `b04dc6c967a5559432336cc723b8edc500ebad006e214a6bda8f56f114c42521`). Runtime-types
reported 79 errors, Python-style 238 errors, architecture candidates 57 warnings, input-contracts
one warning, complexity 23 warnings, module-size three warnings, and source/test coverage 771
informational records (770 unverified, one incomplete). Pydantic practices, test quality,
module-role boundaries, CI workflow reuse, and shared-utility duplication were clear; source-test
coverage completed with informational records. Every non-coverage finding identity matches the
previous full scan; the source/test increase follows the added route declarations and does not
establish clean revision execution.

The `source-test-coverage` map now has 575 source rows, 2,074 edges, and 742
unique test files. All 91 active interface rule owners have direct rows with
the catalogued fixtures and architecture guard. The focused route and replay
suite passed 92 tests, Ruff check/format passed, and strict project Pyright
returned zero diagnostics. No full CI or native KiCad run was part of this
increment.

No new Alphus complaint was confirmed: the changed source/test records reflect
consumer-tree freshness and map completeness, not an Alphus defect. Existing
complaint evidence remains in the external feedback bundle. No gate, profile,
threshold, or dependency pin changed. Raw plan/run/catalog and Pyright receipts
are under `build/alphus-v0.0.2/interface-owner-route-20261209T0617Z/`.

## Component route map re-sniff — 2026-12-09 07:06 UTC

The development extra and installed distribution remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs
show v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; there is no newer tag. The
current v0.0.2 and v0.0.3 catalogs both contain the same 62 selectors. Main
contains 65, adding only the three unreleased candidates
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
The GitHub releases page
currently lists no packaged releases. No new released gate is available to
enable; the consumer pin and gate policy remain unchanged.

All twelve profile plans and runs plus the catalog completed under Python
3.11.18 and Ruff 0.16.1. The 25 outputs are valid JSON with empty stderr.
The stable scan snapshot is HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`, 2,240 dirty status records, SHA-256
`72c09ddcd8826b16e944b540abd62427d33167bad44cbedfad93ee04c11c9273`; the
before and after snapshots match. Findings: runtime-types 79 errors,
python-style 238 errors, architecture candidates 57 warnings, input contracts
one warning, complexity candidates 23 warnings, module-size candidates three
advisories, and source-test coverage 787 informational records (786
unverified, one incomplete). Pydantic practices, test quality, module-role
boundaries, CI workflows, and shared-utility duplication are clear. The
runtime-types and python-style commands exit 1 because of their configured
findings; they emitted valid reports and no stderr.

Against the previous same-HEAD scan, runtime-type, Python-style,
input-contract, complexity, and module-size finding identities are unchanged;
the 57 source-family names also match. Source-test coverage increased from 771
to 787 as the route map changed and the tree remained dirty. Those information
records do not establish revision-matched test execution. The component route
map now has 613 source rows, 2,000 edges, and 833 unique test files. No new
Alphus complaint identity was confirmed: the route-guard correction addressed
consumer-side source/test attribution, and dirty-tree coverage remains an
existing freshness limitation. Complaint records stay in the separate
external feedback bundle.

The raw catalog, plans, runs, stderr, exit codes, and summary are under
`build/alphus-v0.0.2/component-owner-route-resniff-20261209T0700Z/`.

## Schematic route re-sniff and release-branch gate comparison (2026-12-09 07:57 UTC)

The `pyproject.toml` pin and installed environment remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest version tag is
v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`); its catalog matches
v0.0.2 at 62 selectors. Current main is
`2d23f9785210131b85be5ebddbea8e7f28c47f92` with 65 selectors and no new
candidate beyond `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. Existing consumer-fit trials still classify those
three as unassessed, too narrowly scoped, or inapplicable to this project.

The live `release/v0.1.0` branch at
`d25ded12d33a07858a34a784b9d9e73631dd249a` was installed in an isolated audit
environment and its catalog compared with the pinned, tagged, and main
catalogs. It exposes 60 selectors, adds none, and removes
`source-test-coverage` plus `repeated-numeric-limits`. It has no matching
`v0.1.0` tag. Loading the consumer's current policy fails validation at
`checks.source_test_coverage` (`Extra inputs are not permitted`), so that
branch is not a drop-in upgrade and does not provide an additional gate to
enable. Treat this as an adoption/migration risk pending a deliberate policy
port and route-coverage replacement; no compatibility claim or upstream
complaint is made from this probe.

The pinned full scan completed all twelve configured profile plans and runs
plus catalog: 25 valid JSON outputs, empty stderr, and a stable snapshot on HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa` (2,242 entries, SHA-256
`03e7d60ef99cf524aee80c25cdec9fcc73ff58602dbf599cf78daa25bea033e1`).
Runtime-types reports 79 errors and Python-style 238 errors, so those two
commands exit 1 at configured finding thresholds. Other results: Pydantic
practices 0; architecture candidates 57 warnings; input contracts 1 warning;
complexity 23 warnings; test quality 0; module roles 0; CI workflows 0;
shared utilities 0; module size 3 advisories; source/test coverage 810 info
rows (809 unverified and one incomplete). Every non-coverage finding identity
matches the previous same-HEAD scan. The current map has 617 source rows, 2,030
edges, and 847 unique tests. Coverage findings are dirty-tree freshness and
route metadata, not proof of revision-matched execution.

APL-KT-016 remains open with clarified scope. The v0.0.2 direct-model probe
reports `static-mutable-default-factory` for a static `list`/`dict` factory
and explains Pydantic's per-instance copying of unhashable defaults. A custom
dynamic factory is not reported, and project classes inheriting imported
`StrictModel` do not enter the rule's recognized-model set; adding
`external_model_names = ["StrictModel"]` did not change that result. Thus the
rule gives a narrow example, not enough contextual guidance to choose between
static and dynamic defaults in the consumer's actual model hierarchy. This is
recurrence evidence for APL-KT-016, not a new complaint ID. APL-KT-018/-030
remain the separate imported-type-resolution complaints. No upstream issue,
pull request, or maintainer message was sent.

Raw pinned scan receipts are under
`build/alphus-v0.0.2/schematic-owner-route-resniff-20261209T0745Z/`;
release-branch source and catalog comparison receipts are under
`build/alphus-upstream-audit/release-v0.1.0/` and
`build/alphus-upstream-audit/catalog-v0.1.0.json`. The separate consumer
feedback stage is
`feedback-bundle/v459-stage-20261209T0757Z/`.

## Return owner route full re-sniff (2026-12-09 08:23 UTC)

The pinned development dependency remains Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed environment
reports version 0.0.2 and the same direct URL commit. The return source/test
map now has 622 sources, 2,053 edges, and 858 unique test modules.

All twelve configured profile plans and runs plus the catalog completed with
25 valid JSON outputs and empty stderr on stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The workspace snapshot matched
before and after at 2,243 entries with SHA-256
`9f9512ddbd37585b1ec66d2ff6283039b8277384e04c3f947b8102e870455829`.
Results: runtime-types 79 errors; Python-style 238 errors; Pydantic practices
0; architecture candidates 57 warnings; input contracts 1 warning; complexity
23 warnings; test quality 0; module roles 0; CI workflows 0; shared utilities
0; module size 3 advisories; source/test coverage 817 information rows (816
unverified, one incomplete). Runtime-types and Python-style exit 1 at their
configured finding thresholds. All non-coverage finding identities match the
prior same-HEAD scan; coverage metadata increased with the route map and
remains unverified on this dirty checkout.

No new complaint identity or selector became ready. The main-only candidates
remain unreleased, and the v0.1.0 branch still has no consumer-compatible
replacement for the removed source/test gate. APL-KT-016 remains open. The
external complaint ledger remains separate and records no upstream contact.

The focused coverage plan/run and stable workspace snapshots are under
`build/alphus-v0.0.2/return-owner-source-test-resniff-20261209T0816Z/`.
The complete catalog/profile receipt is under
`build/alphus-v0.0.2/return-owner-route-full-resniff-20261209T0820Z/`.

## Schema-59 return route and full pinned re-sniff (2026-12-09 09:03 UTC)

The development dependency remains pinned to the exact Alphus v0.0.2 tag
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; installed distribution
metadata reports version 0.0.2 and the same direct-URL commit. The pinned
catalog contains 62 selectors. Fresh remote refs still resolve v0.0.3 to
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` to
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.3 catalog remains at 62
selectors and main remains at 65 with the same three untagged candidates:
`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released selector is ready to enable.

All twelve configured profile plans and runs plus catalog completed with 25
valid JSON outputs and empty stderr using Python 3.11 and Ruff 0.16.1. The
first exploratory pass selected system Ruff 0.17.4 and failed the configured
complexity backend version check; that receipt is retained as a superseded
environment diagnostic. The complete venv-correct run is under
`build/alphus-v0.0.2/full-resniff-venv-ruff-20261209T090343Z/`.

The run used HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa` and a stable
2,247-entry workspace status snapshot with SHA-256
`57f12d93f1a7f2934c4ef8dce7ca1f4ffa738f1b255640c181868202bda4a262`. The
policy SHA-256 is
`64c92b8d947e45908f3ec586940001680df990ef0ecd432b1aacee953748195b`.
Results: runtime-types 79 errors; Python-style 238 errors; architecture
candidates 57 warnings; input contracts one warning; complexity candidates 23
warnings; module-size candidates three advisories; source-test coverage 821
information rows (820 unverified, one incomplete). Pydantic practices, test
quality, module-role boundaries, CI workflows, and shared-utility duplication
remain clear. Runtime-type, Python-style, input-contract, complexity, and
module-size finding identities are unchanged from the prior same-HEAD scan;
architecture family names are unchanged. Coverage added four unverified route
records for the return replay/source-test map. Dirty-tree coverage does not
establish revision-matched test execution.

The source/test map now contains 625 source rows, 2,069 edges, and 859 unique
test modules. No dependency, selector, profile, or threshold changed. Detailed
Alphus complaint and pain-point tracking remains outside this repository.

## PCB global-severity route re-sniff (2026-12-09 09:34 UTC)

KiCad-Tooling remains pinned to Alphus v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata reports the
same version and direct-URL commit. A fresh upstream ref query confirms v0.0.3
is still the newest release tag (`997e4641c25339dcf31a510c3122aa50f8309ef1`),
v0.0.2 remains `3435f81aff7abac7716a5780d26319e8f314d61d`, and main remains
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
each have 62 selectors; main has 65, with only the three previously observed
unreleased candidates. No new released gate is ready to enable.

All twelve configured profile plans and runs plus catalog completed: 25 valid
JSON outputs, empty stderr, Python 3.11, Ruff 0.16.1, and a stable 2,248-entry
workspace snapshot with SHA-256
`2be1f5641214aff136b3457907e9e8c388310764fe0025ad683cdde109d71709`. Results:
runtime-types 79 errors; Python-style 238; Pydantic practices 0; architecture
57 warnings; input contracts 1 warning; complexity 23 warnings; test quality,
module roles, CI workflows, and shared-utility duplication 0; module size 3
advisories; source/test coverage 823 information rows (822 unverified, one
incomplete). Every non-coverage finding identity matches the prior same-HEAD
scan. Coverage increased from 821 as the owner/fixture route map changed; these
dirty-tree rows do not prove tests executed on this revision.

This route update maps `pcb_drc_global_severity_review.py` and its eight active
rules to 57 catalogued fixture references across 16 test modules. The focused
fixture and route-guard selection passed 100 tests; no new selector, profile,
threshold, or complaint identity emerged. The source/test coverage context
issue is refreshed in the separate external feedback ledger. Detailed
complaint analysis remains outside this repository. No upstream issue, pull
request, or maintainer message was sent.

Raw outputs: `build/alphus-v0.0.2/pcb-global-severity-route-resniff-20261209T092604Z/`.

## Schema-60 PCB settings replay re-sniff (2026-12-09 10:38 UTC)

The development dependency remains Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Installed metadata confirms the
version and exact direct-URL commit. Fresh refs show v0.0.3 as the newest
release (`997e4641c25339dcf31a510c3122aa50f8309ef1`), v0.0.2 at the pinned
commit, and `main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92`; no v0.0.4 tag
was present. The v0.0.2 and v0.0.3 catalogs have the same 62 selectors. Main
has 65, adding only the unreleased `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` selectors. No new released
gate is ready to enable.

All twelve configured profile plans/runs plus catalog completed with 25 valid
JSON outputs and empty stderr on Python 3.11 with Ruff 0.16.1. The stable
2,254-entry dirty workspace snapshot has SHA-256
`db8fd1c05cefe6d07ad356192be7135c289a04b27395cf49c8fcec0e194b14d8` at HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Results: runtime-types 79 errors;
Python-style 238; Pydantic practices 0; architecture candidates 58 warnings;
input contracts 1; complexity 23; test quality, module-role boundaries,
CI workflows, and shared-utility duplication 0; module-size 3 advisories;
source-test coverage 830 information rows (829 unverified and one incomplete).
Runtime-types and Python-style exit nonzero at configured finding thresholds;
all runs still produced valid JSON and empty stderr. The new report-source model
complexity warning was cleared by factoring its state validator; no other
non-coverage finding identity changed from the prior same-HEAD scan.

Architecture candidates now also report a low-confidence
`design_lint_report_pcb_*` family: six themed validators, 41–182 lines, with no
imports among family members. Keep this as a review cue; the selector is
name-based and the evidence does not show a God file or a boundary failure.
Source-test coverage remains provisional on the dirty tree and does not prove
execution on this revision. APL-KT-033 is refreshed in the separate feedback
ledger; no new complaint ID was established. Detailed complaint tracking stays
outside this repository. No upstream contact was made.

The exact scan and plan receipts are under
`build/alphus-v0.0.2/pcb-global-severity-schema60-resniff-20261209T103350Z/`.

## Custom PCB DRC owner route coverage check (2026-12-09 10:55 UTC)

The active `pcb_dru_rule_review.py` owner now maps seven custom-DRC rules and
46 catalogued fixture references across 17 test modules; its catalog-derived
source/test guard checks the owner, policy, rule catalog, and map. The complete
map has 633 source rows, 2,142 edges, and 896 test modules.

After this route change, the pinned v0.0.2 `test-quality` and
`source-test-coverage` plans/runs completed with valid JSON and empty stderr.
Test-quality reported zero findings. Source/test coverage reported 832 info
rows (831 unverified, one incomplete), including the dirty custom-DRC route.
The focused mapped selection passed 60 tests with six exact-native cases
excluded; two catalog marker/route tests passed. The coverage output still does
not represent that focused run as revision-bound execution evidence, so the
existing APL-KT-033 context issue remains open. No new selector or complaint
ID emerged; no upstream message was sent.

Receipts: `build/alphus-v0.0.2/pcb-dru-owner-route-resniff-20261209T105333Z/`.

## Custom PCB DRC parser inventory re-sniff (2026-12-09 11:12 UTC)

KiCad-Tooling remains pinned to Alphus v0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Installed metadata reports the
same direct-URL commit. A fresh remote tag query still ends at v0.0.3
(`997e4641c25339dcf31a510c3122aa50f8309ef1`); prior catalog comparison found
the same 62 selectors in v0.0.2 and v0.0.3. No newly released gate is ready to
enable.

All twelve configured profile plans and runs plus catalog completed with 25
valid JSON outputs and empty stderr on Python 3.11 with Ruff 0.16.1. The stable
2,256-entry workspace snapshot has SHA-256
`1eb05b458fa528449310a25509b65115a783db87b312999c25caa252be5a1c6e` at HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Results: runtime-types 79 errors;
Python-style 238; Pydantic practices 0; architecture 58 warnings; input
contracts one warning; complexity 23 warnings; test quality, module-role
boundaries, CI workflows, and shared-utility duplication 0; module size three
advisories; source/test coverage 832 information rows (831 unverified, one
incomplete). Non-coverage counts and architecture-family candidates match the
prior same-HEAD scan. Coverage now includes the mapped custom-DRC owner route
and its guard, but the dirty-tree report does not establish execution evidence.

The initial re-sniff attempt selected the host Ruff 0.17.4 instead of the
configured 0.16.1 and produced an invalid complexity result; it was preserved
separately and discarded for gate comparison. The valid rerun placed
`.venv/bin` first on `PATH`. No selector, profile, threshold, dependency, or
complaint identity changed. APL-KT-033 remains open; no upstream contact was
made.

Raw outputs:
`build/alphus-v0.0.2/custom-dru-parser-full-resniff-20261209T111217Z/`.

## Typed custom DRC capture and current full re-sniff (2026-12-09 11:49 UTC)

The development dependency remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed direct-URL metadata
matches. Live refs remain v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The installed catalog has 62
rules. The reviewed v0.0.3 catalog also has 62, while the current main adds
only the three previously reviewed unreleased candidates. No new
release-backed gate is ready to enable.

All twelve configured profile plans and runs plus catalog completed as 25
valid JSON outputs with empty stderr on Python 3.11 and the pinned Ruff 0.16.1
backend. Results: runtime-types 79 errors; Python-style 238 errors; Pydantic
practices 0; architecture candidates 58 warnings; input contracts 1 warning;
complexity 23 warnings; test quality, module-role boundaries, CI workflows,
and shared-utility duplication 0; module size 3 advisories; source/test
coverage 834 information rows (833 unverified, one incomplete). The new
custom-DRC capture modules introduce no non-coverage findings. The coverage
report checked zero relationships on this dirty checkout and does not prove
tests executed on this revision.

The route now declares 635 source rows, 2,146 edges, and 897 unique test files.
The typed capture service uses shared stable-file and byte-digest routines; its
focused capture and route-map selection passed nine tests. Ruff and strict
Pyright passed. Report integration and schema-61 replay remain pending.

Raw outputs: `build/alphus-v0.0.2/user-requested-architecture-goal-final-resniff-20261209T114924Z/`.

## Current full re-sniff and live catalog comparison (2026-12-09 12:08 UTC)

The development pin and installed Alphus distribution both resolve to v0.0.2
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs still show
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; no v0.0.4 tag is present. The
GitHub Releases page is empty.
Fresh catalog runs at the exact v0.0.3 and main commits confirm the pinned
62-selector set is unchanged in v0.0.3. Main has 65 selectors, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Those three remain unreleased, so no new gate is ready to enable.

The full pinned scan completed all twelve profile plans and runs plus catalog
with 25 valid JSON outputs and empty stderr. It used Python 3.11.18 and Ruff
0.16.1 on HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The 4,773-path
tracked/nonignored checkout snapshot matched before and after the scan at
SHA-256 `8aadef74033b72ce74bba7196532375a94494e7e442b8ddf87e42b4866dadcd2`.

Results: runtime-types 79 errors; Python-style 238 errors; Pydantic practices
0; architecture candidates 58 warnings; input contracts 1 warning; complexity
23 warnings; test quality, module-role boundaries, CI workflows, and shared
utility duplication 0; module size 3 advisories; source/test coverage 834
informational rows (833 unverified, one incomplete, zero checked). Normalized
finding identities match the prior same-HEAD scan across all twelve profiles.
The dirty-tree coverage output remains route/freshness metadata and does not
prove test execution on this revision.

The Python-style run emitted no opaque-mapping finding. The empty
`opaque_boundary_paths` setting means no paths are exempted; the checker still
scans its configured non-test Python sources. Its annotation-pattern result
does not establish that every runtime or semantic mapping contract is explicit.

This refreshes the existing APL-KT-033 context issue without adding a complaint
ID. APL-KT-016's `default` versus `default_factory` behavior was not probed in
this re-sniff. No upstream issue, pull request, or maintainer message was sent.
Detailed complaint tracking remains in the separate external feedback bundle.

Raw plans, runs, catalogs, upstream comparisons, and live refs are under
`build/alphus-v0.0.2/user-requested-current-full-resniff-20261209T1208Z/`.

## Current schema-61 re-sniff (2026-12-09 12:59 UTC)

The dependency remains pinned and installed at Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The 12:52 UTC re-sniff completed
the twelve configured profile plans and runs plus catalog as 25 JSON outputs
with empty stderr on a stable 4,780-path checkout snapshot. The first
complexity run reported an operational failure because its child process
resolved host Ruff 0.17.4 while the configured backend requires 0.16.1. After
placing `.venv/bin` first on `PATH`, the corrected profile run completed with
23 warnings, matching the prior complexity baseline; its plan and run outputs
also have empty stderr. This was a local tool-resolution correction, not an
Alphus complaint.

Counts after the corrected complexity run: runtime-types 79 errors;
Python-style 238 errors; Pydantic practices 0; architecture candidates 59
warnings; input contracts one warning; complexity 23 warnings; test quality,
module-role boundaries, CI workflows, and shared-utility duplication 0;
module-size candidates three warnings; source/test coverage 838 information
rows (837 unverified, one incomplete, zero checked). The one additional
architecture candidate groups the new `pcb_dru_*` modules. Alphus labels it a
low-confidence advisory; it is a candidate for ownership review and does not
establish a God file or ownership defect. The four added source/test
declarations are unverified because the checkout is dirty. Coverage does not
claim the focused tests were executed on a clean revision.

Fresh tag/catalog review found no release-backed selector to enable. v0.0.3
still matches the pinned v0.0.2 catalog at 62 selectors; current main has 65,
including only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` as unreleased additions. The empty
`opaque_boundary_paths` setting continues to mean no exempt paths; it does
not disable that scan. The existing APL-KT-033 source/test-context complaint
continues without a new complaint identity. No upstream issue, pull request,
or maintainer message was sent.

Raw outputs: `build/alphus-v0.0.2/custom-drc-schema61-full-resniff-20261209T1252Z/`.

## Schema-62 report route and pinned-gate recheck (2026-12-09 13:58 UTC)

The consumer pin remains Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; `pyproject.toml` and installed
direct-URL metadata agree. Fresh remote refs still show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The reviewed v0.0.3 catalog
remains the same 62 selectors as the pin; current main remains at 65 with only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix` as
unreleased additions. The official Alphus Releases page
has no release entry. No newly released gate is ready to enable; the existing
package-boundaries and repeated-numeric-limits candidates remain deferred.

The schema-62 `pcb.drc_exclusion_present` route now retains the complete
settings scan, binds it to project source inventory, replays the exact saved
candidate projection, and blocks a complete report when capture fails. The
focused schema-62 and adjacent DRC route selection passed 46 tests; Ruff,
formatting, `py_compile`, and strict Pyright passed. A broader report-model
architecture assertion still observes the accumulated report module at 705
lines against its recorded 578-line ceiling. This increment extracted 17 lines
from that module; neither the ceiling nor module boundaries were changed to
chase line counts. Full consumer CI and native KiCad were not run.

The full pinned v0.0.2 re-sniff completed all twelve configured profile plans
and runs plus catalog with 25 valid JSON outputs and empty stderr on a stable
4,787-path snapshot at HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Counts: runtime-types 79 errors;
Python-style 238 errors; Pydantic practices 0; architecture candidates 59
warnings; input-contracts 1 warning; complexity candidates 23 warnings;
test-quality, module-role boundaries, CI workflows, and shared-utility
duplication 0; module-size candidates 3 warnings; source/test coverage 847
informational findings (846 unverified, one incomplete, zero checked). The
runtime-type, Python-style, input-contract, complexity, and module-size finding
identities match the preceding corrected scan; architecture family names are
unchanged. The source/test map grew from 639 sources / 2,164 edges / 899 unique
test modules to 646 / 2,202 / 903. The net nine additional informational rows
describe declared routes on this dirty checkout; they do not show that the
focused tests ran on a clean revision. This refreshes the existing APL-KT-033
source/test-context complaint and adds no complaint ID. APL-KT-016's
`default` versus `default_factory` behavior probe was not repeated. No upstream
issue, pull request, or maintainer message was sent.

Raw plans, runs, catalogs, and snapshot summary:
`build/alphus-v0.0.2/pcb-drc-exclusion-schema62-final-resniff-20261209T1358Z/`.

## SA-05 — PCB measurement source/test map refresh (2026-12-09 14:13 UTC)

The pinned Alphus v0.0.2 catalog still has 62 selectors. A targeted re-sniff
ran plans and profiles for Python style, architecture candidates, test quality,
module-role boundaries, module size, and source/test coverage, plus catalog:
13 valid JSON outputs with empty stderr on a stable 4,788-path snapshot at
HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Python-style remains at 238
errors with identical finding identities; architecture remains at 59 warnings
with unchanged family names; test-quality and module-role boundaries remain at
zero; module-size remains at three warnings. No selector or new gate resulted.

The source/test map now has 650 sources, 2,236 edges, and 920 unique test
modules. Its profile reports 864 information rows (863 unverified, one
incomplete, zero checked), up from 847. The increase records the newly mapped
PCB measurement owner and fixture routes on a dirty checkout. It is not proof
that those tests executed; the separate focused run passed 126 tests with
eight exact-native cases deselected. This continues APL-KT-033's source/test
context complaint without adding a complaint ID. APL-KT-016's
`default`/`default_factory` behavior was not probed. No upstream contact was
made.

The focused work maps the five schema-55 PCB measurement owners to their
catalogued fixture suites and shared report replay test. It adds a catalog-
derived architecture guard and changes no predicate, report schema, or policy
meaning. Ruff, formatting, targeted strict Pyright, and `git diff --check`
passed. Exact native KiCad and full consumer CI were not run.

Raw selected plans and runs: `build/alphus-v0.0.2/pcb-measurement-owner-map-20261209T1413Z/`.

## SA-08 — full v0.0.2 re-sniff and v0.0.3 gate comparison (2026-12-09 15:03 UTC)

The development extra and installed package remain pinned to Alphus v0.0.2 at
3435f81aff7abac7716a5780d26319e8f314d61d; the live v0.0.2 tag resolves to
that commit. The v0.0.3 release tag is 997e4641c25339dcf31a510c3122aa50f8309ef1.
Fresh isolated catalog runs for v0.0.2 and v0.0.3 returned 62 rules each, with
the rule records identical and no added or removed selectors. The v0.0.3
feature-owned check morphology work is an upstream architecture reference; its
“Test layout” documentation is not a selectable gate. The unchanged main ref
remains 2d23f9785210131b85be5ebddbea8e7f28c47f92; its previously captured
catalog has three main-only candidates (argparse-precedence,
environment-boundary, and euler-rotation-matrix). They remain unreleased,
so there is no new gate to enable.

The full pinned run planned and executed all twelve configured profiles plus
the catalog: 25 valid JSON outputs with empty stderr on HEAD
08d8d1334f5d8b0b058ff2bac494a1d844b05baa. The union of profile-selected
inputs and the two policy files contained 3,595 paths and remained stable at
SHA-256 e25b29195636604db8ece4fa3669804df9a7d09605bd743c905959ff8c789f4f.
Counts: runtime types 79 errors; Python style 238 errors; Pydantic practices
zero; architecture candidates 59 warnings; input contracts one warning;
complexity 23 warnings; test quality, module roles, CI workflows, and shared
utility duplication zero; module size three warnings; source/test coverage 870
information rows (869 unverified, one incomplete, zero checked). The current
map has 655 sources, 2,283 edges, and 935 unique test modules. These coverage
rows declare routes and freshness; they do not prove tests ran on a clean
revision.

The first full-run attempt observed tests/test_usb_c_ports.py change while
the scan was running and was discarded. The stable rerun above followed. This
refreshes APL-KT-033 without adding a complaint ID. APL-KT-016's
default/default_factory behavior probe was not repeated. No upstream
issue, pull request, or maintainer message was sent.

Raw plans, runs, catalogs, and selected-input manifests:
build/alphus-v0.0.2/full-resniff-schema44-stable-20261209T1503Z/.

## Gate re-sniff and source-route update (2026-12-09 16:49 UTC)

The `pyproject.toml` development dependency and active virtual environment both
resolve Alphus v0.0.2 at commit `3435f81aff7abac7716a5780d26319e8f314d61d`.
The fresh live version tags end at v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`);
there is no newer version tag. Isolated catalog runs return 62 rules for both
the pinned v0.0.2 and published v0.0.3, with identical rule records. Current
`main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92` returns 65 rules and adds
three unreleased candidates: `argparse-precedence`, `environment-boundary`,
and `euler-rotation-matrix`. No new released selector is available to enable;
the pin and twelve configured profiles remain unchanged.

All twelve profile plans and runs plus catalog completed as 25 valid JSON
outputs with empty stderr. The runtime-types and python-style runs returned
findings-threshold exit code 1 with 79 and 238 errors. Other results: Pydantic
practices 0, architecture candidates 59 warnings, input contracts 1 warning,
complexity 23 warnings, test quality 0, module-role boundaries 0, CI workflows
0, shared-utility duplication 0, module-size candidates 3 advisories. No
recognized opaque-mapping finding appeared. This does not prove that every
runtime mapping has an explicit semantic contract, and the advisory reports do
not prescribe module splits.

The source/test map declares 676 sources, 2,400 edges, and 962 unique test
modules. The source-test profile reports 920 informational rows (919
unverified, one incomplete aggregate, zero checked) because the checkout is
dirty. These are route and freshness records, not evidence that the tests ran
on a clean revision. The union of selected files from all profile plans plus
`quality-gates.toml` and `pyproject.toml` contains 3,610 paths and was stable at
SHA-256 `d4cb5feb01765f8dfc8d9f95b79da99d24b659d594e4cd27f23468a402e6f1c5`.
Two architecture documents changed during the run, but neither was selected by
a configured profile.

The saved-report route now replays differential-pair and signal-path findings
from their typed source-bound reports through the canonical candidate owner.
The focused report, architecture, and DRC slice passed 83 tests; exact-native
tests were excluded. Ruff and `git diff --check` passed. No full consumer CI or
exact-native KiCad run was performed. This route change is consumer
architecture work, not a new Alphus complaint identity. APL-KT-033 remains
open; APL-KT-016's `default` versus `default_factory` behavior probe was not
repeated. No upstream issue, pull request, or maintainer message was sent.

Raw selected plans, runs, catalog, per-file snapshots, selected-input digest,
and live catalog comparison are under
`build/alphus-v0.0.2/pcb-drc-rule-coverage-replay-instrumented-resniff-20261209T164011Z/`.

## Source/test profile refresh after the mechanical-edge map update (2026-12-09 16:55 UTC)

The twelve-profile v0.0.2 run above preceded the newest source-map-only edit.
The current map declares 679 sources, 2,418 edges, and 967 unique test
modules. Catalog plus a fresh `source-test-coverage` plan/run completed with
three valid JSON outputs, empty stderr, and exit code zero. It reports 925 info
rows (924 unverified and one incomplete aggregate; zero checked).

The selected source-test input set comprises the mapped source and test paths
plus `quality-gates.toml` and `pyproject.toml`: 1,648 paths, stable at SHA-256
`de7e22d1428298277415ddcfaaf005e546518b283d71bfa204867ac30564a7c4`. The
full twelve-profile findings remain from the immediately preceding run; the
post-run change was limited to source/test relationships. This refreshes route
freshness only and is not evidence that these tests executed at a clean
revision.

The focused DRC report and ownership slice was rerun after the map change and
passed 84 tests, excluding exact-native tests. Ruff and `git diff --check`
passed. No new released Alphus selector or complaint identity resulted. See
[the current architecture execution checkpoint](ARCHITECTURE_EXECUTION_PLAN.md).

Raw source-test receipt:
`build/alphus-v0.0.2/latest-map-source-test-final-resniff-20261209T165335Z/`.

## Schema-66 thermal-pad replay and full current-tag re-sniff (2026-12-09 17:33 UTC)

The tooling checkout and installed distribution both use Alphus v0.0.2 at
commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the current
`pyproject.toml` pin and installed `direct_url.json` agree. A fresh upstream
tag listing shows v0.0.3 is the newest version tag. Its catalog has the same
62 selectors as v0.0.2. Current main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92` has 65 selectors, adding only the
unreleased candidates `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. The official GitHub Releases page
has no release entry. No new released gate is available to enable, and no
selector or profile was changed.

The full v0.0.2 scan ran all twelve configured profile plans and runs plus the
catalog: 25 valid JSON outputs, all with empty stderr. The union of selected
profile paths plus `quality-gates.toml` and `pyproject.toml` contained 3,617
paths and was stable at SHA-256
`f870476ab37fda0f6cf97b89647b780e403011827dd62db0d40c26067cc8ec13`.

Profile results: runtime-types 79 errors; Python-style 238 errors; Pydantic
practices 0; architecture candidates 60 warnings; input-contracts 1 warning;
complexity candidates 23 warnings; test-quality 0; module-role boundaries 0;
CI workflows 0; shared-utility duplication 0; module-size candidates 3
warnings; source-test coverage 945 information findings (944 unverified plus
one incomplete aggregate, with zero checked, missing, or explicitly excluded
relationships). The runtime-type and Python-style finding counts are unchanged
from the prior full scan. The source-family profile adds one low-confidence
`design_lint_pcb_thermal_*` naming-family advisory. It is evidence for a
semantic ownership review, not a reason to split modules by size. Module-size
findings are unchanged.

The first complexity-profile invocation picked system Ruff 0.17.4 and the
configured backend rejected it; the run was repeated with the project's
`.venv/bin/ruff` 0.16.1 ahead on `PATH`. The corrected profile completed with
the same 23 warnings as the previous scan, with no backend error.

The updated schema-66 source/test map contains 690 sources, 2,519 edges, and
982 unique test modules. A source-test-only snapshot of its 1,674 mapped source
and test paths plus the two policy files was stable at SHA-256
`d8170ee2189398adf6fb49437a3579fe4250d4c5b02a72c755e244069fefbdfe`. The
profile's 944 unverified rows reflect this dirty checkout and do not prove
test execution on a clean revision. The focused thermal report and source-map
slice passed 116 tests, excluding exact-native KiCad.

This updates evidence for existing complaint APL-KT-033; the thermal filename
family did not justify a new complaint ID. APL-KT-016's `default` versus
`default_factory` behavior probe was not repeated. No upstream issue, pull
request, or maintainer message was sent.

Raw plans, runs, catalogs, selected-input snapshots, and current tag/catalog
comparison:
`build/alphus-v0.0.2/full-thermal-pad-replay-resniff-20261209T1730Z/`.

## Re-sniff after schema-66 route (2026-12-09 17:58 UTC)

`pyproject.toml` and the installed distribution still resolve the development
dependency to Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`.
The live tags remain v0.0.1, v0.0.2, and v0.0.3; v0.0.3 has the same 62
selectors as v0.0.2. Current `main` remains at
`2d23f9785210131b85be5ebddbea8e7f28c47f92` with three unreleased additions (`argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`). GitHub's Releases page
has no release entries. No new release-backed gate is available to enable.

All twelve configured profiles were planned and run again, producing 25 valid
JSON outputs with empty stderr on HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. Their twelve run documents are
identical to the immediately prior schema-66 scan. The selected input set
contained 3,617 paths and stayed stable during execution. Counts remain:
runtime types 79 errors; Python style 238 errors (155 legacy-Pydantic-field,
66 local-import, 13 mutable-constant, two unslotted-dataclass, one
concrete-input, and one os-path finding); Pydantic practices 0;
architecture candidates 60 warnings; input contracts one warning; complexity
23 warnings; test quality, module roles, CI workflows, and shared-utility
duplication 0; module-size candidates three advisories; source/test coverage
945 info rows (944 unverified and one incomplete aggregate).

The scan continues existing complaint evidence: all 79 runtime-type finding
objects have null structured `path` and `line` despite embedding coordinates
in their messages (APL-KT-002); Python style again labels
`pin_connectivity_models.py:40` `legacy pydantic fields` for its supported
`Field(default_factory=...)` declaration (APL-KT-007). The broad mapping
contract and source/test context concern remains APL-KT-033; no opaque-mapping
completeness claim follows from an absent finding. APL-KT-016's behavior-level
`default`/`default_factory` guidance probe was not repeated. No new complaint
ID was added and no upstream issue, pull request, or maintainer message was
sent. Detailed complaint tracking and this raw scan are in the separate v475
feedback bundle.

The latest global static source/test-route audit covers 291 active design-lint
rules in seven themes, resolving all 3,210 catalogued fixture references to
mapped test modules with zero missing owner-to-fixture edges. This is route
declaration evidence only. Dirty-checkout coverage observations do not prove
test execution on a clean revision. Raw plans and runs are under
`build/alphus-v0.0.2/goal-continuation-tag-resniff-20261209T1758Z/`.

## Product project scope and current gate trial (2026-12-09 18:35 UTC)

`pyproject.toml` and installed direct-URL metadata still pin Alphus v0.0.2 to
commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The upstream v0.0.3 tag
now resolves to commit `997e4641c25339dcf31a510c3122aa50f8309ef1`; its
catalog remains selector-identical to v0.0.2 at 62. The direct
v0.0.2 tag and
v0.0.3 tag pages
confirm those verified tag commits. This corrects the earlier web-index note
that there were no release entries.

Current upstream `main` is `2d23f9785210131b85be5ebddbea8e7f28c47f92`
(`0.0.4.dev132`) and adds three unreleased selectors: `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. A temporary current-main
installation compared its catalog with the pinned v0.0.2 catalog: 65 versus 62
selectors, with exactly those three main-only additions.

The project-wide provisional `argparse-precedence` trial selected
`kicad_tooling/**/*.py` and produced 56 informational
`argparse-precedence-unassessed` findings and no precedence-risk findings. Of
those records, 53 cite dynamic parser metadata, two cite assignment
annotations, and one cites a definition-time expression. A counterfactual copy
of the sole `ci_hosted.py` subparser entry point with only its display
description made literal still reports the documented unsupported `type=Path`
conversion. This is a consumer-fit limitation, not a demonstrated Alphus
defect; the candidate remains disabled and no new complaint ID was added.
`environment-boundary` requires exact consumer-owned child-command contracts;
`euler-rotation-matrix` has no matching project domain. No new gate was enabled.

After the `ProductRepository` source-scope invariant and its source/test map
update, the pinned `source-test-coverage` profile completed with 945
unverified relationships, zero missing, zero excluded, and one incomplete
aggregate. The dirty checkout makes this freshness metadata, not
revision-matched execution evidence; it refreshes APL-KT-033 without a new
complaint ID. The external feedback ledger now carries this gate-fit
observation separately from the KiCad project backlog.

Focused validation passed 19 repository/release tests, Ruff check/format, and
strict Pyright for the two changed production files. Full-package strict
Pyright reported 559 diagnostics in other files in the dirty checkout. Markdown
lint still reports existing issues in the long architecture backlog and
execution-plan documents; unrelated sections were left unchanged. Exact native
KiCad and full consumer CI were not run.

Raw inputs and the isolated current-main gate trial are under
`build/alphus-main-gate-probe/`; the pinned source-test plan and run are under
`build/alphus-main-gate-probe/pinned-v0.0.2/`.

## User-requested full re-sniff (2026-12-09 18:52 UTC)

The development extra and installed distribution both remain pinned to the
upstream v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh
remote refs still end at v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`)
and main (`2d23f9785210131b85be5ebddbea8e7f28c47f92`). The v0.0.3 catalog is
unchanged from v0.0.2 at 62 selectors; main has 65 with only the three known
unreleased candidates: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released selector is available to enable.

All twelve profile plans and runs plus catalog completed as 25 valid JSON
outputs with empty stderr on HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`. The 3,619 selected Python paths
and their contents stayed stable during the scan. Finding identities match
the preceding same-HEAD scan. Counts are 79 runtime-type errors, 238
Python-style errors, 60 architecture advisories, one input-contract warning,
23 complexity advisories, three initializer advisories, and zero findings in
Pydantic practices, test quality, module roles, CI workflow reuse, and shared
utility duplication. Source/test coverage has 946 informational rows (945
unverified and one incomplete aggregate), with zero checked, missing, or
excluded relationships. The dirty checkout prevents revision-matched
execution evidence; this refreshes existing complaint APL-KT-033.

The scan also refreshes existing complaint evidence: all 79 runtime-type
records still have null structured `path` and `line` fields even though their
messages embed source coordinates (APL-KT-002), and
`pin_connectivity_models.py:40` still classifies
`Field(default_factory=dict)` as a legacy Pydantic field (APL-KT-007). The
behavior-level `default` versus `default_factory` guidance concern
(APL-KT-016) was not evaluated by this static scan. No new complaint ID was
opened, and no upstream communication was sent. Detailed complaint tracking
remains in the separate Alphus feedback workspace. Raw reports are under
`build/alphus-v0.0.2/user-requested-full-resniff-20261209T1847Z/`.

## Re-sniff after ProductRepository index routing (2026-12-09 19:16 UTC)

The v0.0.2 pin and installed direct-URL metadata remain at exact commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs still list
v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`) as the latest version tag
and main at `2d23f9785210131b85be5ebddbea8e7f28c47f92`. The released catalogs
remain selector-identical at 62; main has only the three known unreleased
candidates. No new released selector is available to enable.

After the ProductRepository index contract change, all twelve profile plans
and runs plus catalog again completed as 25 valid JSON outputs with empty
stderr on a stable 3,619-path snapshot. Finding identities match the prior
full scan exactly: 79 runtime-type errors, 238 Python-style errors, 60
architecture advisories, one input-contract warning, 23 complexity advisories,
three initializer advisories, and 946 source/test information rows (945
unverified, one incomplete). Pydantic practices, test quality, module roles,
CI workflow reuse, and shared-utility duplication remain clear. The new
index-contract tests are already in the mapped product repository suite; the
dirty checkout still prevents the coverage profile from proving execution.

Complaint and tool-feedback triage remain in the separate external Alphus
feedback bundle; this repository history records only gate availability and
scan evidence. No upstream contact was sent. Raw reports are under
`build/alphus-v0.0.2/product-index-identity-route-resniff-20261209T1912Z/`.

## Gate review snapshot (2026-12-09 20:30 UTC)

The development requirement and installed package remain pinned to the published
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The latest published
tag remains v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`; its reviewed
catalog remains selector-identical to v0.0.2 at 62 selectors. Current upstream
main is `2d23f9785210131b85be5ebddbea8e7f28c47f92` with 65 selectors. Its three
main-only candidates remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; none is newly released, so none was enabled.

A post-product-netlist-identity sweep ran all twelve configured profiles and
the catalog on Python 3.11.18 with Ruff 0.16.1. All 25 outputs were valid JSON
and stderr was empty. The before-snapshot of 3,626 selected Python paths
became 3,627 after the run: `pcb_gerber_x2_authorization.py` changed and
`pcb_gerber_x2_release_inputs.py` was added. Treat the results as an unstable
dirty-tree snapshot, not a baseline comparison.

Observed counts were 80 runtime-type errors, 242 Python-style errors, 60
architecture advisories, 23 complexity advisories, three input-contract
advisories, three initializer advisories, and 948 source-test information
records. Pydantic practices, test quality, module-role boundaries, CI workflow
reuse, and shared-utility duplication were clear. No opaque-mapping finding was
emitted; this static result does not establish that every mapping has an
explicit semantic contract. The source-test profile reports 947 unverified
records and one incomplete aggregate because the checkout is dirty; it does
not establish clean-revision test execution.

The current-main candidate probes returned informational `unassessed` results
on representative files: `argparse-precedence` could not classify dynamic
parser metadata in `ci_hosted.py`, and `environment-boundary` could not assess
the `scripts/ci.py` launch route through its helper and imports. These are
within the candidate rules' documented analysis limits; they do not justify
enabling either unpublished selector.

The scan receipt is under
`build/alphus-v0.0.2/user-requested-netlist-owner-resniff-20261209T2030Z/`.
Full CI and exact native KiCad were not run.

## Source/test route recheck after snapshot ownership (2026-12-09 20:57 UTC)

After adding the explicit `generation.py` source-to-test route, the pinned
v0.0.2 `source-test-coverage` profile returned valid JSON with exit code 0,
zero errors, and zero warnings. It reports 949 informational records: 948
unverified relationships and one incomplete aggregate. The count increased by
one because this change declares another source/test relationship. The new
`generation.py` row is itself unverified because the working tree is dirty;
the profile does not claim that the mapped tests ran against a clean revision.

The snapshot regression and its mapped route passed in the focused local test
run. No new Alphus selector or gate was enabled: the earlier full re-sniff
found v0.0.3 selector-identical to the v0.0.2 pin, with only the same three
unreleased candidates on main. A live ref check at this checkpoint returned
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; the pinned catalog still contains
62 rules. This continues the existing APL-KT-033 source/test-context concern;
no new complaint ID or upstream contact was made.
Raw profile output is under
`build/alphus-v0.0.2/generation-snapshot-source-route-resniff-20261209/source-test-coverage.json`.

## Full pinned re-sniff after snapshot identity changes (2026-12-09 21:10 UTC)

Fresh refs still point to v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The installed v0.0.2 catalog has
62 rules. The release catalog is selector-identical to the pin; main still has
only the three known unreleased candidates. No new released gate was available
to enable.

All twelve profile plans and runs plus the catalog completed as 25 valid JSON
outputs with empty stderr. Before a focused typing correction, the profile
counts were runtime-types 80 errors; Python-style 245 errors; Pydantic
practices 0; architecture candidates 61 warnings; input contracts 6 warnings;
complexity 23 warnings; test-quality, module-role boundaries, and CI workflows
0; shared-utility duplication 1 error; module-size candidates 3 warnings; and
source/test coverage 949 information records. The latter comprise 948
unverified relationships and one incomplete aggregate. Threshold exit 1 was
returned for the profiles with errors, while their JSON output remained valid.

The new snapshot helper's concrete `set[str]` parameter caused one Python-style
finding and one input-contract warning. It now declares
`collections.abc.Set[str]` as `AbstractSet[str]`, matching its read-only use.
The follow-up Python-style profile dropped to 244 errors and input contracts to
5 warnings; neither report names `generation.py`.

The other new findings are concentrated in four currently untracked Gerber
route modules. Compared with the 20:30 receipt, Python-style shows four added
and two removed finding identities, and input contracts shows four added and
two removed. The shared-utility error names
`pcb_gerber_x2_release_inputs.py:_expected_file_function` and
`pcb_gerber_x2_topology.py:_expected_file_function`. These files have separate
in-flight changes and were left untouched in this snapshot-route slice. The
cross-scan results are a dirty-tree diagnostic, not a stable baseline or a
clean-revision comparison. Full CI and exact native KiCad were not run.

The six focused snapshot/publication tests passed. Ruff check and formatting,
strict Pyright for `generation.py`, and Rumdl for the updated snapshot route
passed. The source capture now returns the frozen, typed `SourceHashInventory`.
A final four-profile rerun after this typing change reported 80 runtime-type
errors, 244 Python-style errors, five input-contract warnings, and 949
source/test information records; `generation.py` appears only as unverified
source/test evidence because the checkout is dirty. No Alphus gate or threshold
changed, and no complaint ID was added.
This continues APL-KT-033's source/test-context concern. Raw profile receipts
are under
`build/alphus-v0.0.2/snapshot-source-route-full-resniff-20261209T2110Z/` and
`build/alphus-v0.0.2/snapshot-source-route-contract-followup-20261209T2110Z/`;
the final profile check is under
`build/alphus-v0.0.2/snapshot-source-route-final-profile-check-20261209T2118Z/`.

## User-requested tag and gate re-sniff (2026-12-09 21:34 UTC)

The development dependency still pins the exact commit behind Alphus v0.0.2,
`3435f81aff7abac7716a5780d26319e8f314d61d`, and the installed distribution
reports version 0.0.2 with matching direct-URL metadata. The complete live tag
list has version tags v0.0.1, v0.0.2, and v0.0.3, plus two non-versioned
`quality-gate/*` tags. The live v0.0.3 ref remains
`997e4641c25339dcf31a510c3122aa50f8309ef1`; current main remains
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The reviewed released catalogs
remain selector-identical at 62 rules; main has the same three known
unreleased candidates. No new released selector is ready to enable. The two
non-versioned tag builds install, but neither supports `--catalog`, so their
selectors cannot be compared through the current catalog contract; they remain
disabled. No quality-gate policy or threshold changed.

All twelve profile plans and runs plus the catalog completed twice as 25 valid
JSON outputs per pass with empty stderr. The second pass used Python 3.11 and
Ruff 0.16.1. Its before/after snapshots had the same 3,633 Python paths and
2,350 Git status rows, but `tests/test_pcb_gerber_x2_topology.py` changed while
the scan was running. The first pass also observed concurrent test-file
changes. Finding identities and counts match between the two new passes; treat
them as dirty-tree diagnostics rather than a stable baseline.

The second pass reports 80 runtime-type errors, 244 Python-style errors, 61
architecture-candidate warnings, five input-contract warnings, 23 complexity
warnings, one shared-utility duplication error, three module-size advisories,
and 949 source/test information rows. Pydantic practices, test quality,
module-role boundaries, CI workflows, and shared-utility duplication aside
from the one duplicate are otherwise clear. The 949 source/test rows comprise
948 unverified relationships and one incomplete aggregate; no relationship
was checked on this dirty checkout. All 80 runtime-type finding objects still
have null structured `path` and `line` fields while their messages include
coordinates. No opaque-mapping annotation finding appeared; that does not
establish that runtime mapping contracts are semantically explicit.

The duplicate-helper finding names
`pcb_gerber_x2_release_inputs.py:_expected_file_function` and
`pcb_gerber_x2_topology.py:_expected_file_function`; those in-flight consumer
files were left untouched. These observations continue existing external
complaint threads only; the complaint ledger remains outside KiCad-Tooling.
Full CI and exact native KiCad were not run. Raw outputs and per-file input
manifests are under
`build/alphus-v0.0.2/user-requested-tag-resniff-stable-check-20261209T213421Z/`;
the earlier concurrent-change pass is under
`build/alphus-v0.0.2/user-requested-tag-resniff-20261209T213126Z/`. Candidate
tag catalog probes are under
`build/alphus-v0.0.2/tag-catalog-probe-20261209/`.

## Focused snapshot CLI source/test route (2026-12-09 21:59 UTC)

The typed snapshot text formatter is now routed from `kicad_tooling/hardware.py`
to `tests/test_hardware_cli.py` in `quality-gates.toml`. The focused
`source-test-coverage` plan and run completed with valid JSON and empty stderr;
the report grew from 949 to 950 information rows and marks the new hardware
route `unverified` because the source is dirty. The seven CLI tests and two
subtests passed, but the profile does not bind that run to a clean source
revision. This is source/test freshness metadata and does not establish test
execution from the Alphus report. Complaint tracking remains in the separate
feedback ledger. No gate or threshold changed. Raw plan/run outputs are under
`build/alphus-v0.0.2/snapshot-cli-presentation-final-route-20261209/`.

## Current pinned gate and complaint re-sniff (2026-12-09 22:05 UTC)

`pyproject.toml` still pins Alphus by the exact v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata reports 0.0.2
with that same direct-URL commit. Fresh remote refs show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. An isolated install of the live
v0.0.3 tag reports the same commit and version. Its catalog has 62 selectors,
identical to v0.0.2. No new released selector is available to enable. Current
`main` has 65 selectors, adding only the unreleased
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
Those remain candidates for review after a release; no policy or dependency
change was made.

The live v0.0.3 tag and current `main` both omit `test-layout`. Earlier
`test-layout` trial results came from the stale local tag target
`186323772564aab918a3519265b4043762f50200`, not the currently published
v0.0.3 target, and are not evidence for the current released catalog.

All twelve configured profile plans and runs plus catalog completed as 25
valid JSON outputs with empty stderr on Python 3.11.18 and Ruff 0.16.1. On this
dirty checkout (2,291 Git status entries at scan start), the profiles reported
80 runtime-type errors, 244 Python-style errors, 61 architecture-family
warnings, five input-contract warnings, 23 complexity warnings, one duplicate
helper error, three initializer advisories, and 950 source/test information
records. Pydantic practices, test quality, module-role boundaries, and CI
workflow reuse were clear. The source/test records comprise 949 unverified
relationships and one incomplete aggregate; none was checked. This is a
provisional dirty-tree diagnostic, not a stable baseline or proof of
revision-matched test execution.

The scan refreshes existing consumer complaints only. All 80 runtime-type
finding records still have null structured `path` and `line` even though the
message includes coordinates (APL-KT-002). The architecture and input-contract
profiles returned 61 and five advisory records (APL-KT-003 and APL-KT-010).
No opaque-mapping finding appeared; this does not establish complete semantic
mapping coverage. The scan did not exercise the behavior question about
Pydantic `default` versus `default_factory` (APL-KT-016). The source/test
profile continues the distinction between declared routes, freshness, and
actual test execution (APL-KT-033). No new complaint ID was assigned and no
upstream issue, pull request, or maintainer message was sent. Full CI and exact
native KiCad were not run.

Raw profile outputs and catalog comparison are under
`build/alphus-v0.0.2/full-resniff-20261209T2205Z/`,
`build/alphus-v0.0.3-gate-probe-20261209T2205Z/`, and
`build/alphus-main-gate-probe-20261209T2205Z/`.

## SA-08 — review-handoff source-basis re-sniff (2026-12-09 22:42 UTC)

The development dependency and installed distribution still resolve to
Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The v0.0.3
tag catalog has the same 62 selectors as the pin. Live `main`
remains at `2d23f9785210131b85be5ebddbea8e7f28c47f92` with only the same three
unreleased selectors: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No new released selector is available to enable.

All twelve profile plans and runs plus the catalog completed as 25 valid JSON
outputs with empty stderr, using Python 3.11 and pinned Ruff 0.16.1. On dirty
HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa` (2,294 Git status entries at
scan start), the profiles report 80 runtime-type errors, 246 Python-style
errors, 61 architecture warnings, seven input-contract warnings, 23 complexity
warnings, one shared-helper duplication error, three initializer advisories,
and 952 source/test information records. Pydantic practices, test quality,
module-role boundaries, and CI workflow reuse are clear. Threshold exits are
nonzero for runtime types, Python style, and shared-helper duplication; the
reports are valid findings, not command or configuration failures.

Source/test coverage has 951 unverified relationships and one incomplete
aggregate, with zero checked. It cannot bind the focused handoff tests to this
dirty revision. Compared with v484, the two additional style and input-contract
findings are in untracked Gerber route files; handoff-related runtime finding
coordinates shifted with source edits but the runtime count stayed at 80. No
opaque-mapping finding appeared, which does not establish complete semantic
mapping coverage. Complaint disposition stays in the external feedback ledger;
no new complaint ID was added and no upstream contact was made. Full CI and
exact native KiCad were not run.

Raw reports are under
`build/alphus-v0.0.2/correct-path-full-resniff-20261209T224215Z/`.

## SA-01 / SA-08 — supplier freshness basis and current gate audit (2026-12-09 23:24 UTC)

Supplier analysis and supplier timeline now retain the current project
manifest/source identity and the typed expected/observed/missing/unavailable
path states behind their parts-receipt freshness result. The model validator
replays CURRENT, STALE, or UNAVAILABLE from the retained comparison. Supplier
analysis advances to schema 4 and timeline to schema 3; prior schemas remain
readable without the newly added basis. The 71-test route/freshness selection,
Ruff, targeted Pyright, Rumdl for the supplier route, and `git diff --check`
passed. No line-count split was made.

The full pinned resniff completed all twelve plans and runs plus the catalog as
25 valid JSON outputs with empty stderr. It is not a stable finding baseline:
the 3,644-path Python/policy inventory changed during both profile windows
(first attempt `b40653dd...` to `01957905...`; second attempt `90bd3783...` to
`84163a19...`). The selected Gerber review files were changing while the scan
ran. The second attempt provisionally reported 80 runtime-type errors, 250
Python-style errors, 61 architecture warnings, seven input-contract warnings,
23 complexity warnings, one shared-utility finding, three module-size
advisories, and 952 source/test information records. Treat the style count and
all cross-profile comparisons as diagnostic only; no changed count has been
accepted as a new baseline.

The active `pyproject.toml` dependency and installed distribution are still
Alphus v0.0.2 at commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh Git
refs still point `v0.0.3` at `997e4641c25339dcf31a510c3122aa50f8309ef1` and
`main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3
tag catalogs are identical at 62 selectors. Main has 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
GitHub's Releases API currently lists zero releases, and lookup by tag v0.0.3
returns 404; v0.0.3 is a Git tag, not a published GitHub Release. The earlier
phrase “latest published v0.0.3” was inaccurate. No new release-backed gate
was available to enable, and no quality-gate policy changed.

No new Alphus complaint ID was assigned. Existing consumer pain points remain
separate in the external feedback ledger: the report fields still lack
structured runtime finding coordinates; `legacy-pydantic-fields` still gives
ambiguous guidance around otherwise explicit `Field(...)` use; and the
source/test profile remains freshness metadata rather than revision-bound test
execution evidence. The unstable scan does not change those dispositions.
Raw current outputs are under
`build/alphus-v0.0.2/supplier-source-basis-stable-resniff-20261209T2324Z/`.

## SA-01 / SA-08 — settled inventory resniff (2026-12-09 23:34 UTC)

A second inventory check held the same 3,644-path digest across 30 seconds.
The complete pinned catalog, twelve profile plans, and twelve runs then
completed on dirty HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; start and
end inventory digests both equal
`7ce66de87c198066ccb9a31fa9fcf3fd1daaa4e2b5f32a1f9f866f4c01c2fb40`. All 25
outputs are valid JSON with empty stderr. Source/test coverage remains
provisional: 952 information records comprise 951 unverified relationships
and one incomplete aggregate, with zero checked.

The first run of the complexity profile picked up system Ruff 0.17.4 and
reported an operational backend-version failure against the configured 0.16.1
backend. It was rerun with this checkout's `.venv/bin` first on `PATH`; the
corrected report contains 23 complexity warnings and no operational failure.
Final profile totals are 80 runtime-type errors, 250 Python-style errors, 61
architecture warnings, seven input-contract warnings, 23 complexity warnings,
one shared-helper duplication error, three initializer advisories, and 952
source/test information records. Pydantic practices, test quality,
module-role boundaries, and CI workflow reuse are clear.

Compared with the v485 style report, four additional style findings are in the
actively changing Gerber review files: two concrete-input findings, one
mutable-module-constant finding, and one legacy-Pydantic-field finding. No
other count or existing complaint disposition changed. This does not add an
Alphus complaint: the scan and finding identities cover existing selector
behaviors, while the new diagnostics concern in-flight consumer code.

Fresh refs still pin v0.0.2 to
`3435f81aff7abac7716a5780d26319e8f314d61d`, with installed metadata matching.
The v0.0.3 Git tag remains selector-identical at 62; current main remains at
65 with only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` beyond the tagged catalogs. GitHub's Releases API lists
no published releases. No new release-backed selector is available to enable,
and no gate policy changed. The scan and corrected backend receipt are under
`build/alphus-v0.0.2/supplier-source-basis-settled-resniff-20261209T233412Z/`.

## Focused supplier-outcome profile refresh (2026-12-10 00:07 UTC)

After the supplier handoff outcome validator, disclosure-copy binding, and
owner-to-test routes changed, the focused runtime-types, python-style,
pydantic-practices, test-quality, and source-test-coverage profiles returned
valid JSON with empty stderr. Runtime types remains at 80 errors and Python
style at 250; neither report contains a finding on `supplier_handoff.py` or
`supplier_handoff_models.py`. Pydantic practices and test quality returned
zero findings. The source/test profile reports 953 informational records and
marks both handoff owners `unverified`, as expected for the dirty checkout.
This is a focused check, not a replacement for the stable 12-profile snapshot
above. Receipts are under
`build/architecture-routes/supplier-handoff-outcomes/`. No selector or policy
changed and no new Alphus complaint ID was assigned.

## User-requested full re-sniff and candidate-gate review (2026-12-10 00:26 UTC)

The optional development dependency remains pinned in `pyproject.toml` to
Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`; the active
Python 3.11.18 environment reports the same package version and direct URL.
Fresh live refs still resolve v0.0.2 and v0.0.3 to their recorded tag commits,
with `main` at `2d23f9785210131b85be5ebddbea8e7f28c47f92`. Isolated catalogs
contain 62 selectors in both tags and 65 on main. The only main-only selectors
remain `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. GitHub's Releases page still has no published
releases, so no new release-backed selector is available to enable. The pin,
profile policy, and module-size thresholds did not change.

The post-handoff full v0.0.2 scan completed all twelve configured profile
plans and runs plus the catalog as 25 valid JSON outputs with empty stderr.
The Python/policy inventory held at 3,645 paths with SHA-256
`8a8dbeadc8060cee6bb54090501dcca1c732d5a93056c5ab37282ebdf4282a2d` before
and after scanning. The dirty checkout had 2,363 status entries at scan start;
source/test coverage therefore remains provisional. Results were 80
runtime-type errors, 250 Python-style errors, 61 architecture warnings, seven
input-contract warnings, 23 complexity warnings, one shared-helper finding,
three initializer advisories, and 953 source/test information records.
Pydantic practices, test quality, module-role boundaries, and CI workflow
reuse were clear. The three error-threshold profiles emitted valid findings;
their nonzero exits were expected.

The fresh source/test report contains 952 `unverified` relationships and one
`incomplete` aggregate, with zero checked and zero missing. All 80 runtime-type
finding objects still have null structured `path` and `line` despite message
coordinates. No opaque-mapping finding appeared, and this remains insufficient
to claim that all semantic mapping contracts are explicit. Existing complaint
threads were refreshed; the detail remains outside this repository in the
external feedback ledger.

The two useful-looking main-only candidates were tested separately and remain
disabled. `argparse-precedence` reported 61 information-only unassessed CLI
parser scopes and no precedence-risk finding; most stop at ordinary dynamic
parser metadata such as `description=__doc__`. A small `environment-boundary`
trial recognized a plain untyped function but reported typed and
`from __future__ import annotations` functions as unassessed. The Euler
rotation selector has no matching ZYX formula in the current Python sources.
These candidate-fit pain points are recorded as provisional feedback in the
external v487 bundle; they do not establish defects in the pinned release.

Pinned scan receipts are under
`build/alphus-v0.0.2/user-requested-gate-resniff-20261210T0012Z/`; live catalog
and candidate-gate evidence is under
`build/alphus-upstream-audit/user-requested-gate-resniff-20261210T0012Z/` and
`build/alphus-main-gate-probe/`. The cumulative complaint archive remains
outside this repository.

## Re-sniff after native dependency replay work (2026-12-10 01:10 UTC)

`pyproject.toml` and the active Python 3.11.18 environment still resolve the
development dependency to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. A fresh remote-ref query confirms
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
still have the same 62 selectors; main has 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`.
GitHub has no published release entry, so no new released selector is
available to enable. The pin and gate policy remain unchanged.

All twelve configured profile plans and runs plus the catalog completed as
25 valid JSON outputs with empty stderr, using Python 3.11.18 and Ruff 0.16.1.
The Python/policy inventory stayed at 3,651 files with SHA-256
`9d596b14f37585f0f0ad48f7dfc11f690071112fdcff4fac50d94af3a8b30c12`; the
2,370-entry dirty-worktree status snapshot also stayed unchanged during the
scan. Results were 80 runtime-type errors, 250 Python-style errors, 61
architecture warnings, seven input-contract warnings, 23 complexity
warnings, one shared-helper error, three module-size advisories, and 957
source/test information records. Pydantic practices, test quality,
module-role boundaries, and CI workflow reuse were clear. The only nonzero
profile exits were threshold results for runtime types, Python style, and the
existing shared-helper finding.

Compared with the exact v487 profile receipts, every non-coverage finding
identity is unchanged. Source/test coverage increased by four unverified
records for the native dependency owners and related modified route; the report
now has 956 unverified relationships and one incomplete aggregate, with zero
checked and zero missing. This remains freshness information for a dirty
checkout, not proof that the new files ran in a revision-bound test result.
All 80 runtime-type finding objects still lack structured `path` and `line`
fields despite coordinates in their messages. No opaque-mapping diagnostic
appeared; that does not establish complete semantic mapping coverage. No new
Alphus complaint identity was assigned. Existing findings and guidance
feedback remain in the separate external complaint ledger.

Raw current reports are under
`build/alphus-v0.0.2/architecture-goal-full-resniff-20261210T0110Z/`. The
updated cumulative feedback bundle is v488 in the external Alphus feedback
workspace.

## User-requested pinned-tag confirmation and re-sniff (2026-12-10 01:49 UTC)

`pyproject.toml` and the active Python 3.11 environment still pin Alphus to
the exact v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The installed distribution's
`direct_url.json` agrees. The live refs still identify v0.0.3 as
`997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` as
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
remain identical at 62 selectors; main has the same three extra unreleased
candidates (`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`). GitHub's Releases page still has no published
release. No new released selector is available, so the configured gate set
remains unchanged.

The corrected full pinned scan completed all twelve profile plans and runs
plus the catalog as 25 valid JSON files with empty stderr. It used Python
3.11.18, Ruff 0.16.1 from `.venv/bin`, and HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; the start-of-scan porcelain status
had 2,312 entries. Results match the previous recorded run by finding
identity: 80 runtime-type errors, 250 Python-style errors, 61 architecture
warnings, seven input-contract warnings, 23 complexity warnings, one
shared-helper error, three module-size advisories, and 957 source/test
information records. Pydantic practices, test quality, module-role
boundaries, and CI workflow reuse remain clear. The three error-threshold
profile exits are runtime types, Python style, and shared-helper duplication.

All 957 source/test records are `unverified` because the mapped files are
modified, untracked, or otherwise lack revision-bound status; this scan does
not establish that those relationships executed. The plan now includes three
additional PCB regression files compared with the 01:10 UTC plan. No new
Alphus complaint identity was assigned. Existing APL-KT-002 and APL-KT-033
remain open; the separate v488 feedback ledger and bundle remain current, and
no upstream issue or pull request was sent.

The first confirmation attempt selected Homebrew Ruff 0.17.4 from the shell
`PATH`, so the pinned complexity check correctly returned an operational
failure against its configured Ruff 0.16.1 requirement. Re-running with
`.venv/bin` first on `PATH` restored the 23-warning result and matched the
previous finding identities. This is a local scan-invocation reproducibility
note, not an Alphus complaint. The failed and corrected receipts are under
`build/alphus-v0.0.2/user-requested-confirmation-resniff-20261210T014144Z/`
and
`build/alphus-v0.0.2/user-requested-confirmation-pinned-tools-resniff-20261210T014515Z/`.

## Re-sniff after project-test execution-state routing (2026-12-10 02:09 UTC)

The pin remains Alphus v0.0.2 at exact commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed metadata agrees.
The post-change scan ran all twelve profile plans and runs plus catalog with
25 valid JSON outputs and empty stderr, using Python 3.11.18 and Ruff 0.16.1
from `.venv/bin`.

Counts remain 80 runtime-type errors, 250 Python-style errors, 61 architecture
warnings, seven input-contract warnings, 23 complexity warnings, one
shared-helper error, three module-size advisories, and 957 source/test
information records. Pydantic practices, test quality, module-role boundaries,
and CI workflow reuse remain clear. The only nonzero exits are the three
profiles whose existing error findings exceed their configured thresholds.
Compared with the 01:45 corrected scan, the non-architecture profile findings
are identical. Architecture remains at 61 warnings; all 61 messages include a
changed shared import-parse budget, and two family summaries also changed with
the scanned source details. This remains a dirty-checkout diagnostic rather
than a stable identity baseline.

The source/test profile reports 956 unverified relationships and one
incomplete aggregate, with zero checked or missing. These rows remain
freshness metadata on the dirty checkout. The
`project_static_pipeline_models.py` route adds an explicit execution state but
does not change the gate set or create revision-matched execution evidence.
The v0.0.2 and v0.0.3 catalogs still have the same 62 selectors, and main has
the same three unreleased candidates. No released gate was newly available,
and no new Alphus complaint ID resulted. The separate external v488 ledger and
feedback archive remain current.

Raw receipts are under
`build/alphus-v0.0.2/project-test-execution-state-resniff-20261210T020525Z/`.

## User-requested re-sniff and release-branch audit (2026-12-10 02:19 UTC)

The development extra, installed distribution, and `direct_url.json` still
resolve to Alphus v0.0.2 at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured profile
plans and runs plus the catalog completed as 25 valid JSON outputs with empty
stderr, using Python 3.11.18 and Ruff 0.16.1. The dirty-worktree status was
stable at 2,317 entries during the scan.

Results were 80 runtime-type errors, 252 Python-style errors, 61 architecture
warnings, eight input-contract warnings, 23 complexity warnings, one
shared-helper error, three module-size advisories, and 957 source/test
information rows (956 unverified and one incomplete). Pydantic practices,
test quality, module-role boundaries, and CI workflow reuse were clear. The
only nonzero exits were the configured finding-threshold results for runtime
types, Python style, and shared-helper duplication.

Compared with the 02:05 scan, Python style changed from 250 to 252 findings
(six added, four removed) and input contracts from seven to eight (five added,
four removed), all in the evolving Gerber X2 source files. Architecture
retained the same 61 family labels while message detail changed. These are
consumer findings and diagnostic refreshes; complaint interpretation remains
in the separate external ledger.

The current v0.0.2 tag, v0.0.3 tag ref, and `main` remain at the previously
recorded SHAs; the full live branch/tag query returned 87 ref records. GitHub
reports no published releases. An isolated catalog run against the live
`release/v0.1.0` branch at `d25ded12d33a07858a34a784b9d9e73631dd249a` returned
60 selectors: no additions over v0.0.2 and omissions of
`repeated-numeric-limits` and `source-test-coverage`. The branch has no
`v0.1.0` tag and rejects the current KiCad policy, so it is not an upgrade or
gate-enablement candidate. No new released gate was enabled and the v0.0.2 pin
was retained.

Raw receipts are under
`build/alphus-v0.0.2/user-requested-goal-resniff-20261210T0219Z/`. The separate
cumulative complaint and evidence package is v489 in the external Alphus
feedback workspace.

## Post-rescue-report contract re-sniff (2026-12-10 02:52 UTC)

After tightening `LocalRescueReport.local_inspection` against its retained
findings, reran the pinned v0.0.2 catalog and all twelve configured profiles:
25 JSON outputs were valid and every command had empty stderr. Runtime types
remained at 80 errors, Python style at 252, architecture at 61 warnings,
input contracts at 8, complexity at 23, shared-helper duplication at 1 error,
module size at 3 advisories, and source/test coverage at 957 information rows
(956 unverified, one incomplete). Pydantic practices, test quality,
module-role boundaries, and CI workflow reuse remained clear. Only runtime
types, Python style, and shared-helper duplication returned nonzero at their
configured finding thresholds.

The catalog JSON is identical to the 02:19 scan: 62 rule entries and unchanged
activation and plugin data. The v0.0.2 commit pin remains
`3435f81aff7abac7716a5780d26319e8f314d61d`; no new gate or Alphus complaint
was identified. The previous external v489 complaint package remains current.

Raw receipts are under
`build/alphus-v0.0.2/local-rescue-contract-resniff-20261210T0252Z/`.

## Project-import status route re-sniff (2026-12-10 03:32 UTC)

The dependency and installed package remain pinned to the live v0.0.2 tag at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The live refs still show v0.0.3
at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; the v0.0.3 catalog comparison
carried from the prior audited ref snapshot remains 62 selectors, identical to
the pinned catalog. No new released gate is available to enable.

The first full run in this turn did not put `.venv/bin` first on `PATH`, so
the complexity profile selected system Ruff 0.17.4 and failed its configured
0.16.1 backend check. That scan is superseded. The complete 12-profile scan
was rerun with the project venv first on `PATH`; all 25 catalog, plan, and run
outputs are valid JSON with empty stderr, and the before/after worktree status
digest is identical. Ruff 0.16.1 ran the complexity review successfully.

The corrected scan reports 80 runtime-type errors, 253 Python-style errors,
61 architecture warnings, 9 input-contract warnings, 23 complexity warnings,
one shared-helper duplication error, three module-size advisories, and 964
source/test information rows (963 unverified, one incomplete). Pydantic
practices, test quality, module-role boundaries, and CI workflow reuse remain
clear. Only runtime types, Python style, and shared-helper duplication returned
nonzero at their configured finding thresholds.

Against the 03:13 same-policy run, the added Python-style findings and their
line shifts are all in evolving Gerber X2 files; the net count rises by one.
Input-contracts adds one read-only-interface warning in
`pcb_gerber_x2_island_checks.py`. The source/test total is four rows higher
than the 03:15 map-only run because four Gerber X2 sources are now modified;
the dirty checkout remains unverified execution evidence. Runtime-type,
complexity, Pydantic, architecture-count, test-quality, module-role, CI,
shared-helper, and module-size counts are unchanged. No new complaint ID or
gate resulted. Existing complaint evidence was refreshed in external feedback
bundle v490; the ledger remains outside this repository.

Raw receipts are under
`build/alphus-v0.0.2/project-import-status-resniff-20261210T0332Z/`.

## Project report status re-sniff and current-head gate audit (2026-12-10 04:00 UTC)

The development dependency and installed distribution remain pinned to live
Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh
`git ls-remote` refs confirm v0.0.2 at that commit, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; no newer tag was present.

The current pinned scan completed all twelve profile plans and runs plus the
catalog as 25 valid JSON outputs with empty stderr. It used Python 3.11 and the
pinned Ruff 0.16.1. The worktree status snapshot remained stable at 2,329
entries (SHA-256
`abe3f330e5f059e79d2b8b1f5aa57701c8b54801494a63a1120454de327f087c`). Results
were 80 runtime-type errors, 254 Python-style errors, 61 architecture warnings,
10 input-contract warnings, 23 complexity warnings, one shared-helper
duplication error, three module-size advisories, and 967 source/test info rows
(966 unverified and one incomplete). Pydantic practices, test quality,
module-role boundaries, and CI workflow reuse returned no findings.

The v0.0.2 and v0.0.3 catalog JSON files are identical: 62 selectors and
SHA-256 `e19e86c77d045a95e0a18ea09dd039d17d2ca6b1af440de60a7bab4047d6b4ee`.
Current `main` is 0.0.4.dev132 at commit
`2d23f9785210131b85be5ebddbea8e7f28c47f92`; its catalog has 65 selectors.
The three additional selectors are `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix`. They are main-only and
unreleased; the Euler formula review is not a direct match for this consumer,
and the other bounded heuristics require explicit source or propagation
contracts. No new gate is enableable from the pinned or tagged release, so the
pin and gate policy remain unchanged.

The earlier v490 complaints remain APL-KT-002, APL-KT-003, APL-KT-010,
APL-KT-016, APL-KT-031, and APL-KT-033. Later profile rescans in this turn
detected concurrent edits to configured inputs, so these existing complaint
claims are carried forward rather than revalidated from a mixed scan. There is
no new complaint ID and no upstream issue, pull request, or maintainer message.
Bundle v491 records the scan overlap and current catalog comparison separately
from KiCad-Tooling.

Pinned raw evidence is under
`build/alphus-v0.0.2/report-status-shared-owner-resniff-20261210T0400Z/`;
tagged and current-main catalog comparisons are under
`build/alphus-v0.0.3/live-tag-20261210T0400Z-catalog.json` and
`build/alphus-main/live-main-catalog-20261210T0400Z/`. The project report
status route is documented in
[`REPORT_STATUS_DATA_ROUTING.md`](REPORT_STATUS_DATA_ROUTING.md).

## Follow-up — concurrent input edits during full profile re-sniff (2026-12-10 04:21 UTC)

Repeated pinned sweeps completed all twelve profile plans and runs plus the
catalog as 25 valid JSON outputs with empty stderr, but configured input
contents changed while the commands were running. The latest run's overall
Git status digest was stable (2,333 entries; SHA-256
`8b6db438fac7805bce5b61041960413adebe1b2e10a74f567bbc41bffaa9573f`), while
the selected-input manifest changed from SHA-256
`eb01edf836a9c515d4332efed491194ebd78081840b1ef753af1c6f60b68109a` to
`da20c974ecd1e78badbe6bec301cd75c012f2ee2aaf6bda853b95790b6c2db12` across
the scan. The four source files that changed were
`pcb_gerber_x2_contact_checks.py`, `pcb_gerber_x2_native_pad_connections.py`,
`pcb_gerber_x2_topology.py`, and `pcb_gerber_x2_via_spans.py`.

Profile totals moved across these overlapping scans: Python style ranged from
254 to 255 findings, input contracts from 9 to 10, and source/test coverage
from 967 to 971 information records. These are not accepted as one coherent
baseline, and the changed consumer findings are not attributed to Alphus.
Earlier 04:16 and 04:18 manifests also caught edits in Gerber X2 support tests
and `quality-gates.toml`. The source/test map currently has 716 rows, 2,606
edges, and 1,018 unique test files; that current count is separate from the
mixed-scan outputs.

The live v0.0.2 and v0.0.3 catalogs remain identical at 62 selectors. Current
main remains at 65, with only the three unreleased candidates recorded above;
there is still no new release-backed gate to enable. The pin is unchanged.
Bundle v491 carries the six prior complaint IDs forward without claiming a
fresh profile revalidation. Repeat the full profile scan after the source and
policy edits settle, with before/after selected-input manifests.

Raw mixed-run receipts are under
`build/alphus-v0.0.2/report-status-final-resniff-20261210T0412Z/`,
`build/alphus-v0.0.2/report-status-input-stable-resniff-20261210T0416Z/`, and
`build/alphus-v0.0.2/report-status-final-stable-resniff-20261210T0418Z/`;
the latest is under
`build/alphus-v0.0.2/report-status-final-audit-resniff-20261210T0421Z/`.

## Stable full re-sniff after governance status routing (2026-12-10 04:47 UTC)

The project and installed development dependency still resolve to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`; Ruff is 0.16.1.
Fresh remote refs show v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`
and current main at `2d23f9785210131b85be5ebddbea8e7f28c47f92`; no newer
release tag was present.

The exact v0.0.2 and v0.0.3 catalogs match at 62 selectors and have identical
rule metadata. Current main has 65 selectors, adding only the unreleased
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`
selectors. Its `pydantic-practices` catalog summary now mentions
domain-return contracts; that candidate profile produced zero findings over
1,655 selected files on this checkout. These main-only changes provide no new
release-backed gate to enable. The v0.0.2 pin and active profile policy remain
unchanged.

All twelve configured profile plans and runs plus the catalog completed as 25
valid JSON outputs with empty stderr. The selected-input manifest was stable
before and after (15,334 profile/path rows; 3,670 unique paths; SHA-256
`c41d30fcfc133c2db9b2b12307b1fac92996da23b651abce3ee173adc844bf53`). The
worktree status snapshot was also stable (2,395 entries; SHA-256
`6ca4bb40e07466ebb53450646086e0cb8b17dc0c0f1e92e5870b624f43d9a4ee`). The
checkout remains dirty, so source/test freshness findings do not establish
that the mapped tests executed against a clean revision.

Current profile counts: runtime-types 80 errors; Python style 255 errors;
architecture candidates 61 warnings; input contracts 9 warnings; complexity
23 warnings; shared-helper duplication 1 error; module size 3 advisories; and
source/test coverage 972 informational findings (971 unverified, 1
incomplete). Pydantic practices, test quality, module-role boundaries, and CI
workflow reuse report no findings. Nonzero exits are the expected threshold
results for runtime types, Python style, and shared-helper duplication.

The Python-style report has no opaque-mapping subcategory findings.
`opaque_boundary_paths = []` exempts no files; this is not evidence that every
semantic mapping contract is explicit or fully described.

Raw full-sweep receipts are under
`build/alphus-v0.0.2/governance-report-status-final-resniff-20261210T044706Z/`.
The corrected exact-tag and current-main catalogs are under
`build/alphus-gate-audit/corrected-live-catalog-resniff-20261210T044214Z/`;
the current-main Pydantic trial is under
`build/alphus-gate-audit/candidate-pydantic-main-resniff-20261210T044324Z/`.

## Stable full re-sniff after GenerationReport status routing (2026-12-10 05:25 UTC)

The consumer remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata and
`pyproject.toml` agree. Explicit refs from the upstream Git URL
show v0.0.1, v0.0.2, and v0.0.3 plus the two previously reviewed
`quality-gate/*` tags. The v0.0.2 and v0.0.3 catalogs match at 62 selectors.
Current main is `2d23f9785210131b85be5ebddbea8e7f28c47f92` and has 65
selectors; only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` are added beyond the tagged catalogs. The main-only
Pydantic profile returned zero findings. A bounded `argparse-precedence` trial
on `kicad_tooling/ci_hosted.py` returned one informational “unassessed” result
for dynamic parser metadata. The environment rule requires explicit
consumer-owned setting/child contracts, and the Euler rule targets a specific
formula not configured in this repository. No new gate is ready to enable;
the exact v0.0.2 pin and gate policy remain unchanged.

All twelve pinned profile plans and runs plus catalog completed as 25 valid
JSON outputs with empty stderr. The run used checkout Ruff 0.16.1. The
selected-input manifest matched before and after at 15,321 profile/path rows
and 3,671 unique paths (SHA-256
`bc83c392e95bb2ae194fa3d07acf5f3b4b3471c8dd08e03d51ebbffdfe907251`). The
worktree status also matched before and after at 2,337 entries (SHA-256
`199b6e02d8f1a5a4c4c1650e6db8f73b299521a1ce4c4c3be7cbd06915087189`).

Profile counts: runtime-types 80 errors; Python style 255 errors; architecture
candidates 61 warnings; input-contracts 9 warnings; complexity 23 warnings;
shared-utility duplication 1 error; module size 3 advisories; source/test
coverage 974 information records (973 unverified, 1 incomplete). Pydantic
practices, test quality, module-role boundaries, and CI workflows returned no
findings. Runtime-types, Python style, and shared-helper duplication exited at
their configured thresholds. The checkout is dirty, so source/test records do
not establish that mapped tests executed against a clean revision.

An initial scan used system Ruff 0.17.4 and failed the complexity backend's
version check; its receipt is superseded. The corrected scan prepended the
checkout `.venv/bin` directory and is the qualified result above.

Raw corrected receipts are under
`build/alphus-v0.0.2/corrected-user-requested-re-sniff-20261210T0520Z/`.
The main-only `argparse-precedence` trial is under
`build/alphus-gate-audit/current-alphus-main/`. Detailed Alphus complaint and
pain-point records continue in the separate feedback ledger.

## Re-sniff after aggregate pipeline status routing (2026-12-10 05:51 UTC)

The consumer remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata and
`pyproject.toml` agree. Fresh refs still show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` as the latest tagged release and
main at `2d23f9785210131b85be5ebddbea8e7f28c47f92`. These are the same refs
used by the prior exact catalog comparison: v0.0.2 and v0.0.3 match at 62
selectors, while main has the three previously reviewed additions. No new
release-backed gate is ready to enable; the dependency and gate policy remain
unchanged.

The post-change full scan completed all twelve profile plans and runs plus
catalog as 25 valid JSON outputs with empty stderr, using Python 3.11 and Ruff
0.16.1. The worktree status digest matched, but selected source contents did
not: the input manifest changed from SHA-256
`14d2803d464e07c17ca936d044c8f0f0664d349dca37ff331c601614696e3856` to
`9bb11512e529cd6f2b154731aed2dcff0945f6ea108b74019de99b48440670ef` across
15,331 profile/path rows and 3,677 unique paths. During the two scan attempts,
`pcb_gerber_x2_feature_geometry.py` and its focused test changed; the first
attempt also observed a newly added `.gtl` fixture. These edits were left
untouched. The scan counts are therefore provisional and are not accepted as
a coherent finding baseline or new complaint evidence.

Observed counts on the second attempt were 82 runtime-type errors, 255
Python-style errors, 61 architecture warnings, 9 input-contract warnings, 23
complexity warnings, one shared-helper error, three module-size advisories,
and 977 source/test information records. Pydantic practices, test quality,
module-role boundaries, and CI workflows had no findings. Raw attempts are
under `build/alphus-v0.0.2/aggregate-status-route-resniff-20261210T0545Z/`
and `build/alphus-v0.0.2/aggregate-status-route-resniff-final-20261210T0551Z/`.
Repeat the full scan after the concurrent PCB edits settle. No new complaint
ID or gate promotion resulted; detailed complaint tracking remains in the
separate feedback ledger.

The final focused pipeline regression was extended after this sweep to cover a
stable checkout paired with a failing child stage, then rerun successfully.
This does not change the gate decision, but the profile receipt predates that
last test-file edit and should not be treated as a scan of the exact current
worktree.

## Stable full re-sniff after repository-static status routing (2026-12-10 06:31 UTC)

The project remains pinned in `pyproject.toml` to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the installed package metadata
reports 0.0.2. Fresh remote refs show v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1` and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
remain identical at 62 selectors. Main has 65, with only the previously
reviewed `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` additions. No new release-backed gate is ready to
enable; the pin and profile policy are unchanged.

All twelve configured profiles were planned and run, the catalog was read,
and every profile was planned again to close the selected-input snapshot. The
37 commands emitted valid JSON with empty stderr. The selected-input manifest
matched before and after at 15,340 profile/path rows over 3,678 unique paths,
SHA-256 `b29537627523cb003e9558e67d1e508dd8951c3a9a88cdcc1b6f59cb8b561d37`.
The worktree snapshot also matched at 2,407 entries with status SHA-256
`c8a7e8559d78ca6e568b3205928a6f91573ddf9c7e9ddb2799735621df2e47dd`;
quality-gates configuration SHA-256 was
`2a6261b14a0ec56179919a236f1980e611b0ff1ba3ddb5acb738a41c1db455b9`.
The checkout remains dirty, so source/test information is not proof that the
mapped tests ran against this exact revision.

The stable findings were: 82 runtime-type errors; 255 Python-style errors
(14 concrete-input, 156 legacy-Pydantic-field, 68 local-import, 14 mutable
module-constant, one `os.path`, and two unslotted-dataclass findings); 61
source-family warnings; nine input-contract warnings (five possible argument
mutations and four read-only-interface mismatches); 23 complexity warnings;
one shared-helper duplicate error; three initializer advisories; and 979
source/test information records (978 unverified, one incomplete). Pydantic
practices, test quality, module-role boundaries, and CI workflow reuse had no
findings. Runtime-types, Python style, and shared-helper duplication exited at
their configured thresholds.

The report-model change added a source/test map owner for
`static_pipeline_models.py`; its route is present in the scan, but dirty-source
status leaves its freshness unverified. Receipts are under
`build/alphus-v0.0.2/repository-static-status-resniff-20261210T063111Z/`.
Detailed Alphus complaint identities and pain-point dispositions remain in the
external feedback ledger, not this repository.

## Qualified re-sniff after project-verification status routing (2026-12-10 07:08 UTC)

The checkout remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; installed metadata reports the
same version and commit. The qualified run used Python 3.11 and Ruff 0.16.1
from `.venv/bin`. It completed all twelve configured profile plans and runs,
read the catalog, and planned each profile again: 37 valid JSON outputs with
empty stderr. The checkout HEAD stayed at
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`.

The profile/path manifest matched before and after at 15,342 rows over 3,680
unique paths, SHA-256
`2f47124e8b2b7e01162f948ab58d9a2744989a28e87dadf906b7f6a2a17adbf9`.
The worktree status snapshot matched at 2,407 entries, SHA-256
`68dab01f6562b265ec764241dbd4daad42961dd54628f329c41aee7ab7d4c6bc`; the
quality-gates configuration hash was
`2a6261b14a0ec56179919a236f1980e611b0ff1ba3ddb5acb738a41c1db455b9`. The
checkout is dirty, so source/test coverage still does not prove those tests ran
against this exact revision.

Stable findings: 82 runtime-type errors; 255 Python-style errors (14 generic
`concrete inputs`, 156 legacy Pydantic fields, 68 local imports, 14 mutable
module constants, one `os.path`, and two unslotted dataclasses); 61 low
confidence source-family warnings; nine input-contract warnings (five possible
argument mutations and four read-only interface mismatches); 24 cyclomatic
complexity warnings; one shared-helper duplicate; three initializer
advisories; and 979 source/test information records (978 unverified, one
incomplete). Pydantic practices, test quality, module-role boundaries, and CI
workflow reuse had no findings. Runtime types, Python style, and shared-helper
duplication returned their configured threshold failures; the other profiles
completed without threshold failures.

Compared with the prior qualified 23-complexity scan, one new consumer-side
candidate is `pcb_gerber_x2_regions.region_object_attributes` at 36 against
the configured maximum of 30. This is a project smell to route to the Gerber
X2 feature owner for review, not an Alphus complaint or authorization to split
a module. The first attempted sweep changed `tests/test_pcb_gerber_x2_regions.py`
during collection and was discarded. A later stable-input attempt selected
host Ruff 0.17.4, failed the backend's exact-version check, and was also
discarded. The qualified run put `.venv/bin` first on `PATH` and used the
configured Ruff 0.16.1.

Fresh remote refs show v0.0.1 at
`7154bda0a523f705cb50f6b07778593f199dc058`, v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.2 and v0.0.3 catalogs
both have 62 selectors. Main has 65, adding only
`argparse-precedence`, `environment-boundary`, and `euler-rotation-matrix`;
the existing main-only consumer-fit review still leaves all three unready to
enable. No released selector or gate promotion is new in this sweep, so the
v0.0.2 pin and twelve profile definitions stay as they are.

The scan refreshes evidence for the six existing complaint IDs only. APL-KT-002
again has 82 findings with null structured path and line while each message
contains coordinates. APL-KT-003 and APL-KT-031 remain 61 low-confidence source
family advisories. APL-KT-010 remains 14 generic concrete-input messages and
nine input-contract warnings; the configured opaque-mapping subcategory is
still absent. APL-KT-016 remains unresolved despite zero Pydantic findings.
APL-KT-033 remains 979 informational records, with no exact-revision test
execution established on the dirty tree. No new upstream complaint ID was
added; detailed complaint records remain in the external feedback bundle.

Raw receipt: `build/alphus-v0.0.2/schema-v2-route-stable-resniff-20261210T070626Z/`.

## Stable re-sniff after sourcing status replay (2026-12-10 07:33 UTC)

The development dependency and installed metadata remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs still show
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The pinned and v0.0.3 catalogs
remain equal at 62 selectors; main remains at 65 with the three previously
reviewed unreleased additions. No new release-backed gate is ready to enable.

All twelve profiles were planned and run, the catalog was read, and all
profiles were planned again. All 37 outputs were valid JSON with empty stderr.
The pinned backend was Ruff 0.16.1. HEAD stayed at
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; the 2,414-entry worktree status
snapshot matched before and after at SHA-256
`58f3c6a4ca0243214da10891693842464dea57dc1405601d61f2a256d4a890d2`. The
selected-input manifest matched at 15,358 profile/path rows over 3,683 paths,
SHA-256 `d2ce3a561a566d5e643791caaa9c8afa2e07e77e147db3e26041ed29db1d437d`.
The checkout remains dirty, so source/test information is not proof that
relationships ran against this exact revision.

Stable profile counts: 82 runtime-type errors; 256 Python-style errors (15
concrete-input, 156 legacy-Pydantic-field, 68 local-import, 14 mutable module
constant, one `os.path`, and two unslotted-dataclass findings); 61 low
confidence source-family warnings; nine input-contract warnings; 24
complexity warnings; one shared-helper duplicate; three initializer
advisories; and 982 source/test information records (981 unverified, one
incomplete, zero checked). Pydantic practices, test quality, module-role
boundaries, and CI workflows had no findings. Runtime types, Python style,
and shared-helper duplication remain at their configured thresholds.

The current source/test map declares 727 owners, 2,649 edges, and 1,033 test
modules. The new `sourcing_models.py` route is present; its coverage remains
unverified on this dirty checkout. APL-KT-002 remains at 82 runtime findings
with structured path and line null. APL-KT-003 and APL-KT-031 remain 61
low-confidence family advisories. APL-KT-010 now has 15 generic `concrete
inputs` messages and nine input-contract warnings; a new message at
`pcb_gerber_x2_region_geometry.py:52` applies to the explicitly typed
`list[_Point]` parameter of `_signed_area`, and is tracked as a consumer-side
quality observation under the existing complaint. APL-KT-016 remains
unresolved pending the behavior probe for `default` versus `default_factory`.
APL-KT-033 remains informational on the dirty tree. No new complaint ID was
added; full complaint history stays in the separate external ledger.

Raw receipt: `build/alphus-v0.0.2/schema-v2-route-stable-resniff-20261210T073343Z/`.
The separate refreshed complaint archive is
`Alphus-Feedback-KiCad-Tooling-2026-12-10-v0.0.2-sourcing-status-replay-resniff-v497.zip`
with SHA-256
`57eaf9eaaa44aabdad1f9fa8d3f4f69eec2ff8828960d97f41ba8127821b0be9`.

## Route-map drift and discarded re-sniffs (2026-12-10 08:14 UTC)

The active dependency pin and installed metadata remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Live upstream refs were checked
again: v0.0.3 is `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` is
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The pinned and v0.0.3 catalogs
remain equal at 62 selectors; main remains at 65 with the same three reviewed
unreleased candidates. No new release-backed gate is ready to enable.

Three full v0.0.2 re-sniffs after the 07:33 qualified run were discarded:

- `20261210T075437Z`: six selected source files changed during the profile
  window, including `design_lint_rule_types.py` and Gerber X2 owners.
- `20261210T080007Z`: `tests/test_design_lint_catalog.py` changed during the
  profile window.
- `20261210T080344Z`: both PCB export island/MCP parity test modules changed
  during the profile window.

Each attempt retained its raw outputs; all emitted valid JSON with empty
stderr. Their selected-input manifests changed, so none qualifies to refresh
finding totals or complaint counts. The current `quality-gates.toml` snapshot
is SHA-256
`b0529b285e2802d624c443f438648c129241babf1a5c0ac045f0fdc481c01cf6`, with 732
owners, 2,661 source/test edges, and 1,034 unique test modules. That snapshot
postdates the 07:33 qualified findings. A new full consumer scan should wait
until these selected inputs settle.

The six complaint IDs remain APL-KT-002, -003, -010, -016, -031, and -033.
No new upstream complaint was opened, and no upstream contact was made. The
updated external feedback archive is
`Alphus-Feedback-KiCad-Tooling-2026-12-10-v0.0.2-live-route-drift-resniff-v498.zip`
with SHA-256
`aba710f71f99ff85a4c52808b59de2efec2ea2fac5cd73fb8a53633a2c560da0`. Its
2,227 members include all 1,750 unchanged v497 members and 477 additions; the
validation JSON matches those counts, and the manifest covers all 475 new
non-manifest payloads. Both v498 manifest copies are omitted from their own
hash list; the base archive SHA identifies the inherited member set.

## Targeted source/test-route check after template-adoption extension (2026-12-10 08:28 UTC)

After adding the adoption model and producer relationships, the current
`quality-gates.toml` SHA-256 is
`cc48850a604c97f7417a8ad1eea6788c1ae57d9cd9a08600a938a1952ce4d54f`. Its
source/test map contains 734 owners, 2,667 edges, and 1,037 unique test
modules.

The pinned Alphus v0.0.2 `source-test-coverage` rule emitted 989 JSON records
with empty stderr and exit code 0. It reported 988 unverified relationships,
one incomplete summary, zero missing, zero checked, and zero explicitly
excluded. The checkout is dirty, so this verifies declarations are present but
does not verify test execution freshness or test quality. The receipt and
parsed summary are under
`build/alphus-v0.0.2/template-adoption-route-map-20261210T0826Z/`; this
targeted result does not qualify a full profile re-sniff or refresh complaint
totals.

## Corrected adoption route mapping (2026-12-10 08:32 UTC)

The source ownership map was tightened after review: the model-only status
suite is routed to `template_models.py`, while `adoption.py` points only to
`tests/test_adoption_usability.py`, which exercises its producer. The current
`quality-gates.toml` SHA-256 is
`ef1a658ca163b09a4304752dd9ac4c71148d424ce75c2a73b3da47e3cc78d446`; the map
has 734 owners, 2,667 edges, and 1,038 unique test modules.

A fresh targeted v0.0.2 `source-test-coverage` run emitted 989 JSON records
with empty stderr and exit code 0: 988 unverified, one incomplete summary,
zero checked, zero missing, and zero explicitly excluded. The worktree remains
dirty, so this does not validate exact-revision test execution or test
correctness. Receipt:
`build/alphus-v0.0.2/template-adoption-route-map-20261210T0832Z/`. This gate
result does not update complaint totals or qualify the full profile sweep.

## v499 pin and selector re-sniff (2026-12-10)

The development dependency and installed environment remain pinned to Alphus
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The current official
v0.0.3 tag is `997e4641c25339dcf31a510c3122aa50f8309ef1`; its catalog has the
same 62 selectors as v0.0.2. Current main has 65 selectors, adding only the
unreleased `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` candidates. The stale local `test-layout` candidate is
not present in the official tag or current main. No new release-backed gate
was enabled, and the pin and twelve-profile policy remain unchanged.

Main also adds opt-in fields to `pydantic-practices` for explicitly selected
domain-return, UTC-persistence, and finite-state contracts. Those fields are
not a general opaque-mapping gate; the current policy produced no findings in
the main-branch probe. This remains a candidate for a focused policy trial
after a precise project contract is chosen.

The twelve pinned profiles were run against the fixed 3,692-input snapshot
with fingerprint
`7946eb56ade6b28d658c4e755ad893bb6ba9e39782f2891e2726634ad845f330` and
policy SHA-256
`cb02b0b84993953e95c11d73aa8a93977d62a72417c91c98263baf39be3ba594`.
All runs emitted valid JSON with empty stderr. At that snapshot, the source/test
map contained 738 owners, 2,677 edges, and 1,038 unique test modules; all
mapped paths existed. Coverage rows use a synthetic snapshot commit and do not
establish test execution. The three module-size advisories were initializer
findings, not line-count findings; no modules were split based on this scan.

After the subsequent source/test route additions, the 09:53 pinned
`source-test-coverage` profile exited 0 with empty stderr and no missing-route
or error findings. The current map contains 742 owners, 2,683 edges, and 1,044
unique test modules; `quality-gates.toml` SHA-256 is
`d43c2153e40f8d1f7933cf3545af75a1152439f3fa1661a31d48047bb846bcf4`. Its 987
informational rows are 986 unverified and one incomplete, so the dirty checkout
does not establish revision-matched test execution. The targeted receipt is
`build/alphus-v0.0.2/status-contract-route-20261210T0953Z/`.

The gate re-sniff receipt is under
`build/alphus-v0.0.2/user-requested-resniff-20261210T0900Z/`. Consumer
complaint details and the imported-union reproducer remain in the separate
external Alphus feedback bundle; they are not copied into this repository.

## Targeted Python gate re-sniff after policy status routing (2026-12-10 10:01 UTC)

The installed development dependency remains Alphus v0.0.2 at the pinned tag
commit. The follow-up selected `runtime-types`, `python-style`, and
`pydantic-practices` against the current checkout. Each invocation returned
valid JSON: 83 runtime-type findings, 256 Python-style findings, and zero
Pydantic-practice findings. The style scan identified the existing legacy
`Field(default_factory=dict)` finding on `Variant.board_variants`; moving the
field metadata into `Annotated` removed it without changing the typed mapping,
freeze behavior, or JSON object shape. The post-fix scan returned 83
runtime-type findings, 255 Python-style findings (155 legacy-field findings,
one fewer), and zero Pydantic-practice findings; none points to
`product_models.py` or the new status validators. The focused product-model
suite passed six tests, Ruff check/format passed, and Pyright reported zero
diagnostics. This removes one known consumer-side Alphus pain point; it is not
a new upstream complaint. The dirty-tree sweep is not a clean-revision
comparison, and no gate policy changed.

The 10:07 source-test-coverage recheck exited 0 with empty stderr and 987
informational findings, with zero errors. It confirms declared routes still
resolve after the model metadata update; modified paths remain unverified on
this dirty checkout. Saved JSON and stderr files are under
`build/alphus-v0.0.2/status-contract-followup-20261210T1007Z/`.

## Foreign-PCB status schema-2 re-sniff (2026-12-10 10:24 UTC)

The v0.0.2 `runtime-types`, `python-style`, `pydantic-practices`, and
`source-test-coverage` profiles all emitted valid JSON with empty stderr.
Runtime-types remains at 83 findings. Python-style is 254 findings, including
154 legacy Pydantic fields; the schema-2 `ForeignPcbReport` and its tests add no
style or runtime-type findings. The two error-threshold profiles exit 1 on
their repository-wide findings; Pydantic-practices exits 0 with zero findings.
The source/test profile exits 0 with 987 informational findings and zero
errors. Dirty source and test paths remain unverified, so this is route
declaration evidence rather than revision-matched execution proof.

Receipts are under
`build/alphus-v0.0.2/foreign-pcb-status-v2-20261210T1024Z/`. No released gate
was enabled and no new upstream complaint was identified. The `ForeignPcbReport`
schema-2 change locally closes the existing toolchain-evidence gap and keeps
schema-1 reads; the consumer finding and its mitigation remain distinct from
upstream complaint reporting.
