import unittest

from ultron.asia import (
    ASIAIdentity,
    ActionDecision,
    ActionRisk,
    ActionSpec,
    assess_action,
)


class IdentityTests(unittest.TestCase):
    def test_identity_is_stable_and_contains_operating_principles(self):
        identity = ASIAIdentity()
        brief = identity.system_brief()
        self.assertIn("ASIA", brief)
        self.assertIn("Supervised autonomy", brief)
        self.assertIn("Truthfulness", brief)

    def test_identity_is_immutable(self):
        identity = ASIAIdentity()
        with self.assertRaises((AttributeError, TypeError)):
            identity.name = "Other"


class SupervisedAutonomyTests(unittest.TestCase):
    def test_missing_capability_is_denied_even_after_approval(self):
        action = ActionSpec("file:write", "workspace/report.txt", ActionRisk.ROUTINE_REVERSIBLE)
        self.assertEqual(
            assess_action(action, granted_capabilities=set(), approved=True),
            ActionDecision.DENY,
        )

    def test_read_only_action_with_grant_is_allowed(self):
        action = ActionSpec("file:read", "workspace/readme.md", ActionRisk.READ_ONLY)
        self.assertEqual(
            assess_action(action, granted_capabilities={"file:read"}),
            ActionDecision.ALLOW,
        )

    def test_consequential_action_requires_approval(self):
        action = ActionSpec(
            "channel:send",
            "contact:customer",
            ActionRisk.CONSEQUENTIAL,
            external_effect=True,
        )
        grants = {"channel:send"}
        self.assertEqual(assess_action(action, granted_capabilities=grants), ActionDecision.REQUIRE_APPROVAL)
        self.assertEqual(assess_action(action, granted_capabilities=grants, approved=True), ActionDecision.ALLOW)

    def test_private_data_exposure_requires_approval(self):
        action = ActionSpec(
            "network:fetch",
            "external-provider",
            ActionRisk.READ_ONLY,
            exposes_private_data=True,
        )
        grants = {"network:fetch"}
        self.assertEqual(assess_action(action, granted_capabilities=grants), ActionDecision.REQUIRE_APPROVAL)
        self.assertEqual(assess_action(action, granted_capabilities=grants, approved=True), ActionDecision.ALLOW)

    def test_destructive_security_action_is_denied_by_baseline(self):
        action = ActionSpec(
            "system:admin",
            "security-settings",
            ActionRisk.DESTRUCTIVE_SECURITY,
            reversible=False,
        )
        self.assertEqual(
            assess_action(action, granted_capabilities={"system:admin"}, approved=True),
            ActionDecision.DENY,
        )

    def test_irreversible_routine_action_requires_approval(self):
        action = ActionSpec(
            "file:write",
            "workspace/final-output.txt",
            ActionRisk.ROUTINE_REVERSIBLE,
            reversible=False,
        )
        self.assertEqual(
            assess_action(action, granted_capabilities={"file:write"}),
            ActionDecision.REQUIRE_APPROVAL,
        )


if __name__ == "__main__":
    unittest.main()
