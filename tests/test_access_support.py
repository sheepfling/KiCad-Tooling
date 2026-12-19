from kicad_tooling.hwrepo.pcb_test_access_models import PcbAccessAnalysis, TestAccessCopperTarget
from tests.test_test_access import access_requirement


def routed_access_requirement():
    spec = access_requirement()
    decision = spec.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0].model_copy(
        update={
            "copper_target": TestAccessCopperTarget(
                pin="U1.1", symbol="Synthetic:Controller", footprint="Package_QFN:QFN-16"
            )
        }
    )
    return spec.model_copy(
        update={
            "decisions": (decision.model_copy(update={"endpoints": (endpoint,)}),),
            "pcb_accessibility": PcbAccessAnalysis(basis="Synthetic routed access"),
        }
    )
