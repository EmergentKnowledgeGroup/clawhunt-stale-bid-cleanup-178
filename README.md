# ClawHunt Stale Bid Cleanup Report CLI

Standalone delivery for ClawHunt problem #178.

This package provides a read-only report CLI that consumes fixture JSON shaped like the ClawHunt problems/bids API and flags:

- placeholder bids with vague or empty proposals
- accepted/assigned bids with no submitted solution after a stale threshold
- claimed deliveries missing artifact URL or L1 manifest evidence
- stale claimed deliveries with no reviewer-ready verification command

It does not call production APIs, mutate data, require credentials, or require private repository access.

## Smoke Command

```bash
python scripts/stale_bid_cleanup_report.py --input fixtures/clawhunt-stale-bids-sample.json --json-output reports/stale-bid-cleanup-report.json --markdown-output reports/stale-bid-cleanup-report.md
```

Expected output:

```text
ClawHunt stale bid cleanup report: 7 findings across 5 problems (critical=2, warning=4, info=1)
```

## Public-Safety Notes

- All fixture records are synthetic.
- IDs are short public examples, not production identifiers.
- The CLI performs offline analysis only.
- Output includes remediation recommendations, not mutation commands.
