"""Explicit supervised-autonomy decisions for ASIA actions.

This module deliberately classifies structured action metadata, not arbitrary
natural-language requests. Tool adapters must describe the real operation and
target before asking this policy for a decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ActionRisk(str, Enum):
    READ_ONLY = "read_only"
    ROUTINE_REVERSIBLE = "routine_reversible"
    CONSEQUENTIAL = "consequential"
    DESTRUCTIVE_SECURITY = "destructive_security"


class ActionDecision(str, Enum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class ActionSpec:
    """Trusted metadata supplied by a tool adapter, not by model prose."""

    capability: str
    target: str
    risk: ActionRisk
    reversible: bool = True
    exposes_private_data: bool = False
    external_effect: bool = False
    description: str = ""


def assess_action(
    action: ActionSpec,
    *,
    granted_capabilities: frozenset[str] | set[str],
    approved: bool = False,
) -> ActionDecision:
    """Apply a conservative permission and approval policy.

    Approval does not grant a missing capability. Private-data exposure always
    requires explicit approval, even for otherwise read-only actions.
    Destructive/security-sensitive actions remain denied by this baseline;
    a future dedicated workflow may support them with stronger safeguards.
    """
    if not action.capability or action.capability not in granted_capabilities:
        return ActionDecision.DENY

    if action.risk is ActionRisk.DESTRUCTIVE_SECURITY:
        return ActionDecision.DENY

    requires_approval = (
        action.risk is ActionRisk.CONSEQUENTIAL
        or action.external_effect
        or action.exposes_private_data
        or not action.reversible
    )
    if requires_approval and not approved:
        return ActionDecision.REQUIRE_APPROVAL

    return ActionDecision.ALLOW
