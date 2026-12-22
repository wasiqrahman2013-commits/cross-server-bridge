"""Deterministic in-memory matchmaking core for NexelMC.

This module is deliberately transport- and database-independent. The HTTP API,
Discord bot, and Paper plugin should call the same service boundary. Persistence
and arena execution are adapters added in later milestones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from threading import RLock
from time import time
from typing import Iterable
from uuid import uuid4


class QueueError(ValueError):
    pass


class MatchState(str, Enum):
    READY = "ready"
    RESERVED = "reserved"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class QueueKey:
    mode: str
    team_size: int

    def __post_init__(self) -> None:
        if self.mode not in {"solo", "doubles", "trios", "quads", "four_v_four"}:
            raise QueueError("Unsupported queue mode")
        if self.team_size not in {1, 2, 3, 4}:
            raise QueueError("Unsupported team size")


@dataclass(frozen=True)
class QueueMember:
    player_id: str
    rating: int
    party_id: str | None = None
    joined_at: float = field(default_factory=time)


@dataclass
class Match:
    match_id: str
    queue: QueueKey
    teams: list[list[str]]
    arena_id: str
    state: MatchState = MatchState.RESERVED
    created_at: float = field(default_factory=time)


class MatchmakingCore:
    """Thread-safe queue core. Arena reservations are atomic within this process."""

    def __init__(self, arena_ids: Iterable[str], rating_window: int = 250) -> None:
        arenas = tuple(dict.fromkeys(a.strip() for a in arena_ids if a.strip()))
        if not arenas:
            raise QueueError("At least one arena is required")
        if rating_window < 0:
            raise QueueError("rating_window cannot be negative")
        self._arenas = arenas
        self._busy: set[str] = set()
        self._queues: dict[QueueKey, dict[str, QueueMember]] = {}
        self._matches: dict[str, Match] = {}
        self._rating_window = rating_window
        self._lock = RLock()

    def join(self, key: QueueKey, player_id: str, rating: int,
             party_id: str | None = None) -> None:
        player_id = player_id.strip()
        if not player_id or len(player_id) > 80:
            raise QueueError("Invalid player_id")
        if type(rating) is not int or not 0 <= rating <= 100_000:
            raise QueueError("Invalid rating")
        with self._lock:
            for queue in self._queues.values():
                if player_id in queue:
                    raise QueueError("Player is already queued")
            self._queues.setdefault(key, {})[player_id] = QueueMember(
                player_id, rating, party_id
            )

    def leave(self, player_id: str) -> bool:
        with self._lock:
            for queue in self._queues.values():
                if player_id in queue:
                    del queue[player_id]
                    return True
            return False

    def queue_snapshot(self, key: QueueKey) -> list[QueueMember]:
        with self._lock:
            return sorted(self._queues.get(key, {}).values(),
                          key=lambda m: (m.joined_at, m.player_id))

    def form_match(self, key: QueueKey) -> Match | None:
        """Build balanced teams, never split a party, reserve one free arena."""
        with self._lock:
            arena = next((a for a in self._arenas if a not in self._busy), None)
            if arena is None:
                return None

            members = list(self._queues.get(key, {}).values())
            target = key.team_size * 2
            parties: dict[str, list[QueueMember]] = {}
            for member in members:
                group = member.party_id or f"solo:{member.player_id}"
                parties.setdefault(group, []).append(member)
            groups = sorted(parties.values(), key=lambda g: (min(m.joined_at for m in g), g[0].player_id))

            chosen: list[QueueMember] = []
            for group in groups:
                if len(group) > key.team_size:
                    continue
                if len(chosen) + len(group) > target:
                    continue
                candidate = chosen + group
                if candidate and max(m.rating for m in candidate) - min(m.rating for m in candidate) > self._rating_window:
                    continue
                chosen = candidate
                if len(chosen) == target:
                    break
            if len(chosen) != target:
                return None

            # Greedy lowest-team-rating assignment, deterministic tie-break.
            teams: list[list[str]] = [[], []]
            totals = [0, 0]
            for member in sorted(chosen, key=lambda m: (-m.rating, m.player_id)):
                index = 0 if (totals[0], len(teams[0])) <= (totals[1], len(teams[1])) else 1
                teams[index].append(member.player_id)
                totals[index] += member.rating

            match = Match(uuid4().hex, key, teams, arena)
            self._busy.add(arena)
            self._matches[match.match_id] = match
            queue = self._queues[key]
            for member in chosen:
                queue.pop(member.player_id, None)
            return match

    def set_match_state(self, match_id: str, state: MatchState) -> Match:
        allowed = {
            MatchState.RESERVED: {MatchState.IN_PROGRESS, MatchState.CANCELLED},
            MatchState.IN_PROGRESS: {MatchState.COMPLETED, MatchState.CANCELLED},
        }
        with self._lock:
            match = self._matches.get(match_id)
            if match is None:
                raise QueueError("Unknown match")
            if state not in allowed.get(match.state, set()):
                raise QueueError("Invalid match state transition")
            match.state = state
            if state in {MatchState.COMPLETED, MatchState.CANCELLED}:
                self._busy.discard(match.arena_id)
            return match

    def match_snapshot(self) -> list[Match]:
        with self._lock:
            return list(self._matches.values())
