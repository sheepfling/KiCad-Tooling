"""Review focused and full repository scopes in the hosted workflow."""

from __future__ import annotations

import unittest

from tests.support import SOURCE_ROOT


class CiHostedScopeTests(unittest.TestCase):
    def test_hosted_scope_runs_focused_prs_and_full_main_or_manual_checks(self) -> None:
        workflow = (SOURCE_ROOT / ".github/workflows/kicad-template.yml").read_text(
            encoding="utf-8"
        )
        scope = workflow.split("  scope:\n", 1)[1].split("  project-matrix:\n", 1)[0]
        matrix = workflow.split("  project-matrix:\n", 1)[1].split("  python-tests:\n", 1)[0]
        portable = workflow.split("  python-tests:\n", 1)[1].split("  kicad:\n", 1)[0]
        release = workflow.split("  release-rehearsal:\n", 1)[1].split("  engineering-gate:\n", 1)[
            0
        ]
        self.assertIn("fetch-depth: 0", scope)
        self.assertIn(
            'kicad_tooling.ci_hosted plan --event "$EVENT_NAME" --base "$BASE_SHA"', scope
        )
        self.assertIn('--focus "$DISPATCH_FOCUS" --value "$DISPATCH_VALUE"', scope)
        self.assertIn(
            'kicad_tooling.ci_hosted matrix --scope "$CHECK_SCOPE" --projects "$CI_PROJECTS"',
            matrix,
        )
        self.assertIn("needs.scope.outputs.scope != 'docs'", matrix)
        self.assertIn("fromJSON(needs.scope.outputs.portable-matrix)", portable)
        self.assertIn('kicad_tooling.ci_hosted portable --scope "$CHECK_SCOPE"', portable)
        self.assertIn('--projects "$CI_PROJECTS" --docs-changed "$DOCS_CHANGED" --jobs 4', portable)
        self.assertIn("timeout-minutes: 13", portable)
        self.assertIn("cache-dependency-path: requirements-tooling.txt", portable)
        self.assertIn("if: matrix.os != 'windows-2022'", portable)
        self.assertIn(
            "pip install --disable-pip-version-check -r requirements-tooling.txt", portable
        )
        self.assertNotIn("kicad_tooling.ci_hosted windows-types", portable)
        self.assertIn("kicad_tooling.ci_hosted windows-smoke", portable)
        self.assertIn("kicad_tooling.ci_hosted source-clean", portable)
        self.assertIn(
            "if: needs.scope.outputs.scope == 'full' && matrix.os != 'windows-2022'", portable
        )
        self.assertIn(
            "if: needs.scope.outputs.scope == 'full' && needs.kicad.result == 'success'", release
        )
        self.assertIn("kicad_tooling.ci_hosted release", release)

    def test_hosted_native_and_release_work_do_not_wait_for_windows(self) -> None:
        workflow = (SOURCE_ROOT / ".github/workflows/kicad-template.yml").read_text(
            encoding="utf-8"
        )
        native = workflow.split("  kicad:\n", 1)[1].split("  release-rehearsal:\n", 1)[0]
        release = workflow.split("  release-rehearsal:\n", 1)[1].split("  engineering-gate:\n", 1)[
            0
        ]
        self.assertIn("needs: [scope, project-matrix]", native)
        self.assertIn("needs: [scope, kicad]", release)
        self.assertNotIn("python-tests", native)
        self.assertNotIn("python-tests", release)
