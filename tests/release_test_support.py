"""Release-readiness tests; all release checks remain read-only and non-authorizing."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    InterfacesCatalog,
    LibrariesCatalog,
    ProductRecord,
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseClass,
    ReleaseInterface,
    ReleaseLibrary,
    ReleaseManifest,
    ReleaseStatus,
    ReleaseVariant,
)
from tests.support import commit_test_baseline, initialize_git, template_root


class ReleaseReadinessFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="release-readiness-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "template"
        shutil.copytree(
            template_root(),
            self.root,
            ignore=shutil.ignore_patterns(".git", "build", ".evidence", "__pycache__"),
        )
        initialize_git(self.root)
        commit_test_baseline(self.root)
        self.commit = subprocess.run(
            ("git", "-C", str(self.root), "rev-parse", "HEAD"),
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        product_path = self.root / "examples/products/status-indicator-system/product.json"
        product = read_model(product_path, ProductRecord)
        write_model(product_path, product.model_copy(update={"maturity": "engineering_review"}))

    def manifest(self, **updates: object) -> ReleaseManifest:
        artifact_path = self.root / "docs/workflow/PRODUCT_WORKFLOW.md"
        base = ReleaseManifest(
            release_id="status-review-A",
            release_class=ReleaseClass.ENGINEERING_REVIEW,
            status=ReleaseStatus.CANDIDATE,
            source_commit=self.commit,
            toolchain_id="kicad-10.0.5",
            variants=(
                ReleaseVariant(
                    product="status-indicator-system",
                    product_revision="A",
                    variant="STANDARD",
                    variant_revision="A",
                ),
            ),
            libraries=tuple(
                ReleaseLibrary(
                    id=library.id,
                    version=library.version,
                    provenance_sha256=library.provenance_sha256,
                    licensing_sha256=library.licensing_sha256,
                )
                for library in read_model(
                    self.root / "catalog/libraries.json", LibrariesCatalog
                ).libraries
            ),
            interfaces=tuple(
                ReleaseInterface(id=interface.id, revision=interface.revision)
                for interface in read_model(
                    self.root / "catalog/interfaces.json", InterfacesCatalog
                ).interfaces
            ),
            checks={
                "repository": "PASS",
                "product_model": "PASS",
                "generation_drift": "PASS",
                "harness": "PASS",
                "kicad": "PASS",
            },
            artifacts=(
                ReleaseArtifact(
                    id="review-workflow-record",
                    kind=ReleaseArtifactKind.REVIEW_RECORD,
                    path="docs/workflow/PRODUCT_WORKFLOW.md",
                    sha256=hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
                    intended_use="Independent engineering review workflow record.",
                ),
            ),
        )
        return base.model_copy(update=updates)

    def git(self, _root: Path, *args: str) -> str:
        if args == ("rev-parse", "HEAD"):
            return self.commit
        if args == ("status", "--porcelain=v1", "--untracked-files=all"):
            return ""
        raise AssertionError(f"Unexpected Git query: {args}")
