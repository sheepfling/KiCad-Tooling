"""Tests for deterministic Markdown layout and repository-documentation policy."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.documentation import check
from kicad_tooling.hwrepo.documentation_models import DocumentationException, DocumentationPolicy

pytestmark = pytest.mark.documentation_lint


@pytest.fixture
def docs_root(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "catalog").mkdir()
    return tmp_path


def write_policy(
    root: Path,
    roots: tuple[str, ...] = ("README.md",),
    exceptions: tuple[DocumentationException, ...] = (),
    documentation_namespaces: tuple[str, ...] = (),
) -> None:
    write_model(
        root / "catalog/documentation-policy.json",
        DocumentationPolicy(
            roots=roots,
            exceptions=exceptions,
            documentation_namespaces=documentation_namespaces,
        ),
    )


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def codes(root: Path) -> set[str]:
    return {finding.code for finding in check(root).issues}


def test_valid_document_graph_passes(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n\n[Guide](docs/guide.md#usage)\n")
    write(docs_root, "docs/guide.md", "# Guide\n\n## Usage\n")

    report = check(docs_root)

    assert report.status == "PASS"
    assert report.documents == 2


def test_uppercase_markdown_extension_is_checked(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n\n[Review](docs/REVIEW.MD)\n")
    write(docs_root, "docs/REVIEW.MD", "# Review\n\n[Broken](missing.md)\n")
    report = check(docs_root)
    assert report.documents == 2
    assert "DOC102" in {finding.code for finding in report.issues}


def test_legal_text_keeps_upstream_format_but_unsafe_links_still_fail(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n")
    original = "Copyright fixture\n\tPreserve this upstream layout.  \n"
    write(docs_root, "vendor/LICENSE.md", original)
    assert codes(docs_root) == set()
    assert (docs_root / "vendor/LICENSE.md").read_text() == original
    write(docs_root, "vendor/LICENSE.md", original + "[Missing](missing.md)\n")
    assert codes(docs_root) == {"DOC102"}


def test_case_mismatch_and_missing_fragment_fail(docs_root: Path) -> None:
    write_policy(docs_root)
    write(
        docs_root,
        "README.md",
        "# Root\n\n[Wrong case](docs/Guide.md)\n[Bad fragment](#not-here)\n",
    )
    write(docs_root, "docs/guide.md", "# Guide\n")

    assert codes(docs_root) == {"DOC101", "DOC103", "DOC105"}


def test_project_readme_is_discovered_without_a_central_link_edit(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Repository\n")
    write(
        docs_root,
        "projects/battery-board/README.md",
        "# Battery board\n\n[Design](docs/design.md)\n",
    )
    write(docs_root, "projects/battery-board/docs/design.md", "# Design notes\n")
    assert codes(docs_root) == set()
    write(docs_root, "projects/battery-board/docs/forgotten.md", "# Forgotten notes\n")
    assert codes(docs_root) == {"DOC105"}


def test_parent_relative_links_within_repository_are_valid(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n\n[Guide](docs/guide.md)\n")
    write(docs_root, "docs/guide.md", "# Guide\n\n[Home](../README.md)\n")
    assert codes(docs_root) == set()
    write(docs_root, "docs/guide.md", "# Guide\n\n[Escape](../../outside.md)\n")
    assert codes(docs_root) == {"DOC101"}


def test_encoded_and_angle_bracket_spaces_resolve_without_allowing_encoded_escape(
    docs_root: Path,
) -> None:
    write_policy(docs_root)
    write(docs_root, "docs/board notes.md", "# Board notes\n")
    write(docs_root, "docs/native #1.kicad_pro", "{}")
    for link in ("docs/board%20notes.md", '<docs/board notes.md> "Title"'):
        write(
            docs_root,
            "README.md",
            f"# Root\n\n[Board]({link})\n[Native](docs/native%20%231.kicad_pro)\n",
        )
        assert codes(docs_root) == set()
    write(
        docs_root,
        "docs/board notes.md",
        "# Board notes\n\n[Escape](%2E%2E/%2E%2E/outside.md)\n",
    )
    assert codes(docs_root) == {"DOC101"}


def test_path_escape_and_orphan_fail(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n\n[Escape](../outside.md)\n")
    write(docs_root, "docs/orphan.md", "# Orphan\n")

    assert codes(docs_root) == {"DOC101", "DOC105"}


def test_configured_documentation_namespaces_keep_the_root_uncluttered(
    docs_root: Path,
) -> None:
    write_policy(
        docs_root,
        documentation_namespaces=("docs/workflow", "docs/team"),
    )
    write(docs_root, "README.md", "# Root\n\n[Docs](docs/README.md)\n")
    write(
        docs_root,
        "docs/README.md",
        "# Documentation\n\n[Workflow](workflow/guide.md)\n[Team](team/README.md)\n",
    )
    write(docs_root, "docs/workflow/guide.md", "# Guide\n")
    write(docs_root, "docs/team/README.md", "# Team documentation\n")
    assert codes(docs_root) == set()

    write(docs_root, "docs/run-2026-09-10.md", "# One run\n")
    assert codes(docs_root) == {"DOC105", "DOC106"}


def test_documentation_namespace_must_be_below_docs(docs_root: Path) -> None:
    write_policy(docs_root, documentation_namespaces=("reports",))
    write(docs_root, "README.md", "# Root\n")
    assert codes(docs_root) == {"DOC900"}


def test_unsafe_policy_path_fails_closed(docs_root: Path) -> None:
    write_policy(docs_root, roots=("../outside.md",))
    write(docs_root, "README.md", "# Root\n")

    assert codes(docs_root) == {"DOC900"}


def test_layout_rules_fail_before_review(docs_root: Path) -> None:
    write_policy(docs_root)
    write(docs_root, "README.md", "# Root\n\tTabbed\n\n#### Skipped\n\n```python\n")

    assert codes(docs_root) == {"MD001", "MD003", "MD005"}


def test_active_scoped_exception_is_used_but_expired_exception_fails(docs_root: Path) -> None:
    active = DocumentationException(
        id="permit-tabs",
        code="MD001",
        path="README.md",
        reason="Compatibility fixture under review.",
        expires=date(2026, 9, 8),
    )
    expired = DocumentationException(
        id="expired-example",
        code="MD002",
        path="README.md",
        reason="Demonstrates expiry enforcement.",
        expires=date(2026, 9, 6),
    )
    write_policy(docs_root, exceptions=(active, expired))
    write(docs_root, "README.md", "# Root\n\tCompatibility fixture\n")

    report = check(docs_root, today=date(2026, 9, 7))

    assert report.status == "FAIL"
    assert {finding.code for finding in report.issues} == {"DOC201"}
