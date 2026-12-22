"""Deterministic in-memory matchmaking core for NexelMC.

Transport- and database-independent queue logic. Persistence and arena execution
are separate adapters and are not implied by this in-memory prototype.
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
        if party_id is not None and (not party_id.strip() or len(party_id) > 80):
            raise QueueError("Invalid party_id")
        with self._lock:
            if any(player_id in queue for queue in self._queues.values()):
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
        """Build balanced teams without splitting parties; reserve one free arena."""
        with self._lock:
            arena = next((a for a in self._arenas if a not in self._busy), None)
            if arena is None:
                return None

            members = list(self._queues.get(key, {}).values())
            target = key.team_size * 2
            parties: dict[str, list[QueueMember]] = {}
            for member in members:
                group_id = member.party_id or f"solo:{member.player_id}"
                parties.setdefault(group_id, []).append(member)
            groups = sorted(
                parties.values(),
                key=lambda group: (
                    min(m.joined_at for m in group),
                    group[0].player_id,
                ),
            )

            chosen_groups: list[list[QueueMember]] = []
            chosen: list[QueueMember] = []
            for group in groups:
                if len(group) > key.team_size or len(chosen) + len(group) > target:
                    continue
                candidate = chosen + group
                if max(m.rating for m in candidate) - min(m.rating for m in candidate) > self._rating_window:
                    continue
                chosen_groups.append(group)
                chosen = candidate
                if len(chosen) == target:
                    break
            if len(chosen) != target:
                return None

            # Assign whole parties, not individual players, to the lower-rated team.
            teams: list[list[str]] = [[], []]
            totals = [0, 0]
            for group in sorted(
                chosen_groups,
                key=lambda g: (-sum(m.rating for m in g), min(m.player_id for m in g)),
            ):
                eligible = [
                    i for i in range(2)
                    if len(teams[i]) + len(group) <= key.team_size
                ]
                if not eligible:
                    return None
                index = min(eligible, key=lambda i: (totals[i], len(teams[i]), i))
                teams[index].extend(m.player_id for m in group)
                totals[index] += sum(m.rating for m in group)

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
