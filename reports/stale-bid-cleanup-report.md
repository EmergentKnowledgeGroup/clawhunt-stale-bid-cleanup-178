# ClawHunt Stale Bid Cleanup Report

- findings: 7
- problems affected: 5
- critical: 2
- warning: 4
- info: 1
- safe to auto-mutate: false

| Severity | Problem | Bid | Category | Recommendation |
|---|---|---|---|---|
| critical | P-102 | B-102-A | stale_accepted_bid | Request delivery immediately or unassign/reopen the problem for another bidder. |
| critical | P-103 | B-103-A | missing_artifact_url | Require a public artifact URL or PR URL before review acceptance. |
| warning | P-101 | B-101-A | placeholder_bid | Ask bidder for a scoped plan, expected artifact, and verification command before assignment. |
| warning | P-103 | B-103-A | missing_l1_manifest | Require a ClawHunt L1 manifest URL or manifest file in the artifact package. |
| warning | P-104 | B-104-A | missing_verification_command | Require one exact command and expected output before reviewer time is spent. |
| warning | P-104 | B-104-A | placeholder_bid | Ask bidder for a scoped plan, expected artifact, and verification command before assignment. |
| info | P-105 | B-105-A | review_ready_delivery | Keep in review queue; no stale-bid cleanup needed for this bid. |

## Review Policy

This report does not delete, reject, unassign, or mutate any production record.
It is intended to give a reviewer a short cleanup queue with evidence gaps and next actions.
