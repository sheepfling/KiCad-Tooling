"""Catalog references for mapped connector supply-domain gates."""

from types import MappingProxyType

CONNECTOR_SUPPLY_DOMAIN_GATE_REFS = MappingProxyType(
    {
        "connector.mapped_supply_domains_share_net": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_supply_domain_net_sharing.test_distinct_mapped_supply_domains_on_one_net_prompt_review",
                    "tests.test_ci_hosted_connector_returns.test_mapped_supply_domains_shared_net_fault",
                    "tests.test_verify_connector_mapped_supply_domains.test_shared_distinct_supply_domains_reach_project_gates",
                    "tests.test_verify_connector_mapped_supply_domains.test_project_policy_controls_mapped_supply_domain_review",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_supply_domain_net_sharing.test_intentional_same_domain_and_distinct_net_controls_are_quiet",
                    "tests.test_connector_supply_domain_net_sharing.test_stale_or_missing_source_matched_maps_do_not_prompt",
                    "tests.test_ci_hosted_connector_returns.test_mapped_supply_domains_shared_net_valid_controls",
                    "tests.test_verify_connector_mapped_supply_domains.test_valid_supply_domain_controls_are_quiet",
                ),
            }
        )
    }
)
