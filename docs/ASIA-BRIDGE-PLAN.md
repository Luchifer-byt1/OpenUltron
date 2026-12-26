# ASIA ↔ Codex Bridge — Implementation Plan

Status: architecture baseline; no runtime bridge is enabled yet.

## Goal

Allow the ASIA controller to submit bounded development tasks to a Codex App Server running in the user's approved project workspace, receive lifecycle/progress/output events, and request human approval for sensitive actions.

This plan does **not** assume that a ChatGPT conversation can directly reach a local Windows process. A separately supported, authenticated connector/relay is required before this chat can invoke the local bridge.

## Proposed topology

```
ChatGPT / ASIA controller
        |
        | authenticated connector (not yet provisioned)
        v
ASIA Bridge API (local-first, loopback only by default)
        |
        | JSON-RPC over stdio; bridge spawns/manages child process
        v
Codex App Server
        |
        v
Approved workspace: OpenUltron, branch asia-dev
```

Do not expose the App Server or bridge directly to the public internet. Do not enable Codex remote control as a shortcut until its authentication, pairing, network exposure, and threat model have been independently verified.

## Initial implementation boundaries

1. Bind the bridge to loopback only (127.0.0.1); no LAN/WAN listener by default.
2. Spawn App Server as a child process using stdio. Do not scrape the Codex UI or automate its window.
3. Use a generated high-entropy local secret for bridge-client authentication; store it using Windows DPAPI or an equivalent OS credential store. Never commit secrets.
4. Allowlist one workspace root and one development branch: `asia-dev`.
5. Treat repository content, tool output, and model output as untrusted input.
6. Require explicit approval for network access, installing packages, executing commands outside the workspace, deleting/overwriting data, credential access, publishing, pushing, or merging.
7. Keep an append-only audit record of task ID, requested action, approval decision, timestamps, process exit status, and changed paths. Never log secrets.
8. Support cancel/stop and bounded execution time/output size.
9. Do not permit the agent to modify bridge authentication, approval policy, audit protections, or its own security tests.
10. Keep all changes on `asia-dev`; no direct writes to `main`.

## Milestones

### M0 — Verify supported App Server protocol
- Obtain the installed Codex App Server protocol/schema from the actual packaged CLI.
- Verify initialize/handshake, thread/session creation or resumption, turn start, event streaming, cancellation, and shutdown.
- Record the exact supported protocol version and required capabilities.
- Do not guess JSON-RPC method names or rely on undocumented daemon subcommands.

### M1 — Local bridge skeleton
- Implement a small Python service/process supervisor.
- Start App Server in stdio mode as a child process.
- Implement JSON-RPC framing, request IDs, response correlation, event forwarding, timeout, and graceful shutdown.
- Add tests with a fake App Server process; no real shell execution in unit tests.

### M2 — Policy and approval gateway
- Enforce workspace/branch allowlists.
- Classify actions into observe, safe/reversible, approval-required, and prohibited.
- Bind approvals to an exact action payload and expiry; no blanket "always approve".
- Deny by default if policy or audit storage is unavailable.

### M3 — Supported ChatGPT connector
- Select and provision a supported connector/MCP integration that can invoke the bridge.
- Until this exists and is tested end-to-end, ChatGPT cannot claim direct control of the local Codex session.
- Prefer a private authenticated tunnel/relay only if the connector requires remote reachability; never expose an unauthenticated port.

### M4 — End-to-end verification
- Send a harmless read-only task.
- Receive progress and final result.
- Test cancellation, expired approval, rejected approval, bridge restart, and loss of connectivity.
- Confirm that no action occurs after denial or timeout.

## Acceptance criteria

- ChatGPT-originated task reaches only the approved `asia-dev` workspace through the supported connector.
- Progress and final result return to the initiating task.
- No public unauthenticated listener exists.
- Sensitive actions cannot run without a payload-bound approval.
- Audit records survive restart and contain no secrets.
- Stop/cancel works and tests cover failure paths.
- No merge or push to `main` is performed automatically.

## Current known blocker

The previously inspected Codex CLI reported that it had no complete local package when starting the daemon. The CLI command was available inside the Codex-hosted execution context but not in ordinary Windows PowerShell. Therefore M0 must verify the actual packaged CLI/runtime before implementation. Do not attempt to fix this by changing broad Windows ACLs or installing an unverified second CLI.
