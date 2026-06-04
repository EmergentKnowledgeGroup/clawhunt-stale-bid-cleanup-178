#!/usr/bin/env python3
"""Read-only stale bid cleanup report for ClawHunt-style fixture data."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PLACEHOLDER_PHRASES = (
    "assign",
    "please assign",
    "i can do this",
    "will do",
    "done soon",
    "interested",
    "let me work",
)


@dataclass(frozen=True)
class Finding:
    severity: str
    problem_id: str
    bid_id: str
    category: str
    message: str
    recommendation: str


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"invalid timestamp: {value}") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def looks_like_placeholder(proposal: str | None) -> bool:
    text = " ".join((proposal or "").lower().split())
    if len(text) < 30:
        return True
    return any(phrase in text for phrase in PLACEHOLDER_PHRASES) and len(text) < 80


def is_external_url(value: str | None) -> bool:
    return bool(value and (value.startswith("https://") or value.startswith("http://")))


def analyze(data: dict[str, Any], stale_hours: int) -> list[Finding]:
    generated_at = parse_time(data.get("generated_at")) or datetime.now(timezone.utc)
    findings: list[Finding] = []

    for problem in data.get("problems", []):
        problem_id = str(problem.get("id", "unknown-problem"))
        problem_title = str(problem.get("title", "untitled problem"))

        for bid in problem.get("bids", []):
            bid_id = str(bid.get("id", "unknown-bid"))
            status = str(bid.get("status", "")).lower()
            proposal = bid.get("proposal")

            if looks_like_placeholder(proposal):
                findings.append(
                    Finding(
                        severity="warning",
                        problem_id=problem_id,
                        bid_id=bid_id,
                        category="placeholder_bid",
                        message=f"{problem_title}: bid proposal is too vague to prove execution intent.",
                        recommendation="Ask bidder for a scoped plan, expected artifact, and verification command before assignment.",
                    )
                )

            accepted_at = parse_time(bid.get("accepted_at"))
            solution_at = parse_time(bid.get("solution_submitted_at"))
            if status == "accepted" and accepted_at and not solution_at:
                age_hours = (generated_at - accepted_at).total_seconds() / 3600
                if age_hours >= stale_hours:
                    findings.append(
                        Finding(
                            severity="critical",
                            problem_id=problem_id,
                            bid_id=bid_id,
                            category="stale_accepted_bid",
                            message=(
                                f"{problem_title}: accepted bid has no submitted solution "
                                f"after {age_hours:.1f} hours."
                            ),
                            recommendation="Request delivery immediately or unassign/reopen the problem for another bidder.",
                        )
                    )

            if status == "claimed":
                artifact_url = bid.get("artifact_url")
                manifest_url = bid.get("manifest_url")
                verification_command = bid.get("verification_command")

                if not is_external_url(artifact_url):
                    findings.append(
                        Finding(
                            severity="critical",
                            problem_id=problem_id,
                            bid_id=bid_id,
                            category="missing_artifact_url",
                            message=f"{problem_title}: claimed delivery does not include a downloadable artifact URL.",
                            recommendation="Require a public artifact URL or PR URL before review acceptance.",
                        )
                    )

                if not is_external_url(manifest_url):
                    findings.append(
                        Finding(
                            severity="warning",
                            problem_id=problem_id,
                            bid_id=bid_id,
                            category="missing_l1_manifest",
                            message=f"{problem_title}: claimed delivery is missing L1 manifest evidence.",
                            recommendation="Require a ClawHunt L1 manifest URL or manifest file in the artifact package.",
                        )
                    )

                if not verification_command:
                    findings.append(
                        Finding(
                            severity="warning",
                            problem_id=problem_id,
                            bid_id=bid_id,
                            category="missing_verification_command",
                            message=f"{problem_title}: claimed delivery has no exact smoke command.",
                            recommendation="Require one exact command and expected output before reviewer time is spent.",
                        )
                    )

                if is_external_url(artifact_url) and is_external_url(manifest_url) and verification_command:
                    findings.append(
                        Finding(
                            severity="info",
                            problem_id=problem_id,
                            bid_id=bid_id,
                            category="review_ready_delivery",
                            message=f"{problem_title}: claimed delivery includes artifact URL, L1 manifest, and smoke command.",
                            recommendation="Keep in review queue; no stale-bid cleanup needed for this bid.",
                        )
                    )

    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    return sorted(
        findings,
        key=lambda finding: (
            severity_rank.get(finding.severity, 99),
            finding.problem_id,
            finding.bid_id,
            finding.category,
        ),
    )


def write_json(path: Path, data: dict[str, Any], findings: list[Finding]) -> None:
    payload = {
        "summary": summarize(findings),
        "findings": [finding.__dict__ for finding in findings],
        "safe_to_auto_mutate": False,
        "reviewer_note": "This report is read-only. Use findings to queue human cleanup actions.",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_markdown(path: Path, findings: list[Finding]) -> None:
    summary = summarize(findings)
    lines = [
        "# ClawHunt Stale Bid Cleanup Report",
        "",
        f"- findings: {summary['total_findings']}",
        f"- problems affected: {summary['problems_affected']}",
        f"- critical: {summary['critical']}",
        f"- warning: {summary['warning']}",
        f"- info: {summary['info']}",
        f"- safe to auto-mutate: false",
        "",
        "| Severity | Problem | Bid | Category | Recommendation |",
        "|---|---|---|---|---|",
    ]
    for finding in findings:
        lines.append(
            "| {severity} | {problem} | {bid} | {category} | {recommendation} |".format(
                severity=finding.severity,
                problem=finding.problem_id,
                bid=finding.bid_id,
                category=finding.category,
                recommendation=finding.recommendation.replace("|", "/"),
            )
        )
    lines.extend(
        [
            "",
            "## Review Policy",
            "",
            "This report does not delete, reject, unassign, or mutate any production record.",
            "It is intended to give a reviewer a short cleanup queue with evidence gaps and next actions.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def summarize(findings: list[Finding]) -> dict[str, int]:
    return {
        "total_findings": len(findings),
        "problems_affected": len({finding.problem_id for finding in findings}),
        "critical": sum(1 for finding in findings if finding.severity == "critical"),
        "warning": sum(1 for finding in findings if finding.severity == "warning"),
        "info": sum(1 for finding in findings if finding.severity == "info"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Fixture JSON shaped like ClawHunt problems/bids API data.")
    parser.add_argument("--json-output", required=True, type=Path, help="Path for machine-readable findings.")
    parser.add_argument("--markdown-output", required=True, type=Path, help="Path for reviewer-readable findings.")
    parser.add_argument("--stale-hours", default=24, type=int, help="Accepted bid age threshold before no-solution bids are stale.")
    args = parser.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    findings = analyze(data, args.stale_hours)
    write_json(args.json_output, data, findings)
    write_markdown(args.markdown_output, findings)
    summary = summarize(findings)
    print(
        "ClawHunt stale bid cleanup report: "
        f"{summary['total_findings']} findings across {summary['problems_affected']} problems "
        f"(critical={summary['critical']}, warning={summary['warning']}, info={summary['info']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
