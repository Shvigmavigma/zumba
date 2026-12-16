import asyncio
import base64
import configparser
import math
import re
import logging
from time import time
from typing import Literal
from urllib.parse import urlsplit

import httpx
import orjson
import websockets
from fastapi import APIRouter, HTTPException, Response, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import get_settings

router = APIRouter()
settings = get_settings()
_origin = settings.ac_timing_origin.rstrip("/")
_cache_key = f"bmrl:ac-timing:v4:{_origin}"
_store = Redis.from_url(settings.rate_limit_storage_uri, socket_timeout=1) if (settings.rate_limit_storage_uri or "").startswith(("redis://", "rediss://")) else None
_locks = {server_id: asyncio.Lock() for server_id in ("1", "2")}
_local = {"1": {}, "2": {}}
_map_cache = {}
_track_info_cache = {}
logger = logging.getLogger(__name__)
# The race server's messages carry the whole session, laps included, and grow
# while it runs (2.4 MB seen). websockets drops the connection above 1 MiB by
# default, which silently stopped the live positions.
UPSTREAM_MAX_MESSAGE = 64 * 1024 * 1024
_server_urls = {"1": settings.ac_server_1_info_url, "2": settings.ac_server_2_info_url}
_server_locks = {server_id: asyncio.Lock() for server_id in _server_urls}
_server_cache = {}


async def server_snapshot(server_id: str):
    async with _server_locks[server_id]:
        now = time()
        cached = _server_cache.get(server_id)
        if cached and now < cached["retryAt"]:
            return cached
        cache_key = f"bmrl:ac-server-info:v1:{server_id}:{_server_urls[server_id]}"
        try:
            if _store is not None:
                shared = await _store.get(cache_key)
                if shared:
                    data = orjson.loads(shared)
                    if now < data["retryAt"]:
                        _server_cache[server_id] = data
                        return data
        except (RedisError, ValueError, KeyError):
            pass
        try:
            async with httpx.AsyncClient(timeout=3, follow_redirects=False) as client:
                response = await client.get(_server_urls[server_id])
                response.raise_for_status()
                raw = response.json()
            if not isinstance(raw, dict):
                raise ValueError("Invalid server response")
            track = raw.get("track")
            clients, capacity = raw.get("clients"), raw.get("maxclients")
            index, types = raw.get("session"), raw.get("sessiontypes")
            if not isinstance(track, str) or not track.strip() or any(
                not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in (clients, capacity)
            ) or clients > capacity:
                raise ValueError("Invalid server fields")
            session_type = None
            if isinstance(index, int) and not isinstance(index, bool) and isinstance(types, list) and 0 <= index < len(types):
                if isinstance(types[index], int) and not isinstance(types[index], bool):
                    session_type = types[index]
            data = {"id": server_id, "active": True, "track": track, "sessionType": session_type,
                    "clients": clients, "capacity": capacity, "updated": time(), "retryAt": time() + 10}
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            logger.warning("AC server %s status unavailable: %s", server_id, exc)
            data = {"id": server_id, "active": False, "track": None, "sessionType": None,
                    "clients": None, "capacity": None, "updated": None, "retryAt": time() + 5}
        _server_cache[server_id] = data
        try:
            if _store is not None:
                await _store.set(cache_key, orjson.dumps(data), ex=15)
        except RedisError:
            pass
        return data


@router.get("/servers/{server_id}")
async def server_status(server_id: str, response: Response):
    if server_id not in _server_urls:
        raise HTTPException(404, "Server unavailable")
    response.headers["Cache-Control"] = "no-store"
    data = await server_snapshot(server_id)
    return {key: value for key, value in data.items() if key != "retryAt"}

@router.websocket("/positions")
async def positions(websocket: WebSocket, server_id: Literal["1", "2"] = "1"):
    await websocket.accept()
    origin = urlsplit(_origin)
    scheme = "wss" if origin.scheme == "https" else "ws"
    try:
        url = f"{scheme}://{origin.netloc}/api/race-control?server={int(server_id) - 1}"
        async with websockets.connect(url, open_timeout=8, max_size=UPSTREAM_MAX_MESSAGE) as upstream:
            async for raw in upstream:
                event = orjson.loads(raw)
                data = event.get("Message") or {}
                if event.get("EventType") == 200:
                    session = data.get("SessionInfo") or {}
                    await websocket.send_json({"track": session.get("Track"), "layout": session.get("TrackConfig") or ""})
                elif event.get("EventType") == 50:
                    break
                elif event.get("EventType") == 53:
                    pos = data.get("Pos") or {}
                    x, z = pos.get("X"), pos.get("Z")
                    if isinstance(x, (int, float)) and isinstance(z, (int, float)) and math.isfinite(x) and math.isfinite(z):
                        update = {"slot": data.get("CarID"), "x": x, "z": z}
                        # Where the car is on its lap (0..1 along the track) and
                        # when this update arrived: the page times mini sectors
                        # from these. The time is taken here, next to the source,
                        # so the hop to the browser does not blur it.
                        spline = data.get("NormalisedSplinePos")
                        if isinstance(spline, (int, float)) and not isinstance(spline, bool) and math.isfinite(spline):
                            update["s"] = round(min(max(float(spline), 0.0), 1.0), 6)
                            update["t"] = round(time() * 1000)
                        await websocket.send_json(update)
    except WebSocketDisconnect:
        pass
    except (websockets.exceptions.WebSocketException, OSError, ValueError, TypeError, KeyError) as exc:
        logger.warning("Live positions of server %s stopped: %s", server_id, exc)
    finally:
        try:
            await websocket.close()
        except RuntimeError:
            pass


def splits(values):
    values = values or {}
    return [(values.get(str(i)) or {}).get("SplitTime", 0) / 1_000_000 for i in range(3)]


# Mini sectors, as on F1 timing screens: each sector is cut into this many
# equal stretches of track, and the page colours each stretch of a lap by how
# it compares with the driver's and the session's best.
MINI_PER_SECTOR = 8


def lap_profile(car):
    """Points (share of the lap, ms into the lap) of a car's best lap.

    The server manager keeps the best lap as time-in-lap at fixed steps along
    the track (BestLapMiniSectors, 500 of them). Its time unit is not
    documented, so it is read against the lap time: the last step lands next
    to the lap time in ms, µs or ns.
    """
    best = (car.get("BestLap") or 0) / 1_000_000
    profile = car.get("BestLapMiniSectors")
    if not (best > 0) or not isinstance(profile, list) or len(profile) < 10:
        return None
    raw = [item.get("TimeInLap") if isinstance(item, dict) else None for item in profile]
    known = [value for value in raw if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0]
    if len(known) < len(raw) * 0.6:
        return None
    ratio = max(known) / best
    unit = min((1.0, 1e3, 1e6), key=lambda scale: abs(math.log10(ratio / scale)))
    steps = len(raw)
    points = [(0.0, 0.0)]
    for index, value in enumerate(raw):
        if index and isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            ms = value / unit
            if ms > points[-1][1] and ms < best:
                points.append((index / steps, ms))
    points.append((1.0, best))
    return points


def time_at(points, share):
    """ms into the lap at a share of the lap, between the profile's points."""
    for (s0, t0), (s1, t1) in zip(points, points[1:]):
        if share <= s1:
            return t0 + (t1 - t0) * ((share - s0) / (s1 - s0) if s1 > s0 else 0)
    return points[-1][1]


def share_at(points, ms):
    """Share of the lap at a time into it: where a sector line lies."""
    for (s0, t0), (s1, t1) in zip(points, points[1:]):
        if ms <= t1:
            return s0 + (s1 - s0) * ((ms - t0) / (t1 - t0) if t1 > t0 else 0)
    return 1.0


def mini_bounds(cars):
    """Where the mini sectors start and end, as shares of the lap.

    The sector lines are found on the best lap the server knows (its profile
    and its sector times); without one the lap is cut in thirds.
    """
    lines = [1 / 3, 2 / 3]
    reference = min((car for car in cars if car.get("profile")), key=lambda car: car["best"], default=None)
    if reference:
        first, second, _ = reference["bestSectors"]
        if first > 0 and second > 0:
            found = [share_at(reference["profile"], first), share_at(reference["profile"], first + second)]
            if 0 < found[0] < found[1] < 1:
                lines = found
    edges = [0.0, *lines, 1.0]
    bounds = []
    for start, end in zip(edges, edges[1:]):
        bounds += [start + (end - start) * step / MINI_PER_SECTOR for step in range(MINI_PER_SECTOR)]
    return [round(value, 6) for value in [*bounds, 1.0]]


def mini_times(points, bounds):
    return [round(time_at(points, b) - time_at(points, a)) for a, b in zip(bounds, bounds[1:])]


def public_driver(driver, online):
    info = driver["CarInfo"]
    car = (driver.get("Cars") or {}).get(info.get("CarModel")) or {}
    pos = driver.get("LastPos") or {}
    spline = driver.get("NormalisedSplinePos")
    return {
        "name": info.get("DriverName"), "car": info.get("CarName") or info.get("CarModel"),
        "number": info.get("RaceNumber"),
        "slot": info.get("CarID"), "position": driver.get("Position"), "online": online,
        "laps": driver.get("TotalNumLaps"), "pit": driver.get("IsInPits"),
        "x": pos.get("X"), "z": pos.get("Z"),
        "s": spline if isinstance(spline, (int, float)) and not isinstance(spline, bool) and math.isfinite(spline) else None,
        "last": (car.get("LastLap") or 0) / 1_000_000, "best": (car.get("BestLap") or 0) / 1_000_000,
        "current": splits(car.get("CurrentLapSplits")), "bestSectors": splits(car.get("BestLapSplits")),
        "personalSectors": splits(car.get("BestSplits")),
        "currentSectorFlags": [
            {"session": bool(item.get("IsBest")), "personal": bool(item.get("IsDriversBest")), "cuts": bool(item.get("Cuts"))}
            for item in ((car.get("CurrentLapSplits") or {}).get(str(i)) or {} for i in range(3))
        ],
        "profile": lap_profile(car),
    }


def with_mini_sectors(drivers):
    """Each driver's best lap cut into mini sectors, and the session's best of each.

    The profiles themselves stay on the server; the page gets 24 numbers a
    driver.
    """
    bounds = mini_bounds(drivers)
    session_best = [None] * (len(bounds) - 1)
    for driver in drivers:
        profile = driver.pop("profile", None)
        driver["miniBest"] = mini_times(profile, bounds) if profile else None
        for index, value in enumerate(driver["miniBest"] or []):
            if value > 0 and (session_best[index] is None or value < session_best[index]):
                session_best[index] = value
    return {"bounds": bounds, "perSector": MINI_PER_SECTOR, "best": session_best}


async def refresh(previous, server_id="1"):
    now = time()
    if now < previous.get("retryAt", 0):
        return previous
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(f"{_origin}/api/live-timings/leaderboard.json", params={"server": int(server_id) - 1})
            response.raise_for_status()
            raw = response.json()
        if not raw["Track"]:
            raise ValueError("No active track")
        drivers = [public_driver(d, online) for key, online in (("ConnectedDrivers", True), ("DisconnectedDrivers", False))
                   for d in (raw.get(key) or []) if not d["CarInfo"].get("IsSpectator")]
        minis = with_mini_sectors(drivers)
        session = {"track": raw["Track"], "layout": raw.get("TrackConfig") or "", "name": raw.get("Name"),
                   "air": raw.get("AmbientTemp"), "road": raw.get("RoadTemp"), "weather": raw.get("WeatherGraphics"), "drivers": drivers,
                   "minis": minis,
                   "durationMinutes": raw.get("Time"), "elapsedMs": raw.get("ElapsedMilliseconds"),
                   "waitSeconds": raw.get("WaitTime"), "laps": raw.get("Laps")}
        return {"active": True, "stale": False, "session": session, "updated": time(), "retryAt": time() + 16}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        logger.warning("Live timing update failed: %s", exc)
        session = previous.get("session") if now - previous.get("updated", 0) < 60 else None
        retry_at = now + 5
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
            try:
                retry_at = max(retry_at, float(exc.response.headers.get("x-ratelimit-reset", 0)) + 1)
            except ValueError:
                pass
        if session:
            retry_at = min(retry_at, previous["updated"] + 60)
        return {"active": bool(session), "stale": bool(session), "session": session,
                "updated": previous.get("updated", 0), "retryAt": retry_at}


async def snapshot(server_id="1"):
    cache_key = f"{_cache_key}:{server_id}"
    async with _locks[server_id]:
        local = _local[server_id]
        if time() < local.get("retryAt", 0):
            return local
        if _store is not None:
            try:
                cached = orjson.loads(await _store.get(cache_key) or b"{}")
                if time() < cached.get("retryAt", 0):
                    _local[server_id] = cached
                    return cached
                async with _store.lock(cache_key + ":lock", timeout=15, blocking_timeout=5):
                    cached = orjson.loads(await _store.get(cache_key) or b"{}")
                    local = await refresh(cached or local, server_id)
                    _local[server_id] = local
                    await _store.set(cache_key, orjson.dumps(local), ex=65)
                    return local
            except RedisError:
                pass
        local = await refresh(local, server_id)
        _local[server_id] = local
        return local


@router.get("")
async def timing(response: Response, status_only: bool = False, server_id: Literal["1", "2"] = "1"):
    data = await snapshot(server_id)
    response.headers["Cache-Control"] = "no-store"
    result = {"active": data["active"], "stale": data.get("stale", False), "updated": data["updated"]}
    if not status_only:
        result["session"] = data["session"]
        result["snapshotAgeMs"] = max(0, (time() - data["updated"]) * 1000) if data["updated"] else 0
    return result


@router.get("/map")
async def track_map(response: Response, track: str, layout: str = "", server_id: Literal["1", "2"] = "1"):
    session = (await snapshot(server_id)).get("session") or {}
    if (track, layout) != (session.get("track"), session.get("layout")) or not all(
        re.fullmatch(r"[a-zA-Z0-9_ -]+", part) for part in (track, layout) if part
    ):
        raise HTTPException(404, "Track unavailable")
    key = (server_id, track, layout)
    response.headers["Cache-Control"] = "public, max-age=600"
    if key in _map_cache:
        return _map_cache[key]
    url = f"{_origin}/content/tracks/{track}" + (f"/{layout}" if layout else "")
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            image, ini = await asyncio.gather(client.get(url + "/map.png", params={"server": int(server_id) - 1}), client.get(url + "/data/map.ini", params={"server": int(server_id) - 1}))
        image.raise_for_status()
        ini.raise_for_status()
        if not image.content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid map image")
        parser = configparser.ConfigParser()
        parser.read_string(ini.text.lstrip("\ufeff"))
        params = parser["PARAMETERS"]
        geometry = {k: float(params[k]) for k in ("WIDTH", "HEIGHT", "SCALE_FACTOR", "X_OFFSET", "Z_OFFSET")}
        geometry["PADDING"] = params.getfloat("PADDING", 0)
        if not all(map(math.isfinite, geometry.values())) or min(geometry[k] for k in ("WIDTH", "HEIGHT", "SCALE_FACTOR")) <= 0:
            raise ValueError("Invalid map geometry")
        data = {"geometry": geometry, "image": "data:image/png;base64," + base64.b64encode(image.content).decode()}
    except (httpx.HTTPError, ValueError, KeyError, configparser.Error):
        raise HTTPException(404, "Track map unavailable")
    for old_key in [k for k in _map_cache if k[0] == server_id]:
        del _map_cache[old_key]
    _map_cache[key] = data
    return data


@router.get("/track-info")
async def track_info(response: Response, track: str, layout: str = "", server_id: Literal["1", "2"] = "1"):
    session = (await snapshot(server_id)).get("session") or {}
    if (track, layout) != (session.get("track"), session.get("layout")) or not all(
        re.fullmatch(r"[a-zA-Z0-9_ -]+", part) for part in (track, layout) if part
    ):
        raise HTTPException(404, "Track unavailable")
    key = (server_id, track, layout)
    response.headers["Cache-Control"] = "public, max-age=600"
    if key in _track_info_cache:
        return _track_info_cache[key]
    base = f"{_origin}/content/tracks/{track}/ui"
    paths = ([f"{base}/{layout}/ui_track.json"] if layout else []) + [f"{base}/ui_track.json"]
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            for path in paths:
                result = await client.get(path, params={"server": int(server_id) - 1})
                if result.status_code != 200:
                    continue
                metadata = result.json()
                if not isinstance(metadata, dict):
                    continue
                data = {field: str(metadata.get(field) or "").strip()[:120] for field in ("city", "region", "country")}
                if any(data.values()):
                    for old_key in [k for k in _track_info_cache if k[0] == server_id]:
                        del _track_info_cache[old_key]
                    _track_info_cache[key] = data
                    return data
    except (httpx.HTTPError, ValueError, TypeError):
        pass
    return {"city": "", "region": "", "country": ""}
