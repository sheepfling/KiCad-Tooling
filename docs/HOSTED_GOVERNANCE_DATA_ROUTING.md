# Hosted governance data routing

The `governance-audit` CLI compares captured local policy with read-only
GitHub observations. It does not mutate GitHub, prove user permissions, or
authorize a build, team approval, or hardware approval.

## Captured inputs

| Input                      | Owner and typed value                                                                                               | Identity retained                                                                                                                                                                 |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Team policy                | `governance_records.read_governance_team_policy`; `GovernanceTeamPolicyDocument`                                    | Exact repository path and SHA-256 of the stable bytes parsed as `TeamPolicy`                                                                                                      |
| Optional governance record | `governance_records.read_governance_record_document`; `GovernanceRecordDocument`                                    | Exact repository path and SHA-256 of the stable bytes parsed as `GovernanceRecord`                                                                                                |
| GitHub responses           | `hosted_governance._gh` plus `_ApiObservationCollector`; `JsonValue` is validated into API models before evaluation | Ordered endpoint, local UTC interval, and SHA-256 of canonical JSON for each received payload; failed reads retain endpoint, failure digest, and HTTP status when `gh` exposes it |

The report keeps local authored inputs in `authored_sources` and remote reads
in `api_capture`. These are distinct authorities: the first defines the local
review threshold; the second supplies live hosted settings. No raw GitHub
response body, token, or CODEOWNERS contents are copied into the report.
Payload hashes identify canonicalized decoded JSON values, not the original
HTTP wire bytes.

## Observation interval and partial results

Each `HostedApiObservation` is recorded in invocation order. Its interval
covers the local `gh` process call. `HostedApiCapture` records the first start
and last completion and declares `SEQUENTIAL_NON_ATOMIC`: branch settings,
repository metadata, CODEOWNERS contents, and GitHub's CODEOWNERS validation
may change between requests. The report is not an atomic GitHub snapshot.

An unavailable request remains in the capture even when another endpoint
returns useful evidence. Its associated check keeps the existing status
semantics: unavailable or malformed evidence is `UNKNOWN` unless the code can
prove a separate `NEEDS_SETUP` result. A received but malformed payload has a
payload digest and its model-validation failure remains `UNKNOWN`. Verified
absence is interpreted only where the endpoint's access semantics permit it;
for example, branch-protection 404 is not treated as proof of no protection.
The overall status does not replace the per-check states.

Report schema 2 carries these captures. Schema 1 remains readable with no
capture fields. `HostedGovernanceReport` stays the CLI's typed result; CLI
options and the CLI-only surface classification are unchanged. The audit is a
point-in-time comparison against the exact local policy hashes in the report,
not a promise that those files or the live GitHub settings remain unchanged
after their observations.
