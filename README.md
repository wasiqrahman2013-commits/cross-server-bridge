# NexelMC Control Bridge

Development branch: `nexel-control-bridge-v1`

This repository contains a Paper plugin prototype. It initiates outbound HTTPS polling only; it does not open an inbound server port and cannot manage the hosting panel.

## Current prototype scope
- Sends server ID, player count and Minecraft version to a configured HTTPS controller.
- Receives one queued command from the controller.
- Rejects commands unless the root command is explicitly configured in `allowed-command-prefixes`.
- Uses a bearer token configured locally in the server panel; never commit real tokens.
- Starts with diagnostic commands only.

## Not yet deployable
The controller endpoint and ChatGPT MCP integration still need to be implemented and tested. Do not install this prototype on the live server yet. The build artifact is produced by GitHub Actions after a successful workflow run.
