"""Keep explicit PCB return pad maps aligned with schematic pin requirements."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
]


def _return_paths(*, mapped: bool | tuple[bool, bool] = True) -> PcbReturnPathsAnalysis:
    mapping_states = (mapped, mapped) if isinstance(mapped, bool) else mapped
    endpoints = tuple(
        PcbReturnEndpointRequirement(
            pad=f"{reference}.9",
            schematic_pin=f"{reference}.7" if has_mapping else None,
            net="PWM_RETURN",
            footprint="Synthetic:DB9",
        )
        for reference, has_mapping in zip(("J1", "J2"), mapping_states, strict=True)
    )
    return PcbReturnPathsAnalysis(
        basis="Synthetic reviewed PCB return coverage.",
        domains=(
            PcbReturnDomainRequirement(
                id="db9-return",
                basis="Synthetic connector return requirement.",
                topology="direct",
                endpoints=endpoints,
            ),
        ),
    )


def _pin_rules(*rules: PinRelationshipRule) -> PinConnectivityAnalysis:
    return pin_connectivity_requirement(*rules)


def test_pcb_return_map_cannot_contradict_schematic_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(
                ("PWM_RETURN_1", ("J1.7",)),
                ("PWM_RETURN_2", ("J2.7",)),
            ),
            _pin_rules(pin_relationship_rule("unrelated", "unconnected", ("J9.1",))),
            pcb_return_paths=_return_paths(),
        )

    assert "Exact pin/net and grounding requirements conflict" in str(error.value)
    assert "PCB return domain 'db9-return' endpoint 'J1.9'" in str(error.value)


def test_matching_return_mapping_allows_distinct_pad_and_symbol_pin_numbers() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("PWM_RETURN", ("J1.7", "J2.7"))),
        _pin_rules(
            pin_relationship_rule(
                "common-db9-returns",
                "common_net",
                ("J1.7", "J2.7"),
                net="PWM_RETURN",
            )
        ),
        pcb_return_paths=_return_paths(),
    )

    assert contract.pcb_return_paths == _return_paths()


def test_pcb_return_map_cannot_contradict_pin_relationship_net() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("J1.7", "J2.7"))),
            _pin_rules(
                pin_relationship_rule(
                    "wrong-return-net",
                    "common_net",
                    ("J1.7", "J2.7"),
                    net="OTHER_RETURN",
                )
            ),
            pcb_return_paths=_return_paths(),
        )

    assert "Exact pin/net and pin-connectivity requirements conflict" in str(error.value)
    assert "wrong-return-net" in str(error.value)


def test_missing_optional_pin_map_does_not_infer_schematic_connectivity() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("PWM_RETURN_1", ("J1.7",)),
            ("PWM_RETURN_2", ("J2.7",)),
        ),
        _pin_rules(pin_relationship_rule("unrelated", "unconnected", ("J9.1",))),
        pcb_return_paths=_return_paths(mapped=False),
    )

    assert isinstance(contract.pcb_return_paths, PcbReturnPathsAnalysis)


def test_partially_mapped_return_domain_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must cover all endpoints or none"):
        _return_paths(mapped=(True, False))


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="Synthetic PCB return map remains under review."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic board has no reviewed PCB return map.",
        ),
    ),
)
def test_pending_or_not_applicable_return_maps_add_no_pin_assignments(
    state: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("PWM_RETURN_1", ("J1.7",)),
            ("PWM_RETURN_2", ("J2.7",)),
        ),
        _pin_rules(pin_relationship_rule("unrelated", "unconnected", ("J9.1",))),
        pcb_return_paths=state,
    )

    assert contract.pcb_return_paths is state


@pytest.mark.parametrize("schematic_pin", ("J1", "J2.7", "J1.7.extra"))
def test_schematic_pin_map_requires_one_pin_on_the_same_reference(
    schematic_pin: str,
) -> None:
    with pytest.raises(ValidationError, match="PCB return schematic"):
        PcbReturnEndpointRequirement(
            pad="J1.9",
            schematic_pin=schematic_pin,
            net="PWM_RETURN",
            footprint="Synthetic:DB9",
        )
