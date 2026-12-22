# NexelMC Ranked BedWars Queue Specification

## MVP scope
Discord and in-game clients use one shared matchmaking service. Start with Solo and Doubles in a staging environment.

## Queue entry
A queue ticket contains: player UUID, party ID (optional), mode, rating snapshot, enqueue time, server ID, and idempotency key. Do not store IP addresses.

## Matching
- Validate player online state, party membership, eligibility and mode.
- Keep parties indivisible.
- Form teams using a configurable rating-difference target.
- Widen the acceptable rating band gradually with wait time.
- Reserve an arena atomically before notifying players.
- If arena reservation fails, return tickets to queue safely.

## Match lifecycle
queued -> forming -> arena_reserved -> preparing -> starting -> live -> completing -> results_recorded -> cleaned

Every transition is validated and logged. Duplicate events must be harmless.

## Failure handling
- Player disconnect before start: cancel or re-form according to published policy.
- Server restart: expire stale tickets and reconcile active matches from durable state.
- Arena unavailable: release reservation and retry without losing queue tickets.
- Result unavailable: freeze rating changes until staff review.

## Ranked integrity
- Record the match ID, roster, teams, start/end state and validated result.
- Apply rating changes once per completed match.
- Keep a staff correction path with an audit trail.
- Never award ranked rating for an unverified result.

## Acceptance tests
- Solo and party queue entry/exit.
- Party leader and member disconnects.
- Simultaneous queue requests do not double-match.
- Two matchmakers cannot reserve the same arena.
- Server restart recovery.
- Duplicate result event cannot double-apply rating.
- Discord and in-game queue status agree.
