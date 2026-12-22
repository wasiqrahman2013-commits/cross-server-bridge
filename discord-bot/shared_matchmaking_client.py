"""Authenticated HTTP client for NexelMC's central matchmaking service."""
import os
import asyncio
import aiohttp
import sqlite3

API_URL = os.getenv("NEXEL_MATCHMAKING_API_URL", "").strip().rstrip("/")
API_TOKEN = os.getenv("NEXEL_MATCHMAKING_API_TOKEN", "").strip()


async def request_shared_queue(method, path, payload=None):
    if not API_URL or len(API_TOKEN) < 40:
        return {"ok": False, "error": "Shared matchmaking connection is not configured."}
    timeout = aiohttp.ClientTimeout(total=7)
    headers = {"Authorization": f"Bearer {API_TOKEN}"}
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.request(
                method, API_URL + path, headers=headers, json=payload
            ) as response:
                try:
                    data = await response.json(content_type=None)
                except Exception:
                    data = {"error": "Invalid response from matchmaking service."}
                if response.status >= 400:
                    return {"ok": False, "error": str(data.get("error", "Matchmaking service rejected the request"))[:180]}
                return data if isinstance(data, dict) else {"ok": False, "error": "Invalid matchmaking response."}
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        print(f"[MATCHMAKING API] {type(exc).__name__}")
        return {"ok": False, "error": "Shared matchmaking service is temporarily unavailable."}


def get_linked_mc_uuid(db_file, discord_user_id):
    with sqlite3.connect(db_file, timeout=15) as conn:
        row = conn.execute(
            "SELECT mc_uuid FROM players WHERE user_id = ?", (discord_user_id,)
        ).fetchone()
    return str(row[0]).strip() if row and row[0] else None
