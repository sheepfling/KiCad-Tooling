"""Supplier handoff parity and one-attempt safety regressions."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client
from pydantic import ValidationError

from kicad_tooling.hwrepo import mcp_parts_extensions, part_picker, supplier_handoff
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    PartSelectionAssignment,
    PartSelectionMap,
    PartSelectionReport,
    PurchasingReport,
    SupplierHandoffPlan,
    SupplierHandoffReport,
)
from kicad_tooling.hwrepo.parts_workflow import save_report
from tests.parts_extensions_test_support import PartsExtensionsSupport

_REVIEW_URL = "https://www.digikey.com/short/abc1234"


class SupplierHandoffParityTests(PartsExtensionsSupport):
    def test_supplier_handoff_outcome_requires_matching_attempt_evidence(self) -> None:
        base = {
            "project_id": "controller",
            "handoff": "build/supplier-handoffs/run-1/handoff.json",
            "handoff_sha256": "a" * 64,
            "payload_sha256": "b" * 64,
        }
        attempt = {"attempt_receipt": f"build/supplier-submissions/{'c' * 64}.json"}
        valid = (
            base | {"status": "PREPARED"},
            base | {"status": "SENT", **attempt, "single_use_url": _REVIEW_URL},
            base | {"status": "UNCERTAIN", **attempt, "issues": ("Delivery is unconfirmed",)},
            base | {"status": "BLOCKED", **attempt, "issues": ("Source changed",)},
            base
            | {
                "status": "BLOCKED",
                **attempt,
                "single_use_url": _REVIEW_URL,
                "issues": ("Source changed after the supplier response",),
            },
        )
        for record in valid:
            with self.subTest(status=record["status"]):
                report = SupplierHandoffReport.model_validate(record)
                self.assertEqual(
                    SupplierHandoffReport.model_validate_json(report.model_dump_json()), report
                )

        invalid = (
            base | {"status": "PREPARED", **attempt},
            base | {"status": "PREPARED", "issues": ("Unexpected outcome",)},
            base | {"status": "SENT", **attempt},
            base | {"status": "SENT", "single_use_url": _REVIEW_URL},
            base
            | {
                "status": "SENT",
                **attempt,
                "single_use_url": _REVIEW_URL,
                "issues": ("Unexpected issue",),
            },
            base | {"status": "UNCERTAIN"},
            base | {"status": "UNCERTAIN", **attempt},
            base
            | {
                "status": "UNCERTAIN",
                **attempt,
                "single_use_url": _REVIEW_URL,
                "issues": ("Inconsistent",),
            },
            base | {"status": "BLOCKED"},
            base | {"status": "BLOCKED", **attempt},
        )
        for record in invalid:
            with (
                self.subTest(status=record["status"], fields=sorted(record)),
                pytest.raises(ValidationError),
            ):
                SupplierHandoffReport.model_validate(record)

    @pytest.mark.parity_lint
    async def test_supplier_prepare_and_submit_cli_protocol_parity(self) -> None:
        order = self.use_order()
        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post",
            side_effect=AssertionError("offline preparation"),
        ):
            cli = await self.cli(
                SupplierHandoffReport,
                "--prepare-handoff",
                self.order_path,
                "--output",
                "build/supplier-handoffs/cli",
            )
            async with Client(create_server(self.root, allow_exports=True)) as client:
                prepared = await self.call(
                    client,
                    "prepare_supplier_handoff",
                    SupplierHandoffReport,
                    project_id="controller",
                    view_id="mcp",
                    parts_report=self.order_path,
                )
        self.assertEqual(self.semantic(cli, cli.handoff), self.semantic(prepared, prepared.handoff))
        cli_plan = read_model(self.root / cli.handoff, SupplierHandoffPlan)
        plan = read_model(self.root / prepared.handoff, SupplierHandoffPlan)
        self.assertEqual((cli_plan, plan.source_hashes), (plan, order.source_hashes))
        self.assertIsNone(plan.preconditions["examples/projects/controller/docs/purchasing.json"])
        self.assertEqual(
            digest((self.root / prepared.handoff).parent / "payload.json"), prepared.payload_sha256
        )
        self.assertEqual(
            plan.payload_sha256,
            hashlib.sha256(plan.payload.model_dump_json(by_alias=True).encode()).hexdigest(),
        )
        # Independent copies run both complete submission paths while retaining
        # byte-identical source/review contracts and a separate attempt ledger.
        protocol_root = self.root
        cli_root = self.base / "cli-submission"
        shutil.copytree(protocol_root, cli_root)
        self.root = cli_root
        cli_result = await self.cli(
            SupplierHandoffReport,
            "--submit-handoff",
            cli.handoff,
            "--expected-sha256",
            cli.handoff_sha256,
            "--allow-supplier-submissions",
            stub_http=True,
        )
        self.root = protocol_root
        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post",
            return_value=json.dumps(_REVIEW_URL).encode(),
        ) as post:
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                result = await self.call(
                    client,
                    "submit_supplier_handoff",
                    SupplierHandoffReport,
                    handoff=prepared.handoff,
                    expected_sha256=prepared.handoff_sha256,
                )
            self.assertEqual(post.call_count, 1)
        self.assertEqual(
            self.semantic(result, result.handoff), self.semantic(cli_result, cli_result.handoff)
        )
        # A copied handle in the same checkout shares the durable attempt digest.
        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post",
            side_effect=AssertionError("must not resubmit"),
        ):
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                repeated = await self.call(
                    client,
                    "submit_supplier_handoff",
                    SupplierHandoffReport,
                    handoff=cli.handoff,
                    expected_sha256=cli.handoff_sha256,
                )
        self.assertEqual(repeated.handoff, cli.handoff)
        self.assertEqual(
            self.semantic(repeated, repeated.handoff), self.semantic(result, result.handoff)
        )
        self.assertEqual(result.status, "SENT")
        self.assertEqual(result.single_use_url, _REVIEW_URL)
        self.assertFalse(result.purchase_authorized)
        self.assertFalse(result.build_authorized)

    async def prepared_handoff(self, view_id="review") -> SupplierHandoffReport:
        async with Client(create_server(self.root, allow_exports=True)) as client:
            return await self.call(
                client,
                "prepare_supplier_handoff",
                SupplierHandoffReport,
                project_id="controller",
                view_id=view_id,
                parts_report=self.order_path,
            )

    async def test_supplier_capability_digest_and_stale_review_reject_before_network(self) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        arguments = {"handoff": prepared.handoff, "expected_sha256": prepared.handoff_sha256}
        async with Client(
            create_server(self.root, allow_exports=True, allow_edits=True, allow_checks=True)
        ) as client:
            self.assertNotIn(
                "submit_supplier_handoff", {tool.name for tool in (await client.list_tools()).tools}
            )
            self.assertTrue((await client.call_tool("submit_supplier_handoff", arguments)).is_error)
        with patch("kicad_tooling.hwrepo.digikey_handoff._post") as post:
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                self.assertTrue(
                    (
                        await client.call_tool(
                            "submit_supplier_handoff", {**arguments, "expected_sha256": "0" * 64}
                        )
                    ).is_error
                )
                schematic = self.parts_fixture.island / "kicad/controller.kicad_sch"
                schematic.write_bytes(schematic.read_bytes() + b"\n")
                self.assertTrue(
                    (await client.call_tool("submit_supplier_handoff", arguments)).is_error
                )
            post.assert_not_called()
        self.assertFalse((self.root / "build/supplier-submissions").exists())

    async def test_supplier_uncertain_attempt_is_persistent_and_never_retried(self) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        arguments = {"handoff": prepared.handoff, "expected_sha256": prepared.handoff_sha256}
        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post",
            side_effect=OSError("synthetic disconnect"),
        ) as post:
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                result = await self.call(
                    client, "submit_supplier_handoff", SupplierHandoffReport, **arguments
                )
            self.assertEqual(post.call_count, 1)
        self.assertEqual(result.status, "UNCERTAIN")
        assert result.attempt_receipt is not None
        self.assertEqual(
            read_model(self.root / result.attempt_receipt, SupplierHandoffReport), result
        )
        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post",
            side_effect=AssertionError("must never retry"),
        ) as post:
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                again = await self.call(
                    client, "submit_supplier_handoff", SupplierHandoffReport, **arguments
                )
            post.assert_not_called()
        self.assertEqual(again, result)

    async def test_supplier_attempt_is_reserved_before_post_and_source_drift_remains_blocked(
        self,
    ) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        reserved = []

        def external_reply(path, body):
            reserved.append(
                supplier_handoff.submit_supplier_handoff(
                    self.root, prepared.handoff, prepared.handoff_sha256
                )
            )
            schematic = self.parts_fixture.island / "kicad/controller.kicad_sch"
            schematic.write_bytes(schematic.read_bytes() + b"\n")
            return json.dumps(_REVIEW_URL).encode()

        with patch(
            "kicad_tooling.hwrepo.digikey_handoff._post", side_effect=external_reply
        ) as post:
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                result = await self.call(
                    client,
                    "submit_supplier_handoff",
                    SupplierHandoffReport,
                    handoff=prepared.handoff,
                    expected_sha256=prepared.handoff_sha256,
                )
            self.assertEqual(post.call_count, 1)
        self.assertEqual(reserved[0].status, "UNCERTAIN")
        self.assertEqual(result.status, "BLOCKED")
        self.assertIn("may already have received", " ".join(result.issues))
        self.assertFalse(result.purchase_authorized)

    async def test_part_apply_uses_reviewed_bytes_when_original_map_is_swapped(self) -> None:
        self.use_picker()
        fixture = self.picker_fixture
        alternate = fixture.part.model_copy(
            update={"id": "test-r1-alternate", "mpn": "TEST-ALTERNATE"}
        )
        fixture.set_parts(fixture.part, alternate)
        draft = fixture.draft()
        first = part_picker.selection(self.root, "controller", draft, fixture.receipt())
        spec = read_model(draft, PartSelectionMap)
        write_model(
            draft,
            spec.model_copy(
                update={
                    "assignments": (PartSelectionAssignment(reference="R1", part_id=alternate.id),)
                }
            ),
        )
        second = part_picker.selection(self.root, "controller", draft, fixture.receipt())
        self.assertEqual((first.status, second.status), ("PLAN", "PLAN"))
        assert first.locked_map is not None and second.locked_map is not None
        original = Path(first.locked_map)
        expected_sha = digest(original)
        replacement = Path(second.locked_map).read_bytes()
        original_output = mcp_parts_extensions._output

        def swap_after_review(root, view_id):
            original.write_bytes(replacement)
            return original_output(root, view_id)

        with patch(
            "kicad_tooling.hwrepo.mcp_parts_extensions._output", side_effect=swap_after_review
        ):
            async with Client(create_server(self.root, allow_edits=True)) as client:
                applied = await self.call(
                    client,
                    "apply_part_selection",
                    PartSelectionReport,
                    project_id="controller",
                    view_id="swap-apply",
                    selection_map=original.relative_to(self.root).as_posix(),
                    expected_sha256=expected_sha,
                )
        self.assertEqual(applied.status, "APPLIED", applied.issues)
        from kicad_tooling.hwrepo.part_cad import read_cad_components

        self.assertEqual(read_cad_components(self.root, "controller")[0].part_id, fixture.part.id)

    async def test_supplier_digest_race_cannot_substitute_another_valid_payload(self) -> None:
        self.use_order()
        first = await self.prepared_handoff("first")
        second_order = self.parts_fixture.review(boards=11)
        save_report(Path(second_order.receipt_dir), second_order)
        self.order_path = (
            (Path(second_order.receipt_dir) / "report.json").relative_to(self.root).as_posix()
        )
        second = await self.prepared_handoff("second")
        path = self.root / first.handoff
        first_bytes = path.read_bytes()
        second_bytes = (self.root / second.handoff).read_bytes()
        first_spec = read_model(path, SupplierHandoffPlan)
        calls = 0

        def swap_around_digest(candidate):
            nonlocal calls
            if candidate != path:
                return digest(candidate)
            calls += 1
            # Reproduce an ABA swap: checked digest belongs to the first plan,
            # while an unsafe subsequent path read would see the second plan.
            if calls % 2:
                observed = digest(candidate)
                path.write_bytes(second_bytes)
                return observed
            path.write_bytes(first_bytes)
            return digest(candidate)

        with (
            patch("kicad_tooling.hwrepo.supplier_handoff.digest", side_effect=swap_around_digest),
            patch(
                "kicad_tooling.hwrepo.digikey_handoff._post",
                return_value=json.dumps(_REVIEW_URL).encode(),
            ) as post,
        ):
            async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
                result = await client.call_tool(
                    "submit_supplier_handoff",
                    {"handoff": first.handoff, "expected_sha256": first.handoff_sha256},
                )
        self.assertGreater(calls, 0)
        for call in post.call_args_list:
            self.assertEqual(
                call.args[1], first_spec.payload.model_dump_json(by_alias=True).encode()
            )
        if not result.is_error:
            retained = SupplierHandoffReport.model_validate_json(
                json.dumps(result.structured_content)
            )
            self.assertIn(retained.status, {"SENT", "BLOCKED", "UNCERTAIN"})

    async def test_supplier_existing_attempt_rejects_fifo_and_oversized_receipts(self) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        receipt = self.root / f"build/supplier-submissions/{prepared.handoff_sha256}.json"
        receipt.parent.mkdir()
        variants = ["oversized"] + (["fifo"] if hasattr(os, "mkfifo") else [])
        async with Client(create_server(self.root, allow_supplier_submissions=True)) as client:
            for variant in variants:
                with self.subTest(variant=variant):
                    if variant == "fifo":
                        os.mkfifo(receipt)
                    else:
                        receipt.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
                    with (
                        patch("kicad_tooling.hwrepo.digikey_handoff._post") as post,
                        patch(
                            "kicad_tooling.hwrepo.supplier_handoff.read_model", wraps=read_model
                        ) as reader,
                    ):
                        result = await client.call_tool(
                            "submit_supplier_handoff",
                            {
                                "handoff": prepared.handoff,
                                "expected_sha256": prepared.handoff_sha256,
                            },
                        )
                        self.assertTrue(result.is_error)
                        post.assert_not_called()
                        self.assertFalse(
                            any(call.args[0] == receipt for call in reader.call_args_list)
                        )
                    receipt.unlink()

    async def test_supplier_contracts_and_tampered_projection_reject(self) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        spec = read_model(self.root / prepared.handoff, SupplierHandoffPlan)
        for record in (prepared, spec):
            model = type(record)
            self.assertEqual(model.model_validate_json(record.model_dump_json()), record)
            for mutation in (
                {"schema_version": 2},
                {"unknown": True},
                {"project_id": 3},
                {"payload_sha256": "wrong"},
                {"purchase_authorized": True},
            ):
                raw = record.model_dump(mode="json") | mutation
                with (
                    self.subTest(model=model, mutation=mutation),
                    self.assertRaises(ValidationError),
                ):
                    model.model_validate_json(json.dumps(raw))
        for invalid_url in (
            "https://example.invalid/short/abc1234",
            "http://www.digikey.com/short/abc1234",
            "https://www.digikey.com/short/abc1234?track=1",
        ):
            with self.subTest(invalid_url=invalid_url), self.assertRaises(ValidationError):
                SupplierHandoffReport.model_validate_json(
                    json.dumps(prepared.model_dump(mode="json") | {"single_use_url": invalid_url})
                )
        report_path = self.root / self.order_path
        order = read_model(report_path, PurchasingReport)
        assert order.plan is not None
        changed_line = order.plan.lines[0].model_copy(update={"quantity": 999})
        write_model(
            report_path,
            order.model_copy(
                update={"plan": order.plan.model_copy(update={"lines": (changed_line,)})}
            ),
        )
        with patch("kicad_tooling.hwrepo.digikey_handoff._post") as post:
            async with Client(create_server(self.root, allow_exports=True)) as client:
                result = await client.call_tool(
                    "prepare_supplier_handoff",
                    {
                        "project_id": "controller",
                        "view_id": "tampered",
                        "parts_report": self.order_path,
                    },
                )
            self.assertTrue(result.is_error)
            post.assert_not_called()

    async def test_supplier_submission_requires_exact_disclosure_payload_copy(self) -> None:
        self.use_order()
        prepared = await self.prepared_handoff()
        payload_copy = (self.root / prepared.handoff).with_name("payload.json")
        payload_copy.write_text("{}", encoding="utf-8")
        attempt = self.root / f"build/supplier-submissions/{prepared.handoff_sha256}.json"

        with (
            patch("kicad_tooling.hwrepo.digikey_handoff._post") as post,
            self.assertRaisesRegex(ValueError, "disclosure payload"),
        ):
            supplier_handoff.submit_supplier_handoff(
                self.root, prepared.handoff, prepared.handoff_sha256
            )
        post.assert_not_called()
        self.assertFalse(attempt.exists())
