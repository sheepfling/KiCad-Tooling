"""Captured product evidence and drawing files used by cross-record policy."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .contracts import repo_path
from .evidence import digest as file_digest
from .model_primitives import RepositoryPath
from .product_models import ProductRecord
from .product_source_inputs import ProductFileIdentity

ProductSupportingFileState = Literal["PRESENT", "MISSING", "UNAVAILABLE"]


@dataclass(frozen=True, slots=True)
class ProductSupportingFileInput:
    """One exact source state for a product evidence file or mechanical drawing."""

    path: RepositoryPath
    state: ProductSupportingFileState
    identity: ProductFileIdentity | None
    issue: str | None

    def __post_init__(self) -> None:
        if self.state == "PRESENT":
            if self.identity is None or self.identity.path != self.path or self.issue is not None:
                raise ValueError("Present product files require a matching stable identity")
        elif self.identity is not None or not self.issue:
            raise ValueError("Unavailable product files require an issue and no identity")


@dataclass(frozen=True, slots=True)
class ProductSupportingFileCapture:
    """Unique, ordered supporting-file states for one selected product record."""

    product_id: str
    files: tuple[ProductSupportingFileInput, ...]

    def __post_init__(self) -> None:
        paths = tuple(item.path for item in self.files)
        if paths != tuple(sorted(set(paths))):
            raise ValueError("Product supporting files must be unique and path ordered")

    def require_product_scope(self, product: ProductRecord) -> None:
        """Ensure validation consumes the support paths declared by this record."""
        expected = tuple(
            sorted(
                {record.path for record in product.evidence}
                | {handoff.drawing for handoff in product.mechanical}
            )
        )
        actual = tuple(item.path for item in self.files)
        if self.product_id != product.id or actual != expected:
            raise ValueError("Product supporting-file capture differs from its product record")

    def for_path(self, path: RepositoryPath) -> ProductSupportingFileInput:
        """Return the captured state for one authored supporting-file path."""
        for item in self.files:
            if item.path == path:
                return item
        raise ValueError(f"Product supporting-file capture omits {path}")


def _capture_file(root: Path, path: RepositoryPath) -> ProductSupportingFileInput:
    try:
        absolute = repo_path(root, path)
        identity = ProductFileIdentity(path=path, sha256=file_digest(absolute))
    except FileNotFoundError as exc:
        return ProductSupportingFileInput(path, "MISSING", None, str(exc))
    except (OSError, ValueError) as exc:
        return ProductSupportingFileInput(path, "UNAVAILABLE", None, str(exc))
    return ProductSupportingFileInput(path, "PRESENT", identity, None)


def capture_product_supporting_files(
    root: Path,
    product: ProductRecord,
) -> ProductSupportingFileCapture:
    """Capture every referenced evidence and drawing file once with stable hashing."""
    paths = tuple(
        sorted(
            {record.path for record in product.evidence}
            | {handoff.drawing for handoff in product.mechanical}
        )
    )
    capture = ProductSupportingFileCapture(
        product_id=product.id,
        files=tuple(_capture_file(root.resolve(), path) for path in paths),
    )
    capture.require_product_scope(product)
    return capture


def require_product_supporting_files_current(
    root: Path,
    capture: ProductSupportingFileCapture,
) -> None:
    """Re-read the same paths and reject any changed state or digest."""
    current = tuple(_capture_file(root.resolve(), item.path) for item in capture.files)
    if current != capture.files:
        raise ValueError("Product supporting files changed during operation")
