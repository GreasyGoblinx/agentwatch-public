# Agent Watch

Open Agent Watch in the chat’s in-app browser by default. Reuse its existing tab when available. If the server needs starting, run watch.py with --silent to avoid launching the system browser. Only open an external browser when the user explicitly asks.

Read PROJECT_STATUS.md and README.md first. Continue in this standalone repository. Keep the dashboard independent of any game, gallery or personal machine path. Keep runtime data outside Git and serve only on loopback.

Use real public agent events for the live UI. Do not expose private reasoning, credentials or raw logs. Use synthetic fixtures for tests. Run check.py and verify.py against the standalone server after changes. Do not start external model jobs merely to test the monitor.

Agent Watch alone has standing owner approval for public GitHub releases. For every completed update, verify the destination in PROJECT_STATUS.md, test the current version, refresh the handoff, inspect outgoing history and files for sensitive data, and publish the scoped commit with a fresh version tag. Use the owner's GitHub noreply address. Verify both the public branch and tag match the local commit before reporting the link. Report any blocked publication. Keep live data, account details and remote access settings local. This exception applies only to Agent Watch.
