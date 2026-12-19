"""Share one source capture between enabled hierarchical review rules."""

from pathlib import Path

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_hierarchical_labels import hierarchical_label_candidates
from .design_lint_hierarchical_shapes import hierarchical_shape_candidates
from .design_lint_types import Candidate
from .schematic_hierarchical_labels import HierarchicalBoundary, hierarchical_boundaries
from .source_state_models import SourceHashInventory

_HIERARCHY_RULES = frozenset(
    {
        "schematic.hierarchical_label_mismatch",
        "schematic.hierarchical_label_shape_mismatch",
    }
)


def hierarchical_review_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    hashes: SourceHashInventory,
    netlist_sha256: str | None,
    version: str,
    rules: tuple[DesignLintRuleOverride, ...],
) -> tuple[Candidate, ...]:
    """Capture once when at least one supported hierarchy rule is enabled."""
    if not any(rule.rule_id in _HIERARCHY_RULES and rule.mode != "off" for rule in rules):
        return ()
    boundaries: tuple[HierarchicalBoundary, ...] | None = None
    issue: str | None = None
    if version in {"10.0.0", "10.0.5"}:
        try:
            boundaries = hierarchical_boundaries(root, root_path, project_directory, hashes)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            issue = f"{type(exc).__name__}: {exc}"
    return (
        *hierarchical_label_candidates(
            root,
            root_path,
            project_directory,
            hashes,
            netlist_sha256,
            version,
            rules,
            boundaries,
            issue,
        ),
        *hierarchical_shape_candidates(
            root,
            root_path,
            project_directory,
            hashes,
            version,
            rules,
            boundaries,
            issue,
        ),
    )
