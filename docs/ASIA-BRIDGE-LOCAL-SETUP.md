# ASIA Bridge — Local Setup

The bridge prototype lives in \`asia_bridge/\`. It connects a local HTTP client to a packaged Codex App Server process over stdio.

## Important distinction

A local bridge is not automatically reachable from a ChatGPT cloud conversation. A supported authenticated connector/relay must be separately configured and tested. Do not expose the local listener to the internet or LAN.

## Current prerequisites

1. Windows has Python 3.11+ and Git.
2. Codex CLI is installed as a complete packaged executable. The earlier CLI in the hosted Codex environment was incomplete for daemon startup; that does not establish a usable Windows executable path.
3. OpenUltron checkout is on \`asia-dev\`.

## Run

See [asia_bridge README](../asia_bridge/README.md) for exact PowerShell commands. The service binds to loopback only and requires a bearer token.

## Known limitations

- This is a local prototype, not an end-to-end ChatGPT integration.
- No remote connector has been provisioned.
- App Server approval requests are denied by default.
- Protocol compatibility and Windows packaged CLI availability must be verified on the target machine.
- Do not run on \`main\`, do not enable remote control, and do not expose a public port.
