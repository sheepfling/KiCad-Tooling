"""Shared synthetic product-policy setup for focused product test suites."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from kicad_tooling.hwrepo.models import ProductRecord
from kicad_tooling.hwrepo.product import load_repository, validate_product
from tests.support import template_root


class ProductFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.root = template_root()
        self.repository = load_repository(self.root)
        self.product = self.repository.products[0]
        self.data = self.product.model_dump(mode="json", by_alias=True)
        self.parts = self.repository.parts
        self.interfaces = self.repository.interfaces
        self.projects = self.repository.projects
        self.temporary = tempfile.TemporaryDirectory(prefix="product-policy-")
        self.addCleanup(self.temporary.cleanup)
        self.temp = Path(self.temporary.name)

    def model(self, data=None) -> ProductRecord:
        raw = self.data if data is None else data
        return ProductRecord.model_validate_json(json.dumps(raw))

    def codes(self, data=None, root=None, parts=None):
        raw = self.data if data is None else data
        try:
            product = self.model(raw)
        except ValidationError:
            return {"SCHEMA"}
        active_parts = self.parts if parts is None else parts
        return {
            issue.code
            for issue in validate_product(
                self.root if root is None else root,
                product,
                active_parts,
                self.interfaces,
                self.projects,
            )
        }

    def stage(self):
        for directory in (
            "catalog",
            "examples",
            "docs",
        ):
            shutil.copytree(self.root / directory, self.temp / directory)
        return self.temp
