# NexelMC Discord-Minecraft Bridge Specification

## Purpose
A NexelMC-owned integration for chat relay, announcements, tournament alerts and moderation notices.

## Components
- Discord bot adapter: receives messages and slash commands.
- Minecraft Paper adapter: publishes chat/player/game events.
- Bridge API: authenticates adapters and routes normalized events.
- Policy layer: channel allowlists, role permissions, rate limits and mention policy.
- Audit log: records administrative actions and delivery failures.

## Message flow
Minecraft -> bridge API -> Discord channel.
Discord channel -> bridge API -> Minecraft chat.
Tournament scheduler / matchmaker -> bridge API -> both platforms.

## Rules
- One-way event IDs prevent message loops.
- Escape @everyone and @here unless an authorized staff action explicitly requests a ping.
- Never forward server secrets, player IPs, private coordinates, console dumps or authentication tokens.
- Use configured channel IDs and role IDs; do not rely on channel names.
- Staff commands must be allowlisted, permission-checked and audited.
- All adapter connections use authenticated outbound HTTPS.
- Retry transient delivery failures with bounded backoff and deduplicate retries.

## MVP acceptance tests
- Minecraft chat appears once in the configured Discord channel.
- Discord chat appears once in Minecraft with sender/source labeling.
- Unauthorized users cannot trigger announcements or staff commands.
- Mention escaping prevents accidental mass pings.
- Rate limits prevent spam loops.
- Bot restart does not duplicate queued announcements.
