"""Headless validation engine with deterministic ordering and rule isolation."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path

from pydicom.dataset import Dataset

from ..core.errors import ConfigurationError, ValidationError
from ..core.loader import load_dicom_file
from .models import (
    Finding,
    RequirementType,
    RuleDefinition,
    Severity,
    ValidationContext,
    ValidationReport,
)
from .registry import (
    DEFAULT_REGISTRY,
    RuleRegistry,
    auto_profile_id,
)

__all__ = [
    "validate_dataset",
    "validate_file",
    "VALIDATION_DISCLAIMER",
]

logger = logging.getLogger("dicom_inspector.validation")

VALIDATION_DISCLAIMER = (
    "No findings means only that the selected implemented checks found nothing; "
    "it is not a compliance certificate or a clinical verdict."
)


def _internal_finding(
    ctx: ValidationContext, rule: RuleDefinition, exception_type: str
) -> Finding:
    return Finding(
        rule_id=rule.rule_id,
        title=rule.title,
        severity=Severity.ERROR,
        requirement=RequirementType.INTERNAL,
        message=(
            f"Validation rule could not be evaluated due to an internal error "
            f"({exception_type}); its result is incomplete."
        ),
        correction=(
            "Do not treat this rule as passed. Report the problem with the rule ID "
            "and a synthetic reproducer."
        ),
        references=rule.references,
    )


def _select_rule_ids(
    registry: RuleRegistry,
    profile_id: str,
    enabled_rules: Iterable[str] | None,
    disabled_rules: Iterable[str],
) -> tuple[list[str], list[str]]:
    profile = registry.get_profile(profile_id)
    applicable = list(profile.rule_ids)
    known_profile_rules = set(applicable)

    if enabled_rules is not None:
        requested = list(dict.fromkeys(enabled_rules))
        for rule_id in requested:
            if rule_id not in registry.rule_ids:
                raise ConfigurationError(
                    f"unknown enabled validation rule: {rule_id}",
                    public_message="An enabled validation rule does not exist.",
                )
            if rule_id not in known_profile_rules:
                raise ConfigurationError(
                    f"rule {rule_id} is not part of profile {profile_id}",
                    public_message="An enabled validation rule is not in the selected profile.",  # noqa: E501
                )
        selected = [rule_id for rule_id in applicable if rule_id in set(requested)]
    else:
        selected = applicable

    disabled = list(dict.fromkeys(disabled_rules))
    for rule_id in disabled:
        if rule_id not in registry.rule_ids:
            raise ConfigurationError(
                f"unknown disabled validation rule: {rule_id}",
                public_message="A disabled validation rule does not exist.",
            )
    selected = [rule_id for rule_id in selected if rule_id not in set(disabled)]
    return selected, [rule_id for rule_id in applicable if rule_id in set(disabled)]


def validate_dataset(
    dataset: Dataset,
    *,
    profile: str | None = None,
    enabled_rules: Iterable[str] | None = None,
    disabled_rules: Iterable[str] = (),
    registry: RuleRegistry = DEFAULT_REGISTRY,
) -> ValidationReport:
    """Validate an in-memory Part 10 dataset against a selected profile.

    ``profile=None`` auto-selects the plain CT/MR/Secondary Capture profile by
    SOP Class UID and falls back to the base profile for unsupported ones. An
    explicit profile ID (``ct``, ``mr``, ``sc``, ``base``) selects that bundle.
    Passing invalid rule/profile IDs raises :class:`ConfigurationError`.
    """
    if profile is None or profile == "auto":
        matched = auto_profile_id(registry, dataset)
        profile_id = matched if matched is not None else "base"
    else:
        profile_id = profile
    registry.get_profile(profile_id)  # validate before running any rule
    rule_ids, disabled = _select_rule_ids(
        registry, profile_id, enabled_rules, disabled_rules
    )
    ctx = ValidationContext(dataset=dataset, profile_id=profile_id)
    findings: list[Finding] = []
    evaluated: list[str] = []
    for rule_id in rule_ids:
        registered = registry.get_rule(rule_id)
        rule = registered.definition
        evaluated.append(rule_id)
        try:
            produced = list(registered.check(ctx, rule))
            for item in produced:
                if not isinstance(item, Finding):
                    raise TypeError("rule returned a non-Finding object")
                if item.rule_id != rule_id:
                    raise ValueError("rule returned a Finding with another rule ID")
            findings.extend(produced)
        except Exception as exc:  # noqa: BLE001 - isolation is the engine contract
            logger.warning(
                "validation rule %s failed internally: %s",
                rule_id,
                type(exc).__name__,
            )
            findings.append(_internal_finding(ctx, rule, type(exc).__name__))
    findings.sort(
        key=lambda finding: (finding.rule_id, finding.tag or "", finding.message)
    )
    return ValidationReport(
        profile_id=profile_id,
        findings=tuple(findings),
        evaluated_rule_ids=tuple(evaluated),
        disabled_rule_ids=tuple(disabled),
    )


def validate_file(
    path: Path | str,
    *,
    profile: str | None = None,
    enabled_rules: Iterable[str] | None = None,
    disabled_rules: Iterable[str] = (),
    registry: RuleRegistry = DEFAULT_REGISTRY,
) -> ValidationReport:
    """Load one Part 10 file and validate it; raise ValidationError if unreadable."""
    loaded = load_dicom_file(path)
    if loaded.dataset is None or not loaded.is_valid:
        status = loaded.status.value
        raise ValidationError(
            f"cannot validate file with loader status {status}",
            public_message=(
                "The file could not be validated because it was not loaded as a "
                f"valid DICOM Part 10 data set (status: {status})."
            ),
        )
    return validate_dataset(
        loaded.dataset,
        profile=profile,
        enabled_rules=enabled_rules,
        disabled_rules=disabled_rules,
        registry=registry,
    )
