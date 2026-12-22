# NexelMC Control Bridge

This repository contains the NexelMC Paper control-agent plugin and its GitHub Actions build.

## Architecture

- The Paper plugin initiates outbound HTTPS polling to the NexelMC controller. It does not open an inbound port.
- The controller runs on Bot-Hosting.net as the **Network Backend | NexelMC** service.
- Agent authentication uses a dedicated bearer token. Never commit the real token to GitHub or share it in Discord.
- FreeGameHost confirmed that panel-level actions must be performed through its panel. The bridge does not bypass that restriction or control the hosting panel.

## Current scope

- Sends server ID, online-player count, max-player count and Minecraft version.
- Receives at most one queued command per poll.
- Both plugin and controller enforce a diagnostic-only allowlist: `list`, `tps`, `version`, `plugins`.
- Commands can only be queued while the agent has a recent heartbeat and the operator explicitly confirms the request.
- No arbitrary console commands, file editing, world changes, or hosting-panel operations are enabled.

## Build status

The latest GitHub Actions build completed successfully on 22 Dec 2026. It produced the `NexelControlBridge` artifact:

https://github.com/wasiqrahman2013-commits/cross-server-bridge/actions/runs/51059619838

If a later source change does not start a build automatically, use **Actions → Build NexelControlBridge → Run workflow**.

## Install on FreeGameHost

FreeGameHost does not support external API/SFTP management. Installation therefore requires the server owner to use the FreeGameHost panel:

1. Download the `NexelControlBridge` artifact from the Actions run above and extract the JAR.
2. Upload `nexel-control-bridge-0.1.0.jar` into the server's `plugins/` folder.
3. Start/restart the Minecraft server once so the plugin creates `plugins/NexelControlBridge/config.yml`.
4. Edit that config in the panel. Keep the controller URL and server ID from the sample config, and set `agent-token` to the private token supplied separately to the owner.
5. Restart the server. Check the console for **Outbound HTTPS polling active**.

Do not paste the agent token into GitHub, screenshots, public chat, or Discord.

## Controller endpoints

- Agent poll: `POST /api/v1/agent/poll` (dedicated agent token)
- Operator status: `GET /api/v1/control/status` (existing MCP bearer authentication)
- Operator queue: `POST /api/v1/control/queue` (existing MCP bearer authentication)

The controller reports the agent disconnected until the plugin is installed and its first authenticated heartbeat arrives.
