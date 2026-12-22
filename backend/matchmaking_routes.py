"""HTTP adapter for the shared NexelMC matchmaking store."""
from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse

from matchmaking_service import MatchmakingError, MatchmakingStore

MATCH_STORE = MatchmakingStore()


def _error(exc: Exception):
    return JSONResponse({"ok": False, "error": str(exc)[:240]}, status_code=400)


async def queue_join(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise MatchmakingError("JSON object required")
        result = MATCH_STORE.join(
            str(data.get("player_id", "")), str(data.get("mode", "")),
            data.get("team_size"), data.get("rating"),
            data.get("party_id"), str(data.get("source", "unknown"))
        )
        return JSONResponse({"ok": True, **result})
    except Exception as exc:
        return _error(exc)


async def queue_leave(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict) or not data.get("player_id"):
            raise MatchmakingError("player_id is required")
        return JSONResponse({"ok": True, **MATCH_STORE.leave(str(data["player_id"]))})
    except Exception as exc:
        return _error(exc)


async def queue_status(request: Request):
    try:
        mode = request.query_params.get("mode")
        team_size = request.query_params.get("team_size")
        if mode is None:
            return JSONResponse({"ok": True, **MATCH_STORE.queue_status()})
        return JSONResponse({"ok": True, **MATCH_STORE.queue_status(mode, int(team_size or 0))})
    except Exception as exc:
        return _error(exc)


async def arenas_register(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict) or data.get("confirm") is not True:
            raise MatchmakingError("Set confirm=true to register verified arena IDs")
        return JSONResponse({"ok": True, **MATCH_STORE.register_arenas(data.get("arena_ids", []))})
    except Exception as exc:
        return _error(exc)


async def match_form(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict) or data.get("confirm") is not True:
            raise MatchmakingError("Set confirm=true to form a match")
        return JSONResponse({"ok": True, **MATCH_STORE.form_match(
            str(data.get("mode", "")), data.get("team_size")
        )})
    except Exception as exc:
        return _error(exc)


async def match_state(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise MatchmakingError("JSON object required")
        return JSONResponse({"ok": True, **MATCH_STORE.set_match_state(
            str(data.get("match_id", "")), str(data.get("state", ""))
        )})
    except Exception as exc:
        return _error(exc)


async def matches_list(request: Request):
    try:
        limit = int(request.query_params.get("limit", "20"))
        return JSONResponse({"ok": True, **MATCH_STORE.matches(limit)})
    except Exception as exc:
        return _error(exc)
