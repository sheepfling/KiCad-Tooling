"""Validate the typed form boundary used by the parts assistant."""

from __future__ import annotations

import unittest

from kicad_tooling.hwrepo.models import PartSelectionAssignment, PurchasingPreferences
from kicad_tooling.hwrepo.parts_assistant import Form, render_html


class FormTests(unittest.TestCase):
    def test_form_rejects_duplicate_unknown_and_invalid_quantities(self) -> None:
        with self.assertRaisesRegex(ValueError, "more than once"):
            Form.decode(b"boards=1&boards=2")
        for body in (
            b"boards=1",
            b"boards=1&spare_percent=0&spare_minimum=0&path=x",
            b"boards=-1&spare_percent=0&spare_minimum=0",
            b"boards=0&spare_percent=0&spare_minimum=0",
            b"boards=1&spare_percent=101&spare_minimum=0",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                Form.decode(body).quantities()
        with self.assertRaises(ValueError):
            Form.decode(b"path=/private/secret").assignments()
        with self.assertRaises(ValueError):
            Form.decode(b"part...%2FR1=identity").assignments()
        with self.assertRaises(ValueError):
            Form.decode(b"plan=anything").empty()

    def test_form_converts_to_immutable_typed_values(self) -> None:
        self.assertEqual(
            Form.decode(b"part.R1=resistor-1k").assignments(),
            (PartSelectionAssignment(reference="R1", part_id="resistor-1k"),),
        )
        self.assertEqual(
            Form.decode(b"boards=4&spare_percent=10&spare_minimum=2").quantities(),
            PurchasingPreferences(boards=4, spare_percent=10, spare_minimum=2),
        )

    def test_cad_source_form_accepts_only_exact_ids_and_bounded_expected_mpn(self) -> None:
        self.assertEqual(Form.decode(b"id=C2040&expected_mpn=").cad_source(), ("C2040", None))
        self.assertEqual(
            Form.decode(b"id=C2040&expected_mpn=NE555P").cad_source(), ("C2040", "NE555P")
        )
        for body in (
            "id=C2040",
            "id=C2040&expected_mpn=&path=/tmp/model",
            "id=C2040&expected_mpn=&refresh=true",
            "id=&expected_mpn=",
            "id=c2040&expected_mpn=",
            "id=C0&expected_mpn=",
            "id=C02040&expected_mpn=",
            "id=C../2040&expected_mpn=",
            "id=../C2040&expected_mpn=",
            "id=https://example.test/C2040&expected_mpn=",
            "id=C2040%0A&expected_mpn=",
            "id=" + "C" + "1" * 32 + "&expected_mpn=",
            "id=C2040&expected_mpn=%20NE555P",
            "id=C2040&expected_mpn=NE555P%0A",
            "id=C2040&expected_mpn=%7F",
            "id=C2040&expected_mpn=" + "a" * 201,
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                Form.decode(body.encode()).cad_source()

    def test_page_has_no_source_html_injection_or_download_json_workflow(self) -> None:
        html = render_html("board<script>alert(1)</script>", PurchasingPreferences(), "nonce-safe")
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("board&lt;script&gt;", html)
        self.assertNotIn("innerHTML", html)
        self.assertNotIn("Download selection", html)
        self.assertIn("element('pre',report.diff)", html)
        self.assertIn("$('scan').click()", html)
        self.assertIn("Add matched models", html)
        self.assertIn("filter(issue=>!shownIssues.has(issue))", html)
        self.assertIn("CAD matching checks pads and preserves library model settings", html)
        self.assertNotIn("confirms its library alignment", html)
        self.assertIn("element('button','Send BOM to DigiKey')", html)
        self.assertIn("action('digikey','handoff-status'", html)
        self.assertIn("No API key is needed", html)
        self.assertIn("link.rel='noopener noreferrer'", html)
        self.assertIn("['boards','spare_percent','spare_minimum'].forEach", html)
        self.assertIn("clearOrderView();", html)
        self.assertIn("new URLSearchParams({review:report.receipt_dir})", html)
        self.assertIn("Find CAD for a part", html)
        self.assertIn("Add CAD to this project", html)
        self.assertIn("Check STEP alignment", html)
        self.assertIn("renderStepViews(parent)", html)
        self.assertIn("['top','turned','bottom','angled']", html)
        self.assertIn("Expected manufacturer part number (optional)", html)
        self.assertIn("action('source-cad','source-status'", html)
        self.assertIn("action('import-cad','source-status'", html)
        self.assertIn("Checks compare files and pin numbers.", html)
        self.assertIn("WRL model included", html)
        self.assertIn(
            "STEP export is not verified; review actual fit, dimensions and polarity.", html
        )
        self.assertIn("Source and review limits", html)
        self.assertIn("Update PCB from Schematic (F8)", html)
        self.assertIn("element('p','KiCad symbol: '+report.symbol_id)", html)
        self.assertLess(html.index('id="source-heading"'), html.index('id="cad-heading"'))
