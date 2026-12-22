"""Persistent SQLite matchmaking service for NexelMC.

Queue operations are shared by the HTTP API, Discord adapter, and Paper adapter.
Arena launch is intentionally gated on operator-registered arena IDs.
"""
from __future__ import annotations

import os
import sqlite3
import time
import uuid
from pathlib import Path


MODES = {"solo": 1, "doubles": 2, "trios": 3, "quads": 4, "four_v_four": 4}


class MatchmakingError(ValueError):
    pass


class MatchmakingStore:
    def __init__(self, db_path: str | None = None, rating_window: int = 250):
        self.db_path = db_path or os.getenv(
            "NEXEL_MATCH_DB_PATH", "/home/container/data/nexel_matchmaking.sqlite3"
        )
        self.rating_window = rating_window
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS queue_entries (
                    player_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    team_size INTEGER NOT NULL,
                    rating INTEGER NOT NULL,
                    party_id TEXT,
                    source TEXT NOT NULL DEFAULT 'unknown',
                    joined_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS queue_lookup
                    ON queue_entries(mode, team_size, joined_at);
                CREATE TABLE IF NOT EXISTS arenas (
                    arena_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS matches (
                    match_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    team_size INTEGER NOT NULL,
                    arena_id TEXT NOT NULL,
                    state TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    teams_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS match_players (
                    match_id TEXT NOT NULL,
                    player_id TEXT NOT NULL,
                    team_index INTEGER NOT NULL,
                    PRIMARY KEY(match_id, player_id)
                );
            """)

    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _key(mode: str, team_size: int):
        mode = (mode or "").strip().lower()
        if mode not in MODES or type(team_size) is not int or MODES[mode] != team_size:
            raise MatchmakingError("Unsupported mode/team-size combination")
        return mode, team_size

    def join(self, player_id: str, mode: str, team_size: int, rating: int,
             party_id: str | None = None, source: str = "unknown"):
        mode, team_size = self._key(mode, team_size)
        player_id = (player_id or "").strip()
        party_id = (party_id or "").strip() or None
        source = (source or "unknown").strip().lower()
        if not player_id or len(player_id) > 100:
            raise MatchmakingError("A valid canonical player_id is required")
        if type(rating) is not int or not 0 <= rating <= 100000:
            raise MatchmakingError("Rating must be an integer from 0 to 100000")
        if party_id and len(party_id) > 100:
            raise MatchmakingError("Invalid party_id")
        if source not in {"minecraft", "discord", "website", "unknown"}:
            raise MatchmakingError("Unsupported source")
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    """INSERT INTO queue_entries
                    (player_id,mode,team_size,rating,party_id,source,joined_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (player_id, mode, team_size, rating, party_id, source, now),
                )
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                raise MatchmakingError("Player is already queued or in a match")
        return {"queued": True, "player_id": player_id, "mode": mode,
                "team_size": team_size, "rating": rating, "joined_at": now}

    def leave(self, player_id: str):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("DELETE FROM queue_entries WHERE player_id=?", (player_id,))
            db.commit()
            return {"left": cur.rowcount == 1, "player_id": player_id}

    def queue_status(self, mode: str | None = None, team_size: int | None = None):
        with self._connect() as db:
            if mode is None:
                rows = db.execute(
                    "SELECT mode,team_size,COUNT(*) AS players,MIN(joined_at) AS oldest "
                    "FROM queue_entries GROUP BY mode,team_size ORDER BY mode,team_size"
                ).fetchall()
                return {"queues": [dict(row) for row in rows]}
            mode, team_size = self._key(mode, team_size)
            rows = db.execute(
                "SELECT player_id,rating,party_id,source,joined_at FROM queue_entries "
                "WHERE mode=? AND team_size=? ORDER BY joined_at,player_id",
                (mode, team_size),
            ).fetchall()
            return {"mode": mode, "team_size": team_size,
                    "players": [dict(row) for row in rows], "count": len(rows)}

    def register_arenas(self, arena_ids: list[str]):
        cleaned = list(dict.fromkeys(
            str(item).strip() for item in arena_ids
            if isinstance(item, str) and item.strip() and len(item.strip()) <= 100
        ))
        if not cleaned or len(cleaned) > 100:
            raise MatchmakingError("Register between 1 and 100 real arena IDs")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.executemany(
                "INSERT INTO arenas(arena_id,enabled) VALUES(?,1) "
                "ON CONFLICT(arena_id) DO UPDATE SET enabled=1",
                [(item,) for item in cleaned],
            )
            db.commit()
        return {"registered": cleaned, "count": len(cleaned)}

    def form_match(self, mode: str, team_size: int):
        import json
        mode, team_size = self._key(mode, team_size)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            arenas = db.execute(
                """SELECT a.arena_id FROM arenas a
                WHERE a.enabled=1 AND NOT EXISTS (
                    SELECT 1 FROM matches m
                    WHERE m.arena_id=a.arena_id AND m.state IN ('reserved','in_progress')
                ) ORDER BY a.arena_id LIMIT 1"""
            ).fetchone()
            if not arenas:
                db.rollback()
                raise MatchmakingError("No enabled, free arena is registered")
            rows = db.execute(
                "SELECT * FROM queue_entries WHERE mode=? AND team_size=? "
                "ORDER BY joined_at,player_id", (mode, team_size)
            ).fetchall()
            parties = {}
            for row in rows:
                group = row["party_id"] or "solo:" + row["player_id"]
                parties.setdefault(group, []).append(dict(row))
            target = team_size * 2
            selected_groups, selected = [], []
            for group in parties.values():
                if len(group) > team_size or len(selected) + len(group) > target:
                    continue
                candidate = selected + group
                ratings = [p["rating"] for p in candidate]
                if ratings and max(ratings) - min(ratings) > self.rating_window:
                    continue
                selected_groups.append(group)
                selected = candidate
                if len(selected) == target:
                    break
            if len(selected) != target:
                db.rollback()
                return {"formed": False, "reason": "Not enough rating-compatible players"}
            teams, totals = [[], []], [0, 0]
            for group in sorted(selected_groups, key=lambda g: (
                -sum(p["rating"] for p in g), min(p["player_id"] for p in g)
            )):
                choices = [i for i in range(2) if len(teams[i]) + len(group) <= team_size]
                if not choices:
                    db.rollback()
                    return {"formed": False, "reason": "Party sizes cannot fit into two teams"}
                team = min(choices, key=lambda i: (totals[i], len(teams[i]), i))
                teams[team].extend(p["player_id"] for p in group)
                totals[team] += sum(p["rating"] for p in group)
            match_id = uuid.uuid4().hex
            now = time.time()
            db.execute(
                "INSERT INTO matches VALUES(?,?,?,?,?,?,?)",
                (match_id, mode, team_size, arenas["arena_id"], "reserved", now, json.dumps(teams))
            )
            db.executemany(
                "INSERT INTO match_players VALUES(?,?,?)",
                [(match_id, pid, idx) for idx, team in enumerate(teams) for pid in team]
            )
            db.executemany("DELETE FROM queue_entries WHERE player_id=?",
                           [(p["player_id"],) for p in selected])
            db.commit()
            return {"formed": True, "match_id": match_id, "mode": mode,
                    "team_size": team_size, "arena_id": arenas["arena_id"],
                    "teams": teams, "state": "reserved"}

    def set_match_state(self, match_id: str, state: str):
        if state not in {"in_progress", "completed", "cancelled"}:
            raise MatchmakingError("Invalid match state")
        allowed = {"reserved": {"in_progress", "cancelled"},
                   "in_progress": {"completed", "cancelled"}}
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM matches WHERE match_id=?", (match_id,)).fetchone()
            if not row:
                db.rollback()
                raise MatchmakingError("Unknown match")
            if state not in allowed.get(row["state"], set()):
                db.rollback()
                raise MatchmakingError("Invalid match state transition")
            db.execute("UPDATE matches SET state=? WHERE match_id=?", (state, match_id))
            db.commit()
        return {"match_id": match_id, "state": state}

    def matches(self, limit: int = 20):
        with self._connect() as db:
            rows = db.execute(
                "SELECT match_id,mode,team_size,arena_id,state,created_at,teams_json "
                "FROM matches ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 100)),)
            ).fetchall()
        import json
        return {"matches": [{
            "match_id": r["match_id"], "mode": r["mode"], "team_size": r["team_size"],
            "arena_id": r["arena_id"], "state": r["state"],
            "created_at": r["created_at"], "teams": json.loads(r["teams_json"])
        } for r in rows]}
