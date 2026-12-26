"""Local-only ASIA bridge for Codex App Server (JSONL over stdio).

Security defaults: loopback HTTP only, bearer-token auth, one allowlisted workspace,
strict asia-dev branch, no shell=True, and fail-closed handling of server requests.
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import subprocess
import threading
import time
import uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


HOST = "127.0.0.1"
PORT = int(os.environ.get("ASIA_BRIDGE_PORT", "8765"))
TOKEN = os.environ.get("ASIA_BRIDGE_TOKEN", "")
WORKSPACE = Path(os.environ.get("ASIA_WORKSPACE", "")).expanduser().resolve()
CODEX_BIN = os.environ.get("CODEX_BIN", "codex")
ALLOWED_BRANCH = "asia-dev"
MAX_BODY = 64 * 1024
MAX_TASK_CHARS = 12_000
TASK_TIMEOUT = int(os.environ.get("ASIA_TASK_TIMEOUT", "1800"))


class BridgeError(RuntimeError):
    pass


class CodexProcess:
    """One App Server process with JSONL request/response correlation."""

    def __init__(self, cwd: Path):
        self.cwd = cwd
        self.proc: subprocess.Popen[str] | None = None
        self._next_id = 1
        self._lock = threading.RLock()
        self._pending: dict[int, queue.Queue[dict[str, Any]]] = {}
        self.events: deque[dict[str, Any]] = deque(maxlen=500)
        self._event_lock = threading.Lock()
        self._event_seq = 0
        self._reader: threading.Thread | None = None

    def start(self) -> None:
        if self.proc and self.proc.poll() is None:
            return
        try:
            self.proc = subprocess.Popen(
                [CODEX_BIN, "app-server", "--listen", "stdio://"],
                cwd=str(self.cwd),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                shell=False,
            )
        except OSError as exc:
            raise BridgeError(
                f"Cannot launch '{CODEX_BIN}'. Install/locate the packaged Codex CLI "
                "and set CODEX_BIN to its executable path."
            ) from exc
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        hello = self.request("initialize", {
            "clientInfo": {"name": "asia_bridge", "title": "ASIA Codex Bridge", "version": "0.1.0"}
        }, timeout=20)
        if not isinstance(hello, dict):
            raise BridgeError("App Server initialize returned an invalid response.")
        self.notify("initialized", {})

    def _read_loop(self) -> None:
        assert self.proc and self.proc.stdout
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                self._record({"type": "protocol_warning", "message": "Non-JSON line from App Server"})
                continue
            if not isinstance(msg, dict):
                continue
            msg_id = msg.get("id")
            if isinstance(msg_id, int) and msg_id in self._pending:
                self._pending[msg_id].put(msg)
            elif "method" in msg and "id" in msg:
                # Server-initiated requests may represent approvals or other privileged
                # interactions. Never grant them implicitly. Reject generically until
                # a reviewed, method-specific approval UI is implemented.
                self._record({"type": "server_request_denied", "method": msg.get("method")})
                self._write({"id": msg_id, "error": {
                    "code": -32000, "message": "Denied by ASIA bridge: explicit approval is required."
                }})
            else:
                self._record(msg)
        self._record({"type": "app_server_exit", "returncode": self.proc.poll() if self.proc else None})
        for waiter in list(self._pending.values()):
            waiter.put({"error": {"message": "App Server process exited"}})

    def _record(self, event: dict[str, Any]) -> None:
        with self._event_lock:
            self._event_seq += 1
            event = {"seq": self._event_seq, "received_at": time.time(), **event}
            self.events.append(event)

    def events_after(self, sequence: int) -> list[dict[str, Any]]:
        with self._event_lock:
            return [event for event in self.events if event.get("seq", 0) > sequence]

    def event_cursor(self) -> int:
        with self._event_lock:
            return self._event_seq

    def _write(self, msg: dict[str, Any]) -> None:
        if not self.proc or not self.proc.stdin or self.proc.poll() is not None:
            raise BridgeError("Codex App Server is not running.")
        self.proc.stdin.write(json.dumps(msg, separators=(",", ":")) + "\n")
        self.proc.stdin.flush()

    def request(self, method: str, params: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
        with self._lock:
            msg_id = self._next_id
            self._next_id += 1
            waiter: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=1)
            self._pending[msg_id] = waiter
            self._write({"method": method, "id": msg_id, "params": params})
        try:
            response = waiter.get(timeout=timeout)
        except queue.Empty as exc:
            raise BridgeError(f"Timed out waiting for App Server method {method}.") from exc
        finally:
            self._pending.pop(msg_id, None)
        if "error" in response:
            raise BridgeError(f"App Server {method} failed: {response['error']}")
        return response.get("result", {})

    def notify(self, method: str, params: dict[str, Any]) -> None:
        self._write({"method": method, "params": params})

    def close(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.close()  # type: ignore[union-attr]
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()


class Task:
    def __init__(self, task_id: str, prompt: str):
        self.id = task_id
        self.prompt = prompt
        self.status = "queued"
        self.thread_id: str | None = None
        self.turn_id: str | None = None
        self.error: str | None = None
        self.created_at = time.time()
        self.updated_at = self.created_at
        self.events: deque[dict[str, Any]] = deque(maxlen=300)
        self.lock = threading.Lock()

    def add(self, event: dict[str, Any]) -> None:
        with self.lock:
            self.events.append({"at": time.time(), **event})
            self.updated_at = time.time()

    def view(self) -> dict[str, Any]:
        with self.lock:
            return {
                "id": self.id, "status": self.status, "thread_id": self.thread_id,
                "turn_id": self.turn_id, "error": self.error,
                "created_at": self.created_at, "updated_at": self.updated_at,
                "events": list(self.events),
            }


class Bridge:
    def __init__(self):
        if not TOKEN or len(TOKEN) < 32:
            raise BridgeError("Set ASIA_BRIDGE_TOKEN to a random secret of at least 32 characters.")
        if not WORKSPACE.is_dir():
            raise BridgeError("Set ASIA_WORKSPACE to the existing OpenUltron checkout directory.")
        self._verify_workspace()
        self.client = CodexProcess(WORKSPACE)
        self.tasks: dict[str, Task] = {}
        self.lock = threading.RLock()
        self.task_lock = threading.Lock()

    def _verify_workspace(self) -> None:
        git = subprocess.run(
            ["git", "-C", str(WORKSPACE), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=10, shell=False,
        )
        if git.returncode or Path(git.stdout.strip()).resolve() != WORKSPACE:
            raise BridgeError("ASIA_WORKSPACE must be the root of a Git checkout.")
        branch = subprocess.run(
            ["git", "-C", str(WORKSPACE), "branch", "--show-current"],
            capture_output=True, text=True, timeout=10, shell=False,
        )
        if branch.returncode or branch.stdout.strip() != ALLOWED_BRANCH:
            raise BridgeError(f"Checkout must be on branch '{ALLOWED_BRANCH}', not '{branch.stdout.strip()}'.")
        if not (WORKSPACE / ".git").exists():
            raise BridgeError("Workspace .git metadata is missing; refusing to run.")

    def ensure_started(self) -> None:
        self.client.start()

    def submit(self, prompt: str) -> Task:
        if not prompt or len(prompt) > MAX_TASK_CHARS:
            raise BridgeError(f"Task text must contain 1–{MAX_TASK_CHARS} characters.")
        task = Task(uuid.uuid4().hex, prompt)
        with self.lock:
            self.tasks[task.id] = task
        threading.Thread(target=self._run_task, args=(task,), daemon=True).start()
        return task

    def _run_task(self, task: Task) -> None:
        # Serialize turns until event routing is proven safe for concurrent threads.
        with self.task_lock:
            self._run_task_serial(task)

    def _run_task_serial(self, task: Task) -> None:
        try:
            task.status = "starting"
            self.ensure_started()
            started = self.client.request("thread/start", {"cwd": str(WORKSPACE)}, timeout=60)
            thread = started.get("thread", {})
            task.thread_id = thread.get("id")
            if not task.thread_id:
                raise BridgeError("App Server did not return a thread ID.")
            task.status = "running"
            task.add({"type": "thread_started", "thread_id": task.thread_id})
            event_cursor = self.client.event_cursor()
            turn = self.client.request("turn/start", {
                "threadId": task.thread_id,
                "cwd": str(WORKSPACE),
                "input": [{"type": "text", "text": task.prompt}],
            }, timeout=60)
            task.turn_id = turn.get("turn", {}).get("id") or turn.get("id")
            deadline = time.time() + TASK_TIMEOUT
            while time.time() < deadline:
                events = self.client.events_after(event_cursor)
                for event in events:
                    event_cursor = max(event_cursor, int(event.get("seq", event_cursor)))
                    params = event.get("params", {})
                    if params.get("threadId") not in (None, task.thread_id):
                        continue
                    if event.get("method") == "turn/completed":
                        turn_obj = params.get("turn", {})
                        if task.turn_id and turn_obj.get("id") != task.turn_id:
                            continue
                        status = turn_obj.get("status", "failed")
                        task.status = status
                        if status != "completed":
                            task.error = str(turn_obj.get("error") or status)
                        task.add({"type": "turn_completed", "status": status, "turn": turn_obj})
                        return
                    if event.get("method") in ("item/agentMessage/delta", "item/started", "item/completed", "turn/plan/updated"):
                        task.add(event)
                time.sleep(0.5)
            task.status = "timed_out"
            task.error = f"Task exceeded {TASK_TIMEOUT} seconds."
        except Exception as exc:
            task.status = "failed"
            task.error = str(exc)
            task.add({"type": "error", "message": str(exc)})

    def get_task(self, task_id: str) -> Task | None:
        with self.lock:
            return self.tasks.get(task_id)

    def cancel(self, task_id: str) -> bool:
        task = self.get_task(task_id)
        if not task or not task.thread_id:
            return False
        self.client.request("turn/interrupt", {"threadId": task.thread_id}, timeout=15)
        task.status = "interrupted"
        task.add({"type": "cancel_requested"})
        return True


BRIDGE: Bridge | None = None


class Handler(BaseHTTPRequestHandler):
    server_version = "ASIA-Bridge/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Avoid writing request bodies, tokens, or user prompts to stdout.
        return

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + TOKEN
        return secrets.compare_digest(supplied, expected)

    def _body(self) -> dict[str, Any]:
        size = int(self.headers.get("Content-Length", "0"))
        if size < 1 or size > MAX_BODY:
            raise BridgeError("Request body is empty or too large.")
        value = json.loads(self.rfile.read(size))
        if not isinstance(value, dict):
            raise BridgeError("JSON body must be an object.")
        return value

    def do_GET(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, {"ok": True, "service": "asia-bridge", "bind": HOST})
            return
        parts = parsed.path.strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["v1", "tasks"]:
            task = BRIDGE.get_task(parts[2])  # type: ignore[union-attr]
            self._send(200, task.view()) if task else self._send(404, {"error": "task_not_found"})
            return
        self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        try:
            parsed = urlparse(self.path)
            if parsed.path == "/v1/tasks":
                body = self._body()
                task = BRIDGE.submit(str(body.get("prompt", "")))  # type: ignore[union-attr]
                self._send(202, {"task_id": task.id, "status": task.status})
                return
            parts = parsed.path.strip("/").split("/")
            if len(parts) == 4 and parts[:2] == ["v1", "tasks"] and parts[3] == "cancel":
                ok = BRIDGE.cancel(parts[2])  # type: ignore[union-attr]
                self._send(200 if ok else 409, {"cancelled": ok})
                return
            self._send(404, {"error": "not_found"})
        except (BridgeError, ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"error": str(exc)})


def main() -> None:
    global BRIDGE
    BRIDGE = Bridge()
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"ASIA Bridge listening on http://{HOST}:{PORT} (loopback only)")
    print("Authentication: Bearer token required. Press Ctrl+C to stop.")
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        BRIDGE.client.close()


if __name__ == "__main__":
    main()
