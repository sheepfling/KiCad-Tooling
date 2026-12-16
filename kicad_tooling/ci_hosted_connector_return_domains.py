"""Verify distinct return-domain sharing on native connector fixtures."""

import json

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext
from .hwrepo.connector_coverage import evaluate as connector_coverage
from .hwrepo.connector_coverage_models import ConnectorInterfaceReview, ConnectorInventoryReview
from .hwrepo.connector_mapped_return_domains_shared import shared_return_domain_candidates
from .hwrepo.evidence import digest
from .hwrepo.interface_catalog_models import InterfacePin, InterfaceRecord


def verify_return_domain_sharing(ctx: ConnectorReturnFixtureContext) -> None:
    for label, distinct, expected in (
        ("fault", True, 1),
        ("same-domain", False, 0),
        ("separate", True, 0),
    ):
        case = "mapped-supply-fault"
        returns = (
            {"usb": "1", "serial": "9"} if label == "separate" else {"usb": "4", "serial": "7"}
        )
        interfaces: dict[str, InterfaceRecord] = {}
        for name, numbers, domain in (
            ("usb", ("4", "1"), "signal-return"),
            ("serial", ("7", "9"), "chassis-return" if distinct else "signal-return"),
        ):
            interfaces[name] = InterfaceRecord(
                id=name,
                revision="synthetic-1",
                pins=tuple(
                    InterfacePin(
                        number=n,
                        signal=f"RETURN_{n}",
                        role="return" if n == returns[name] else "signal",
                        direction="passive",
                        voltage_domain=domain if n == returns[name] else f"{name}-signal",
                        mating=f"RETURN_{n}",
                        orientation="straight",
                        mechanical_clearance="synthetic",
                    )
                    for n in numbers
                ),
            )
        interfaces["shield"] = InterfaceRecord(
            id="shield",
            revision="synthetic-1",
            pins=(
                InterfacePin(
                    number="1",
                    signal="SHIELD",
                    role="shield",
                    direction="passive",
                    voltage_domain="chassis",
                    mating="SHIELD",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                ),
            ),
        )
        path = ctx.scratch / f"return-domains-{label}.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "1",
                    "interfaces": [v.model_dump(mode="json") for v in interfaces.values()],
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        reviews = tuple(
            ConnectorInterfaceReview(
                reference=ref,
                disposition="interface",
                basis="Synthetic return map",
                interface_id=name,
                pin_map={n: n for n in numbers},
            )
            for ref, name, numbers in (("J1", "usb", ("4", "1")), ("J2", "serial", ("7", "9")))
        ) + (
            ConnectorInterfaceReview(
                reference="J3",
                disposition="interface",
                basis="Synthetic shield map",
                interface_id="shield",
                pin_map={"1": "1"},
            ),
        )
        observed = ctx.observed_contracts[case, "first"]
        coverage = connector_coverage(
            observed,
            tuple(interfaces),
            reviews,
            interfaces=interfaces,
            interface_catalog_path=path.relative_to(ctx.root).as_posix(),
            interface_catalog_sha256=digest(path),
            inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
        )
        findings = shared_return_domain_candidates(observed, coverage)
        if coverage.status != "COMPLETE" or len(findings) != expected:
            raise ValueError("Native return-domain sharing result differs")
        ctx.log.event(
            f"connector-return-fixture/return-domain-sharing-{label}",
            "PASS",
            project=ctx.project,
            kicad_version=ctx.config.kicad_version,
            image=ctx.pinned,
            netlist_sha256=ctx.netlist_hashes[case, "first"],
            catalog_sha256=digest(path),
            findings=str(len(findings)),
        )
