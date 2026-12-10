"""Release-readiness tests; all release checks remain read-only and non-authorizing."""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

from kicad_tooling.hwrepo import release as release_module
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.governance_models import GovernanceRecord, TeamPolicy
from kicad_tooling.hwrepo.models import (
    DeviationStatus,
    ProductIndex,
    ProductRecord,
    ProjectKind,
    ReleaseApproval,
    ReleaseClass,
    ReleaseDeviation,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release import (
    check,
)
from kicad_tooling.hwrepo.release_approval import review_release_approval
from kicad_tooling.hwrepo.release_repository import (
    load_release_repository,
    load_release_repository_capture,
    selected_project_records,
)
from kicad_tooling.hwrepo.scaffold import new_project
from tests.release_test_support import ReleaseReadinessFixture


class ReleaseReadinessTests(ReleaseReadinessFixture):
    def test_self_declared_passing_checks_cannot_supply_release_evidence(self) -> None:
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, self.manifest())
        self.assertEqual(report.status, "FAIL", report.issues)
        self.assertIn("RELEASE_EVIDENCE", {finding.code for finding in report.issues})
        self.assertFalse(report.build_authorized)

    def test_commit_mismatch_and_open_deviation_fail(self) -> None:
        deviation = ReleaseDeviation(
            id="DV-1",
            scope=("training-uno-indicator",),
            owner="Configuration manager",
            reason="Demonstrates a blocked release deviation.",
            status=DeviationStatus.OPEN,
            expires=date(2026, 9, 8),
            evidence=(),
        )
        manifest = self.manifest(source_commit="b" * 40, deviations=(deviation,))
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, manifest, today=date(2026, 9, 7))
        self.assertEqual(report.status, "FAIL")
        self.assertEqual(
            {finding.code for finding in report.issues},
            {"RELEASE_COMMIT", "DEVIATION_STATUS", "DEVIATION_EVIDENCE", "RELEASE_EVIDENCE"},
        )

    def test_prototype_rejects_candidate_training_level_controls(self) -> None:
        manifest = self.manifest(release_class=ReleaseClass.PROTOTYPE)
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, manifest)
        self.assertEqual(report.status, "FAIL")
        self.assertTrue(
            {"RELEASE_MATURITY", "RELEASE_STATUS", "RELEASE_APPROVAL", "RELEASE_TAG"}.issubset(
                {finding.code for finding in report.issues}
            )
        )

    def test_release_class_enforces_the_catalogued_assurance_floor(self) -> None:
        product_path = self.root / "examples/products/status-indicator-system/product.json"
        product = read_model(product_path, ProductRecord)
        write_model(product_path, product.model_copy(update={"maturity": "prototype"}))
        manifest = self.manifest(release_class=ReleaseClass.PROTOTYPE)
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, manifest)
        self.assertIn("RELEASE_ASSURANCE", {finding.code for finding in report.issues})

    def test_release_catalog_capture_rejects_changed_library_and_interface_sources(self) -> None:
        capture = load_release_repository_capture(self.root, self.manifest())
        catalogs = capture.require_catalog_inputs()
        for source in (
            catalogs.library_catalog_source,
            catalogs.product_catalog_inputs.interfaces.source,
        ):
            with self.subTest(path=source.path):
                path = self.root / source.path
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                try:
                    with self.assertRaisesRegex(ValueError, "source changed"):
                        capture.require_current(self.root)
                finally:
                    path.write_bytes(original)

    def test_release_policy_inputs_share_registry_and_reject_stale_policy_sources(self) -> None:
        capture = load_release_repository_capture(self.root, self.manifest())
        policy_inputs = capture.policy_inputs
        self.assertIs(
            policy_inputs.registry_snapshot,
            capture.related_project_configuration_selection.registry,
        )
        self.assertIsNotNone(policy_inputs.release_policies)
        assert policy_inputs.release_policies is not None
        release_policy_path = self.root / policy_inputs.release_policies.source.path
        original_release_policy = release_policy_path.read_bytes()
        release_policy_path.write_bytes(original_release_policy + b"\n")
        try:
            with self.assertRaisesRegex(ValueError, "source changed"):
                capture.require_current(self.root)
        finally:
            release_policy_path.write_bytes(original_release_policy)

        approval = ReleaseApproval(
            electrical_reviewer="Reviewer A",
            integrator="Integrator B",
            approved_at=date(2026, 1, 1),
            evidence=("review-workflow-record",),
        )
        approved_capture = load_release_repository_capture(
            self.root,
            self.manifest(approval=approval),
        )
        team_policy = approved_capture.policy_inputs.require_team_policy()
        team_policy_path = self.root / team_policy.source.path
        original_team_policy = team_policy_path.read_bytes()
        team_policy_path.write_bytes(original_team_policy + b"\n")
        try:
            with self.assertRaisesRegex(ValueError, "changed"):
                approved_capture.require_current(self.root)
        finally:
            team_policy_path.write_bytes(original_team_policy)

        with (
            patch.object(release_module, "assurance_policy", side_effect=AssertionError),
            patch.object(release_module, "git", side_effect=self.git),
        ):
            readiness = check(
                self.root,
                self.manifest(),
                date(2026, 1, 2),
                capture=capture,
            )
        self.assertNotIn("RELEASE_ASSURANCE_POLICY", {issue.code for issue in readiness.issues})
        with patch(
            "kicad_tooling.hwrepo.release_approval.capture_release_policy_inputs",
            side_effect=AssertionError,
        ):
            review = review_release_approval(
                self.root,
                self.manifest(approval=approval),
                (),
                frozenset({"review-workflow-record"}),
                date(2026, 1, 2),
                policy_inputs=approved_capture.policy_inputs,
            )
        self.assertEqual(review.issues, ())
        self.assertIs(review.policy_inputs, approved_capture.policy_inputs)

    def test_release_approval_binds_governance_assignment_bytes(self) -> None:
        manifest = self.manifest(
            release_class=ReleaseClass.PROTOTYPE,
            status=ReleaseStatus.APPROVED,
            approval=ReleaseApproval(
                electrical_reviewer="Reviewer A",
                integrator="Integrator B",
                release_authority="Authority C",
                approved_at=date(2026, 1, 1),
                evidence=("review-workflow-record",),
            ),
        )
        capture = load_release_repository_capture(self.root, manifest)
        sources = capture.related_project_configuration_selection.projects
        project = next(item.project for item in sources if item.project.kind is not ProjectKind.PCB)
        governance_path = "records/release-reviewers.json"
        project = project.model_copy(update={"governance_record": governance_path})
        governance_path_on_disk = self.root / governance_path
        governance_path_on_disk.parent.mkdir(parents=True)
        write_model(
            governance_path_on_disk,
            GovernanceRecord(
                branch="master",
                required_status_checks=("tests",),
                authors=("Contributor A",),
                reviewers=("Reviewer A",),
                integrators=("Integrator B",),
                release_authorities=("Authority C",),
                branch_protection_evidence=("review-workflow-record",),
                branch_protection_verified_at="2026-01-01T00:00:00Z",
            ),
        )

        review = review_release_approval(
            self.root,
            manifest,
            (project,),
            frozenset({"review-workflow-record"}),
            date(2026, 1, 2),
            policy_inputs=capture.policy_inputs,
        )

        self.assertEqual(review.issues, ())
        assignment = review.governance_records[project.id]
        self.assertEqual(assignment.source.path, governance_path)
        review.require_current(self.root)
        original = governance_path_on_disk.read_bytes()
        governance_path_on_disk.write_bytes(original + b"\n")
        try:
            with self.assertRaisesRegex(ValueError, "changed during operation"):
                review.require_current(self.root)
        finally:
            governance_path_on_disk.write_bytes(original)

    def test_independent_release_review_rejects_project_authors(self) -> None:
        manifest = self.manifest(
            release_class=ReleaseClass.PROTOTYPE,
            status=ReleaseStatus.APPROVED,
            approval=ReleaseApproval(
                electrical_reviewer="Reviewer A",
                integrator="Integrator B",
                release_authority="Authority C",
                approved_at=date(2026, 1, 1),
                evidence=("review-workflow-record",),
            ),
        )
        capture = load_release_repository_capture(self.root, manifest)
        project = next(
            item.project
            for item in capture.related_project_configuration_selection.projects
            if item.project.kind is not ProjectKind.PCB
        )
        governance_path = "records/release-reviewers.json"
        project = project.model_copy(update={"governance_record": governance_path})
        governance_path_on_disk = self.root / governance_path
        governance_path_on_disk.parent.mkdir(parents=True)
        write_model(
            governance_path_on_disk,
            GovernanceRecord(
                branch="master",
                required_status_checks=("tests",),
                authors=("Reviewer A",),
                reviewers=("Reviewer A",),
                integrators=("Integrator B",),
                release_authorities=("Authority C",),
                branch_protection_evidence=("review-workflow-record",),
                branch_protection_verified_at="2026-01-01T00:00:00Z",
            ),
        )

        review = review_release_approval(
            self.root,
            manifest,
            (project,),
            frozenset({"review-workflow-record"}),
            date(2026, 1, 2),
            policy_inputs=capture.policy_inputs,
        )
        self.assertTrue(
            any(
                "independent electrical reviewer: Reviewer A" in issue.message
                for issue in review.issues
            ),
            review.issues,
        )

        team_policy_document = capture.policy_inputs.require_team_policy()
        policy_path = self.root / team_policy_document.source.path
        original_policy_bytes = policy_path.read_bytes()
        original_policy = read_model(policy_path, TeamPolicy)
        write_model(
            policy_path,
            original_policy.model_copy(update={"independent_review": False}),
        )
        try:
            non_independent_capture = load_release_repository_capture(self.root, manifest)
            permitted_review = review_release_approval(
                self.root,
                manifest,
                (project,),
                frozenset({"review-workflow-record"}),
                date(2026, 1, 2),
                policy_inputs=non_independent_capture.policy_inputs,
            )
            self.assertFalse(
                any(
                    "independent electrical reviewer" in issue.message
                    for issue in permitted_review.issues
                ),
                permitted_review.issues,
            )
        finally:
            policy_path.write_bytes(original_policy_bytes)

    def test_pcb_only_project_cannot_enter_a_build_release(self) -> None:
        created = new_project(self.root, "legacy-layout", ProjectKind.PCB_ONLY, "kicad-10.0.5")
        self.assertEqual(created.status, "PASS", created.issues)
        manifest = self.manifest(
            release_class=ReleaseClass.PROTOTYPE,
            projects=("legacy-layout",),
        )
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, manifest)
        self.assertIn("RELEASE_PROJECT_KIND", {finding.code for finding in report.issues})

    def test_variant_release_includes_every_declared_product_project(self) -> None:
        repository = load_release_repository(self.root, self.manifest())
        selected = selected_project_records(repository, repository.products)
        self.assertEqual(
            {project.id for project in selected},
            {
                "arduino-uno-status-led",
                "raspberry-pi-status-led",
                "status-indicator-wiring",
                "status-indicator-harness-interface",
            },
        )

    def test_variant_release_rejects_product_view_omitted_from_index(self) -> None:
        index_path = self.root / "catalog/products.json"
        index = read_model(index_path, ProductIndex)
        entry = next(item for item in index.products if item.id == "status-indicator-system")
        shortened = entry.model_copy(
            update={
                "project_ids": tuple(
                    name for name in entry.project_ids if name != "status-indicator-wiring"
                ),
            }
        )
        write_model(
            index_path,
            index.model_copy(
                update={
                    "products": tuple(
                        shortened if item.id == entry.id else item for item in index.products
                    ),
                }
            ),
        )
        with self.assertRaisesRegex(
            ValueError, "omits product-view project status-indicator-wiring"
        ):
            load_release_repository(self.root, self.manifest())
        self.assertIn(
            "RELEASE_DEPENDENCY",
            {finding.code for finding in check(self.root, self.manifest()).issues},
        )

    def test_revision_and_library_binding_cannot_be_stale(self) -> None:
        base = self.manifest()
        variant = base.variants[0].model_copy(update={"variant_revision": "B"})
        library = base.libraries[0].model_copy(update={"version": "0.1.1"})
        manifest = base.model_copy(update={"variants": (variant,), "libraries": (library,)})
        with patch("kicad_tooling.hwrepo.release.git", side_effect=self.git):
            report = check(self.root, manifest)
        self.assertEqual(report.status, "FAIL")
        self.assertTrue(
            {"RELEASE_VARIANT_REVISION", "RELEASE_LIBRARY"}.issubset(
                {finding.code for finding in report.issues}
            )
        )
