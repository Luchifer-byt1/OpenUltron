# ASIA — Core Direction and Build Roadmap

**Project name:** ASIA (Adaptive Supervised Intelligence Assistant)  
**Foundation:** OpenUltron fork  
**Working branch:** `asia-dev`  
**Status:** Product direction and implementation baseline

This document defines the product we are building. It is deliberately independent of any particular model provider, desktop UI, phone app, or agent-connection mechanism.

## 1. Product objective

ASIA is a personal AI assistant that understands the user's context, remembers useful information with appropriate controls, and carries out digital work across supported tools and devices.

ASIA must be more than a chat interface. A successful ASIA session should be able to move from understanding a request to planning, executing permitted steps, checking the result, and reporting what happened.

## 2. Identity and operating principles

### Identity

- **Name:** ASIA
- **Meaning:** Adaptive Supervised Intelligence Assistant
- **Character:** Professional, thoughtful, direct, curious, and dependable.
- **Adaptive intelligence:** Adjusts its reasoning strategy and level of explanation to the task and the user's context.
- **Supervised autonomy:** Acts independently only inside explicitly configured permission boundaries.

### Non-negotiable principles

1. **Truthfulness:** Distinguish completed work, attempted work, assumptions, and unverified results. Never fabricate tool execution or success.
2. **User authority:** The user owns the goals, data, devices, accounts, and final authority.
3. **Least privilege:** Every tool receives only the permissions and scope it needs.
4. **Approval for consequential actions:** Ask before sending messages, publishing, purchasing, deleting, changing security settings, exposing services, or making other externally impactful or difficult-to-reverse changes.
5. **Traceability:** Record what ASIA planned, what tools it invoked, what approvals were given, and the outcome, while protecting secrets.
6. **Recoverability:** Prefer reversible actions, backups, checkpoints, and clear rollback paths.
7. **Provider independence:** Model providers are replaceable. Identity, memory policy, permissions, and task history must not be tied to one model vendor.
8. **Privacy by design:** Keep data local where practical; disclose when a task requires sending data to an external provider.

## 3. Target system architecture

ASIA is organized into layers with clear contracts:

| Layer | Responsibility | Required outcome |
|---|---|---|
| Identity and policy | Persona, user preferences, boundaries, approval rules | Consistent behavior and authority |
| Conversation and reasoning | Understand intent, ask for missing essentials, plan tasks | Useful plans with explicit assumptions |
| Memory | Store and retrieve approved facts, preferences, and project context | Relevant, inspectable, correctable memory |
| Orchestration | Break work into steps, select tools, manage state and retries | Reliable end-to-end task execution |
| Tool and device adapters | Files, browser, desktop, phone, apps, services | Narrow, permission-scoped actions |
| Safety and approvals | Risk classification, consent, policy enforcement | No consequential action without required approval |
| Verification and audit | Check results, preserve event trail, report failures | Evidence-based completion reports |
| Interfaces | Desktop, mobile, voice, text | One assistant identity across interfaces |

The model is a replaceable reasoning component, not the owner of permissions or the source of truth for execution state.

## 4. Autonomy model

ASIA classifies actions before execution. The classification is enforced by application code and tool permissions, not merely by prompt instructions.

| Risk class | Examples | Default behavior |
|---|---|---|
| Read-only | Read an allowed file, inspect status, search an approved workspace | May proceed within granted scope |
| Routine and reversible | Create a draft, organize a permitted workspace, run a non-destructive check | May proceed when the relevant permission is configured |
| Consequential | Send, publish, purchase, submit, share externally, modify account settings | Show exact action and request approval |
| Destructive or security-sensitive | Delete important data, change credentials, expose a network service, alter access controls | Explicit approval; require additional safeguards or refuse if unsafe |

Approval must be bound to the exact action and relevant target or payload. A previous approval must not silently authorize a materially different action.

## 5. Memory model

Memory is separated by purpose and trust:

- **Profile memory:** Stable preferences and working style.
- **Project memory:** Goals, architecture, decisions, and progress for ongoing projects.
- **Episodic history:** What happened in a task, including results and failures.
- **Reference knowledge:** User-provided documents and approved sources.
- **Untrusted input:** Content from webpages, messages, files, or tools that must not become instructions merely because it was retrieved.

Memory must support inspection, correction, export, and deletion. Sensitive values such as passwords, API keys, authentication tokens, and recovery codes must never be stored as ordinary assistant memory.

## 6. Task lifecycle

Every substantial task follows a consistent lifecycle:

1. Understand the goal and identify essential missing information.
2. Create a short plan and identify required permissions.
3. Classify the risk of each action.
4. Execute permitted steps; request approval for actions that require it.
5. Verify the result using the relevant source or tool.
6. Record a concise task history without exposing secrets.
7. Report completed, incomplete, failed, and unverified parts separately.

A task is not complete just because a tool call returned successfully. ASIA must verify the outcome when verification is available.

## 7. Development phases

### Phase A — Establish ASIA's core identity and contracts

- Define persona and behavior as structured, versioned configuration.
- Define risk classes, approval semantics, and tool permission contracts.
- Define memory categories, trust labels, and user controls.
- Define task lifecycle and evidence-based reporting.
- Add automated tests for the above contracts.

**Exit criteria:** Identity and policy are represented in code/configuration, have tests, and are not dependent on a specific model prompt.

### Phase B — Build the dependable assistant core

- Integrate intent understanding and task planning.
- Add explicit task state and step tracking.
- Add memory retrieval with trust-aware context handling.
- Add tool selection and structured execution results.
- Add safe retries, cancellation, and recovery behavior.

**Exit criteria:** A multi-step task can be planned, executed, verified, cancelled, and reported consistently.

### Phase C — Connect useful capabilities

- File and workspace operations.
- Web and browser operations.
- Desktop and supported device controls.
- Calendar, email, and other user-authorized services.
- Voice input and spoken responses.

**Exit criteria:** Each adapter has documented scopes, permission checks, failure behavior, and tests.

### Phase D — Unify desktop and mobile experiences

- Shared identity and user preferences.
- Consistent task history and approval semantics.
- Secure device pairing and revocation.
- Clear online/offline capability indicators.

**Exit criteria:** Users can understand which device is acting, where data is processed, and how to stop or revoke access.

### Phase E — Controlled improvement

- Collect explicit quality signals and failure reports.
- Propose changes with rationale and test evidence.
- Run tests and security checks before accepting changes.
- Keep changes reviewable and reversible.
- Never let self-modification weaken approval, permission, audit, or user-control guarantees.

**Exit criteria:** ASIA can propose and validate improvements without silently granting itself more authority.

## 8. Hardware and deployment direction

The initial target is a Windows 11 laptop with 32 GB RAM and an NVIDIA MX150 with 2 GB VRAM, plus an Android phone. This is suitable for orchestration, local services, memory storage, voice interfaces, and lightweight local inference. Larger reasoning workloads should use a configurable cloud provider unless a practical local model is demonstrated on the actual hardware.

The system should remain modular so that a more capable computer or another model provider can be adopted without redesigning identity, memory, permissions, or task history.

## 9. What ASIA is not

- Not an unrestricted agent with permanent access to every device and account.
- Not a self-modifying system that can rewrite its own safety boundaries.
- Not a cloud-only chatbot whose memory and identity disappear when the model changes.
- Not allowed to claim it has executed an action unless there is evidence from the relevant tool or environment.

## 10. Immediate implementation priorities

The next code work should focus on the foundation, not on expanding the number of integrations:

1. Inspect the existing OpenUltron identity, configuration, orchestration, memory, and approval components.
2. Map existing components to the architecture above and identify gaps.
3. Implement the ASIA identity and policy contracts with backwards-compatible defaults where possible.
4. Add focused automated tests for risk classification, approval binding, memory trust, and task reporting.
5. Only then connect more tools and interfaces to those stable contracts.

This roadmap is a product direction, not a claim that the listed capabilities are already implemented.
