"""Standards-traceable DICOM validation.

The engine never declares a file "compliant": it reports only findings from
the explicitly selected implemented rules, with standard provenance and
suggested corrections.
"""

from __future__ import annotations

from .engine import VALIDATION_DISCLAIMER, validate_dataset, validate_file
from .models import (
    Finding,
    Profile,
    RequirementType,
    RuleDefinition,
    Severity,
    ValidationReport,
)
from .registry import DEFAULT_REGISTRY, RuleRegistry, auto_profile_id
from .standards import ACCESS_DATE, EDITION, StandardReference

__all__ = [
    "ACCESS_DATE",
    "DEFAULT_REGISTRY",
    "EDITION",
    "Finding",
    "Profile",
    "RequirementType",
    "RuleDefinition",
    "RuleRegistry",
    "Severity",
    "StandardReference",
    "VALIDATION_DISCLAIMER",
    "ValidationReport",
    "auto_profile_id",
    "validate_dataset",
    "validate_file",
]
