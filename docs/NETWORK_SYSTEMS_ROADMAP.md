# NexelMC Network Systems Roadmap

This document defines an original implementation plan for NexelMC. It is not copied from third-party plugin code.

## Goals

Build a maintainable NexelMC-owned suite that works with the existing network architecture and can be tested without changing production worlds.

## 1. Ranked BedWars Matchmaking

### User experiences
- In-game commands and menu: join/leave queue, queue status, party queue, match status.
- Discord commands: queue status, party coordination, tournament announcements and staff controls.
- One authoritative matchmaker shared by Discord and Minecraft; do not implement two separate queues.

### Core services
1. Queue API: validates player identity, mode, party size, region and eligibility.
2. Party service: leader, membership, invites, party size and disband handling.
3. Matchmaker: rating bands, wait-time widening, queue caps and fair team balancing.
4. Arena allocator: reserves an available arena atomically and prevents double allocation.
5. Match lifecycle: preparing -> starting -> live -> ending -> results -> cleanup.
6. Results service: records rating changes, wins, losses, disconnects and season stats.
7. Discord notifier: posts queue/match events without being the source of truth.

### Safety and reliability requirements
- Never start a match unless an arena is confirmed available.
- Never teleport players into an unprepared arena.
- Use idempotent match IDs and atomic reservations.
- Handle disconnects, reconnects, server restart and stale queue entries.
- Keep a staff override and audit log.
- Begin with unranked test queues; enable rating changes only after match results are validated.

### Suggested first season
- Solo and Doubles only until arena throughput is measured.
- Rating bands widen gradually as wait time increases.
- No hidden MMR manipulation; document placement and rating rules.
- No queue rewards until anti-abuse checks are in place.

## 2. NexelMC Discord <-> Minecraft Bridge

### Features
- Minecraft chat mirrored to one configured Discord channel.
- Discord chat mirrored in-game with clear source labels.
- Server announcements and scheduled tournament reminders.
- Configurable alerts such as tournament starts, maintenance and queue milestones.
- Staff-only commands with explicit role allowlists.
- Optional join/leave notices and moderation audit messages.

### Security
- Use a dedicated bot identity and least-privilege Discord permissions.
- Restrict each channel and command by configured IDs and role IDs.
- Escape Discord mentions by default; allow @here/@everyone only for explicitly authorized announcement templates.
- Sanitize Minecraft formatting and user-controlled content.
- Never expose player IPs, tokens, private coordinates, console output or internal host details.
- Rate-limit messages and prevent loops/echoes.
- Keep secrets in environment variables, never in Git.

## 3. Plugin architecture

- Keep the Paper plugin focused on game events, player state and safe server-side actions.
- Keep matchmaking state in the controller/backend, not in ephemeral plugin memory.
- Use outbound authenticated HTTPS from game servers.
- Allowlist every remote action; no arbitrary console execution.
- Version the API and reject stale/invalid requests.
- Add health, telemetry and audit events without collecting unnecessary personal data.

## 4. Rollout gates

1. Unit tests and API contract tests.
2. Local/mock server tests.
3. Separate staging Minecraft server.
4. Staff-only closed test.
5. Public unranked beta.
6. Ranked season only after queue, arena and result integrity pass.

## 5. Existing production constraints

- FreeGameHost panel-only management is the confirmed supported path.
- No automatic panel bypass or unsupported SFTP/API access.
- Preserve current worlds, builds, NPCs and configs.
- No production plugin replacement or server restart without explicit approval.
