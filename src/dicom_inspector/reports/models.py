"""Identifier-free report models."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class ReportFinding:
    rule_id: str
    severity: str
    message: str
    tag: str | None = None


@dataclass(frozen=True, slots=True)
class Report:
    profile_id: str
    findings: tuple[ReportFinding, ...] = ()

    @property
    def severity_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for finding in self.findings:
            counts[finding.severity] = counts.get(finding.severity, 0) + 1
        return dict(sorted(counts.items()))

    def as_dict(self) -> dict[str, object]:
        return {
            "profile_id": self.profile_id,
            "severity_counts": self.severity_counts,
            "findings": [
                asdict(item)
                for item in sorted(
                    self.findings, key=lambda x: (x.rule_id, x.severity, x.tag or "")
                )
            ],
        }
