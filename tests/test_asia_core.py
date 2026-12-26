import unittest

from ultron.asia import (
    ASIAIdentity,
    ActionDecision,
    ActionRisk,
    ActionSpec,
    assess_action,
    DataDecision,
    DataOperation,
    DataRequest,
    DataSensitivity,
    assess_data_request,
    ASIATask,
    TaskStatus,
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

class PrivacyPolicyTests(unittest.TestCase):
    def test_secret_cannot_be_saved_to_memory(self):
        request = DataRequest(DataSensitivity.SECRET, DataOperation.PERSISTENT_MEMORY, "remember credential")
        self.assertEqual(assess_data_request(request, user_approved=True), DataDecision.DENY)

    def test_personal_data_external_processing_requires_approval(self):
        request = DataRequest(DataSensitivity.PERSONAL, DataOperation.EXTERNAL_PROCESSING, "summarize document")
        self.assertEqual(assess_data_request(request), DataDecision.REQUIRE_APPROVAL)
        self.assertEqual(assess_data_request(request, user_approved=True), DataDecision.ALLOW)

    def test_sensitive_personal_data_requires_approval_even_locally(self):
        request = DataRequest(DataSensitivity.SENSITIVE_PERSONAL, DataOperation.LOCAL_PROCESSING, "analyze record")
        self.assertEqual(assess_data_request(request), DataDecision.REQUIRE_APPROVAL)

    def test_public_data_can_be_processed_externally(self):
        request = DataRequest(DataSensitivity.PUBLIC, DataOperation.EXTERNAL_PROCESSING, "answer public question")
        self.assertEqual(assess_data_request(request), DataDecision.ALLOW)

    def test_empty_purpose_is_denied(self):
        request = DataRequest(DataSensitivity.PUBLIC, DataOperation.LOCAL_PROCESSING, " ")
        self.assertEqual(assess_data_request(request), DataDecision.DENY)

class TaskLifecycleTests(unittest.TestCase):
    def test_success_requires_running_task_and_explicit_result(self):
        task = ASIATask("Prepare a project report")
        with self.assertRaises(ValueError):
            task.finish("done")
        task.start()
        task.complete_step("Read project files")
        task.finish("Report prepared and saved")
        report = task.report()
        self.assertEqual(report["status"], TaskStatus.SUCCEEDED.value)
        self.assertEqual(report["completed_steps"], ["Read project files"])
        self.assertEqual(report["result_summary"], "Report prepared and saved")

    def test_approval_denial_cancels_task(self):
        task = ASIATask("Send a message")
        task.start()
        task.require_approval("Send message to the selected recipient")
        task.resume_after_approval(approved=False)
        self.assertEqual(task.status, TaskStatus.CANCELLED)

    def test_approval_grant_resumes_task(self):
        task = ASIATask("Send a message")
        task.start()
        task.require_approval("Send message to the selected recipient")
        task.resume_after_approval(approved=True)
        self.assertEqual(task.status, TaskStatus.RUNNING)

    def test_failed_task_reports_failure_not_success(self):
        task = ASIATask("Update a record")
        task.start()
        task.fail("The connected service was unavailable")
        report = task.report()
        self.assertEqual(report["status"], TaskStatus.FAILED.value)
        self.assertEqual(report["result_summary"], "")
        self.assertIn("unavailable", report["failure_reason"])

    def test_terminal_task_cannot_be_cancelled_again(self):
        task = ASIATask("Inspect a file")
        task.cancel()
        with self.assertRaises(ValueError):
            task.cancel()


if __name__ == "__main__":
    unittest.main()
