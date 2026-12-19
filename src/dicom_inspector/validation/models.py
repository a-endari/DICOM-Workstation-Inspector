"""Immutable models for the standards-traceable validation layer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from pydicom.dataset import Dataset

from .standards import StandardReference

__all__ = [
    "Finding",
    "Profile",
    "RequirementType",
    "RuleDefinition",
    "Severity",
    "ValidationContext",
    "ValidationReport",
]


class Severity(StrEnum):
    """Finding severity. Validation never issues a blanket compliance verdict."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class RequirementType(StrEnum):
    """DICOM attribute requirement type being checked."""

    TYPE_1 = "type_1"
    TYPE_2 = "type_2"
    TYPE_3 = "type_3"
    TYPE_1C = "type_1c"
    TYPE_2C = "type_2c"
    ENCODING = "encoding"
    CONSISTENCY = "consistency"
    VALUE = "value"
    INTERNAL = "internal"


@dataclass(frozen=True, slots=True)
class RuleDefinition:
    """Stable metadata and provenance for one validation rule."""

    rule_id: str
    title: str
    description: str
    requirement: RequirementType
    references: tuple[StandardReference, ...]
    severity: Severity = Severity.ERROR
    correction: str | None = None


@dataclass(frozen=True, slots=True)
class Finding:
    """One actionable finding. Attribute values, especially identifiers, are never copied."""  # noqa: E501

    rule_id: str
    title: str
    severity: Severity
    requirement: RequirementType
    message: str
    correction: str | None
    references: tuple[StandardReference, ...]
    tag: str | None = None


@dataclass(frozen=True, slots=True)
class Profile:
    """A named, configurable set of rules with its SOP Class scope."""

    profile_id: str
    title: str
    description: str
    rule_ids: tuple[str, ...]
    sop_class_uids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Deterministic findings from one validation run.

    A report with no findings only means the selected implemented checks found
    nothing. It is explicitly not a compliance certificate or clinical verdict.
    """

    profile_id: str
    findings: tuple[Finding, ...]
    evaluated_rule_ids: tuple[str, ...]
    disabled_rule_ids: tuple[str, ...] = ()

    @property
    def severity_counts(self) -> Mapping[Severity, int]:
        """Counts for all three severities, including zero-valued entries."""
        counts = dict.fromkeys(Severity, 0)
        for finding in self.findings:
            counts[finding.severity] += 1
        return counts

    @property
    def has_errors(self) -> bool:
        """Whether at least one error-severity finding (including internal) exists."""
        return any(f.severity is Severity.ERROR for f in self.findings)

    @property
    def internal_error_rule_ids(self) -> tuple[str, ...]:
        """Rules whose check raised: their result is incomplete, not passed."""
        return tuple(
            dict.fromkeys(
                f.rule_id
                for f in self.findings
                if f.requirement is RequirementType.INTERNAL
            )
        )


@dataclass(frozen=True, slots=True)
class ValidationContext:
    """Read-only view of the dataset being checked plus safe finding construction."""

    dataset: Dataset
    profile_id: str

    def issue(
        self,
        rule: RuleDefinition,
        message: str,
        *,
        tag: int | None = None,
        correction: str | None = None,
    ) -> Finding:
        """Create a finding carrying this rule's severity and provenance."""
        tag_text = f"({tag >> 16:04X},{tag & 0xFFFF:04X})" if tag is not None else None
        return Finding(
            rule_id=rule.rule_id,
            title=rule.title,
            severity=rule.severity,
            requirement=rule.requirement,
            message=message,
            correction=rule.correction if correction is None else correction,
            references=rule.references,
            tag=tag_text,
        )
