import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from asia_bridge.bridge import BridgeError, MAX_TASK_CHARS, Task


class TaskTests(unittest.TestCase):
    def test_task_view_has_safe_status_fields(self):
        task = Task("abc123", "inspect only")
        view = task.view()
        self.assertEqual(view["id"], "abc123")
        self.assertEqual(view["status"], "queued")
        self.assertEqual(view["events"], [])

    def test_task_event_is_recorded(self):
        task = Task("abc123", "inspect only")
        task.add({"type": "progress", "message": "started"})
        self.assertEqual(task.view()["events"][0]["type"], "progress")


class WorkspacePolicyTests(unittest.TestCase):
    def test_missing_token_is_denied(self):
        with patch.dict(os.environ, {"ASIA_BRIDGE_TOKEN": "", "ASIA_WORKSPACE": ""}, clear=False):
            from asia_bridge import bridge
            with self.assertRaises(BridgeError):
                bridge.Bridge()

    def test_branch_must_be_asia_dev(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(["git", "init", "-b", "main", directory], check=True, capture_output=True)
            with patch.dict(os.environ, {
                "ASIA_BRIDGE_TOKEN": "x" * 48,
                "ASIA_WORKSPACE": directory,
            }, clear=False):
                from asia_bridge import bridge
                with self.assertRaisesRegex(BridgeError, "asia-dev"):
                    bridge.Bridge()


if __name__ == "__main__":
    unittest.main()
