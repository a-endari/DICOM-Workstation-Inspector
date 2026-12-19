"""Rule registry, built-in profiles, and deterministic profile selection."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ..core.errors import ConfigurationError
from .models import Finding, Profile, RuleDefinition, ValidationContext
from .rules_base import BASE_RULES
from .rules_profiles import (
    COMMON_RULES,
    CT_PROFILE_RULES,
    CT_RULES,
    CT_UID,
    MR_PROFILE_RULES,
    MR_RULES,
    MR_UID,
    SC_PROFILE_RULES,
    SC_RULES,
    SC_UID,
)

__all__ = [
    "DEFAULT_REGISTRY",
    "RuleRegistry",
    "auto_profile_id",
]

RuleCheck = Callable[[ValidationContext, RuleDefinition], Iterable[Finding]]


@dataclass(frozen=True, slots=True)
class RegisteredRule:
    """Internal registry entry pairing metadata with its check."""

    definition: RuleDefinition
    check: RuleCheck


class RuleRegistry:
    """An explicit rule/profile registry. Use a fresh instance for custom rules."""

    def __init__(self) -> None:
        self._rules: dict[str, RegisteredRule] = {}
        self._profiles: dict[str, Profile] = {}

    def register_rule(self, definition: RuleDefinition, check: RuleCheck) -> None:
        if definition.rule_id in self._rules:
            raise ConfigurationError(
                f"duplicate validation rule id: {definition.rule_id}",
                public_message="A validation rule was registered more than once.",
            )
        if not definition.references:
            raise ConfigurationError(
                f"validation rule {definition.rule_id} has no standard reference",
                public_message="A validation rule is missing its standard reference.",
            )
        self._rules[definition.rule_id] = RegisteredRule(definition, check)

    def register_profile(self, profile: Profile) -> None:
        if profile.profile_id in self._profiles:
            raise ConfigurationError(
                f"duplicate validation profile id: {profile.profile_id}",
                public_message="A validation profile was registered more than once.",
            )
        unknown = [rid for rid in profile.rule_ids if rid not in self._rules]
        if unknown:
            raise ConfigurationError(
                f"profile {profile.profile_id} references unknown rules: {unknown}",
                public_message="A validation profile references unknown rules.",
            )
        self._profiles[profile.profile_id] = profile

    @property
    def rule_ids(self) -> tuple[str, ...]:
        return tuple(self._rules)

    @property
    def profiles(self) -> tuple[Profile, ...]:
        return tuple(self._profiles.values())

    def get_rule(self, rule_id: str) -> RegisteredRule:
        try:
            return self._rules[rule_id]
        except KeyError:
            raise ConfigurationError(
                f"unknown validation rule id: {rule_id}",
                public_message="The requested validation rule does not exist.",
            ) from None

    def get_profile(self, profile_id: str) -> Profile:
        try:
            return self._profiles[profile_id]
        except KeyError:
            raise ConfigurationError(
                f"unknown validation profile id: {profile_id}",
                public_message="The requested validation profile does not exist.",
            ) from None

    def profile_for_sop_class(self, sop_class_uid: str | None) -> str | None:
        if not sop_class_uid:
            return None
        for profile in self._profiles.values():
            if sop_class_uid in profile.sop_class_uids:
                return profile.profile_id
        return None


def auto_profile_id(registry: RuleRegistry, dataset: object) -> str | None:
    """Return the IOD profile matching SOP Class UID, or None if unsupported."""
    getter = getattr(dataset, "get", None)
    if getter is None:
        return None
    value = getter("SOPClassUID")
    if value is None:
        return None
    return registry.profile_for_sop_class(str(value).strip())


def _build_default_registry() -> RuleRegistry:
    registry = RuleRegistry()
    for definition, check in BASE_RULES:
        registry.register_rule(definition, check)
    for rule_pair in (*COMMON_RULES, *CT_RULES, *MR_RULES, *SC_RULES):
        registry.register_rule(*rule_pair)

    base_ids = tuple(rule.rule_id for rule, _ in BASE_RULES)
    base_profile = Profile(
        profile_id="base",
        title="Part 10 base checks",
        description=(
            "Profile-independent File Meta, value encoding and pixel-consistency checks only. "  # noqa: E501
            "No IOD completeness is claimed."
        ),
        rule_ids=base_ids,
    )
    registry.register_profile(base_profile)
    registry.register_profile(
        Profile(
            profile_id="ct",
            title="CT Image Storage",
            description=(
                "Base checks plus the implemented mandatory/conditional plain CT Image IOD rules. "  # noqa: E501
                "Does not cover enhanced CT or optional/conditional modules that need deeper context."  # noqa: E501
            ),
            rule_ids=base_ids + tuple(rule.rule_id for rule in CT_PROFILE_RULES),
            sop_class_uids=(CT_UID,),
        )
    )
    registry.register_profile(
        Profile(
            profile_id="mr",
            title="MR Image Storage",
            description=(
                "Base checks plus the implemented mandatory/conditional plain MR Image IOD rules. "  # noqa: E501
                "Does not cover enhanced MR or optional/conditional modules that need deeper context."  # noqa: E501
            ),
            rule_ids=base_ids + tuple(rule.rule_id for rule in MR_PROFILE_RULES),
            sop_class_uids=(MR_UID,),
        )
    )
    registry.register_profile(
        Profile(
            profile_id="sc",
            title="Secondary Capture Image Storage",
            description=(
                "Base checks plus the implemented mandatory/conditional plain Secondary Capture Image IOD rules."  # noqa: E501
            ),
            rule_ids=base_ids + tuple(rule.rule_id for rule in SC_PROFILE_RULES),
            sop_class_uids=(SC_UID,),
        )
    )
    return registry


DEFAULT_REGISTRY = _build_default_registry()
