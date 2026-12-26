"""Privacy-aware data handling rules for ASIA memory and model routing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DataSensitivity(str, Enum):
    PUBLIC = "public"
    PERSONAL = "personal"
    SENSITIVE_PERSONAL = "sensitive_personal"
    SECRET = "secret"


class DataOperation(str, Enum):
    LOCAL_PROCESSING = "local_processing"
    EXTERNAL_PROCESSING = "external_processing"
    PERSISTENT_MEMORY = "persistent_memory"
    EXTERNAL_SHARING = "external_sharing"


class DataDecision(str, Enum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class DataRequest:
    sensitivity: DataSensitivity
    operation: DataOperation
    purpose: str


def assess_data_request(
    request: DataRequest,
    *,
    user_approved: bool = False,
) -> DataDecision:
    """Return a conservative privacy decision for a declared data operation.

    Secrets are never persisted as assistant memory or sent/shared externally.
    Sensitive personal data requires explicit user approval for every operation.
    Personal data requires approval before external processing or sharing.
    """
    if not request.purpose.strip():
        return DataDecision.DENY

    if request.sensitivity is DataSensitivity.SECRET:
        if request.operation in {
            DataOperation.PERSISTENT_MEMORY,
            DataOperation.EXTERNAL_PROCESSING,
            DataOperation.EXTERNAL_SHARING,
        }:
            return DataDecision.DENY
        return DataDecision.ALLOW

    if request.sensitivity is DataSensitivity.SENSITIVE_PERSONAL:
        return DataDecision.ALLOW if user_approved else DataDecision.REQUIRE_APPROVAL

    if (
        request.sensitivity is DataSensitivity.PERSONAL
        and request.operation in {
            DataOperation.EXTERNAL_PROCESSING,
            DataOperation.EXTERNAL_SHARING,
        }
    ):
        return DataDecision.ALLOW if user_approved else DataDecision.REQUIRE_APPROVAL

    return DataDecision.ALLOW
