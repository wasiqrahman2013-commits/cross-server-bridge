# NexelMC shared matchmaking implementation

## Live backend

The Bot-Hosting Network Backend now runs a persistent SQLite matchmaking store and authenticated HTTP adapter. The database is stored under the deployment's persistent volume at `data/nexel_matchmaking.sqlite3`.

## Endpoints

All endpoints below require the dedicated `NEXEL_MATCHMAKING_API_TOKEN` bearer credential. It is separate from the MCP master token.

- `POST /api/v1/matchmaking/queue/join` — enqueue a canonical Minecraft UUID, mode, team size, rating and source.
- `POST /api/v1/matchmaking/queue/leave` — remove a UUID from any queue.
- `GET /api/v1/matchmaking/queue/status` — list aggregate queue counts; with mode/team_size, list queued members.
- `POST /api/v1/matchmaking/arenas` — register real arena IDs; requires `confirm: true`.
- `POST /api/v1/matchmaking/matches/form` — form a rating-compatible match and reserve a free arena; requires `confirm: true`.
- `POST /api/v1/matchmaking/matches/state` — advance a reserved match through in-progress, completed or cancelled.
- `GET /api/v1/matchmaking/matches` — list recent matches.

Supported modes: solo (1v1), doubles (2v2), trios (3v3), quads (4v4) and four_v_four (4v4).

## Discord adapter

The existing Discord bot now calls the shared API when a verified, UUID-linked player joins or leaves its existing 1v1, 2v2 and 4v4 queue panels. The bot restores members from the persistent queue after startup. Existing Discord match acceptance and ELO result confirmation remain in place.

The Discord bot's process currently reports that it is not a member of the NexelMC guild. Its queue integration code and credentials are deployed, but Discord panel interactions cannot run until the bot is invited back into that server.

## Safety and rollout state

- Queue entries and match reservations persist in SQLite.
- Player IDs are canonical Minecraft UUIDs, not mutable display names.
- Duplicate queue membership is rejected.
- Parties are not split during team formation.
- Arena reservations are atomic within SQLite transactions.
- Match formation is blocked until real arena IDs are registered.
- No production arena IDs have been registered yet.
- No Paper plugin adapter has been installed on FreeGameHost.
- No live BedWars arena, teleport, or match start is claimed as complete.

## Next integration steps

1. Re-add the existing Discord bot to the NexelMC guild and verify its required channel/role permissions.
2. Inspect the actual BedWars arena system and register only verified arena IDs.
3. Build and test the Paper adapter against the shared API in a staging environment before installing it on the public server.
4. Connect match state transitions to the BedWars arena lifecycle and reconcile Discord ELO results with the shared match ID.
