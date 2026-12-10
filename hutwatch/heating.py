"""Read-only status of an optional heating controller with a JSON HTTP API.

The controller is configured with `heating_url` (e.g. http://127.0.0.1:8077). It must serve
`/api/v1/rooms` and `/api/v1/prices`; `/api/v1/car`, `/api/v1/alerts` and `/api/v1/sensors`
are optional.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

import aiohttp

from .i18n import t

logger = logging.getLogger(__name__)

SLOT = timedelta(minutes=15)
TIMEOUT_S = 5
LOST_AFTER = timedelta(hours=3)  # last read older than this = thermostat not answering


async def _get(session: aiohttp.ClientSession, url: str):
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=TIMEOUT_S)) as resp:
        resp.raise_for_status()
        return await resp.json()


async def fetch_heating(base_url: str) -> Optional[dict]:
    """Rooms, prices, car hint, alerts and sensors; None when rooms or prices cannot be read."""
    base = base_url.rstrip("/") + "/api/v1"
    async with aiohttp.ClientSession() as session:
        results = await asyncio.gather(
            _get(session, f"{base}/rooms"),
            _get(session, f"{base}/prices"),
            _get(session, f"{base}/car"),
            _get(session, f"{base}/alerts"),
            _get(session, f"{base}/sensors"),
            return_exceptions=True,
        )
    rooms, prices, car, alerts, sensors = results
    if isinstance(rooms, Exception) or isinstance(prices, Exception):
        logger.warning("Heating status unavailable: %s", type(rooms if isinstance(rooms, Exception) else prices).__name__)
        return None
    return {
        "rooms": rooms,
        "prices": prices,
        "car": None if isinstance(car, Exception) else (car or {}).get("car"),
        "alerts": [] if isinstance(alerts, Exception) else (alerts or {}).get("active", []),
        "sensors": {} if isinstance(sensors, Exception) else (sensors or {}),
    }


def _md(text: str) -> str:
    """Escape Telegram legacy-Markdown control characters in free text."""
    for ch in ("\\", "_", "*", "`", "["):
        text = text.replace(ch, "\\" + ch)
    return text


def _local(iso: str) -> datetime:
    return datetime.fromisoformat(iso).astimezone()


def format_heating(data: dict, now: datetime, site_sensors: Optional[dict] = None) -> str:
    """Telegram message (Markdown) for one heating status; `now` is timezone-aware.

    Rooms whose `settings.site` is set (another place, e.g. a cabin) are listed after the home
    rooms in a section per site. `site_sensors` maps a site name to (name, temp, stale, mac)
    tuples of that site's remote sensors, shown in the same section and left out of the home
    list (the controller may hear them through a proxy at that site).
    """
    lines = [t("tg_heating_header", time=now.astimezone().strftime("%H:%M"))]

    real = [p for p in data.get("prices", []) if not p.get("forecast")]
    current = next(
        (p for p in real if _local(p["start"]) <= now < _local(p["start"]) + SLOT), None
    )
    ahead = [p for p in real if _local(p["start"]) + SLOT > now]
    if current and ahead:
        low = min(ahead, key=lambda p: p["price_c"])
        lines.append(t(
            "tg_heating_price", now=current["price_c"],
            at=_local(low["start"]).strftime("%H:%M"), low=low["price_c"],
        ))

    sensors = data.get("sensors") or {}
    outdoor = sensors.get("outdoor") or {}
    if outdoor.get("temp_c") is not None:
        lines.append(t("tg_heating_outdoor", temp=outdoor["temp_c"]))

    car = data.get("car")
    if car and car.get("text"):
        lines.append("🚗 " + _md(car["text"]))

    for alert in data.get("alerts", []):
        icon = "🧖 " if _is_cut(alert) else "⚠️ "
        lines.append(icon + _md(alert.get("text", "")))
    cut = any(_is_cut(a) for a in data.get("alerts", []))

    lost = _lost_macs(data.get("alerts", []))
    rooms = sorted(data.get("rooms", []), key=lambda r: r["settings"]["name"])
    home = [r for r in rooms if not r["settings"].get("site")]
    sites: dict = {}
    for r in rooms:
        if r["settings"].get("site"):
            sites.setdefault(r["settings"]["site"], []).append(r)
    by_room, others = _sensors_by_room(sensors.get("sensors") or [], home)
    remote_macs = {
        mac.lower() for items in (site_sensors or {}).values() for *_, mac in items if mac
    }
    others = [s for s in others if _mac_of(s) not in remote_macs]

    lines.append("")
    for room in home:
        room_name = room["settings"]["name"]
        extra = ""
        for s in by_room.get(room["settings"]["mac"], []):
            label = t("tg_heating_sensor_own") if s.get("name") == room_name else _md(s.get("name") or "")
            extra += t("tg_heating_sensor", name=label, temp=s["latest"]["temp_c"]) + _stale(s)
        lines.append(_room_line(room, now, lost, extra, cut))

    if others:
        lines.append("")
        lines.append(t("tg_heating_others"))
        for s in sorted(others, key=lambda s: s.get("name") or ""):
            lines.append(t("tg_heating_other", name=_md(s.get("name") or s.get("id", "")),
                           temp=s["latest"]["temp_c"]) + _stale(s))

    for site in sorted(sites):
        lines.append("")
        lines.append(t("tg_heating_site", name=_md(site)))
        for room in sites[site]:
            lines.append(_room_line(room, now, lost))
        for name, temp, stale, _mac in sorted((site_sensors or {}).get(site, [])):
            lines.append(t("tg_heating_other", name=_md(name), temp=temp)
                         + (t("tg_heating_stale") if stale else ""))
    return "\n".join(lines)


def _room_line(room: dict, now: datetime, lost: set, extra: str = "", cut: bool = False) -> str:
    """One room: icon, temperatures, `extra` (its sensors), then a no-contact note if any.
    `cut`: the controller reports all thermostats without power (an expected state, shown once
    on top), so no per-room no-contact note and no stale heating flame."""
    state = room.get("state") or {}
    rt = state.get("realtime") or {}
    name = _md(room["settings"]["name"])
    no_contact = "" if cut else _no_contact(room, state, now, lost)
    if rt.get("room_temp") is None and rt.get("floor_temp") is None:
        return t("tg_heating_room_no_data", name=name) + extra + no_contact
    if no_contact:
        icon = "📵"
    elif cut:
        icon = "▫️"
    else:
        icon = "🔥" if rt.get("relay_on") else "▫️"
    return t(
        "tg_heating_room",
        icon=icon,
        name=name,
        room=rt.get("room_temp") if rt.get("room_temp") is not None else float("nan"),
        floor=rt.get("floor_temp") if rt.get("floor_temp") is not None else float("nan"),
    ) + extra + no_contact


def _is_cut(alert: dict) -> bool:
    """The controller's 'all thermostats without power' state (kind 'cut:...', key 'devices')."""
    return str(alert.get("kind", "")).startswith("cut:") and alert.get("key") == "devices"


def _lost_macs(alerts: list) -> set:
    """Thermostat MACs that the controller reports as not answering (alert kind 'room:<mac>', key 'devices')."""
    return {
        a["kind"][len("room:"):].lower()
        for a in alerts
        if str(a.get("kind", "")).startswith("room:") and a.get("key") == "devices"
    }


def _no_contact(room: dict, state: dict, now: datetime, lost: set) -> str:
    """' · no contact <age>' when the thermostat is not answering, else ''."""
    at = state.get("at")
    age = (now - _local(at)) if at else None
    flagged = room["settings"].get("mac", "").lower() in lost
    if not flagged and (age is None or age < LOST_AFTER):
        return ""
    if age is None:
        return t("tg_heating_lost", age="?")
    hours = int(age.total_seconds() // 3600)
    text = f"{hours} h" if hours >= 1 else f"{max(1, int(age.total_seconds() // 60))} min"
    return t("tg_heating_lost", age=text)


def site_sensors_from_remote(remote, stale_after_s: int = 3600) -> dict:
    """{site name: [(sensor name, temp, stale, mac)]} from a RemotePoller-like object (may be None)."""
    out: dict = {}
    if remote is None:
        return out
    for site, data in remote.get_all_site_data().items():
        for s in data.sensors:
            if s.temperature is None:
                continue
            stale = (not data.online) or s.age_seconds is None or s.age_seconds > stale_after_s
            out.setdefault(site, []).append((s.name, s.temperature, stale, s.mac))
    return out


def _mac_of(sensor: dict) -> str:
    """MAC of a controller sensor id like 'ruuvi:aa:bb:...' (lowercase; '' when none)."""
    sid = sensor.get("id") or ""
    return sid.split(":", 1)[1].lower() if ":" in sid else ""


def _stale(sensor: dict) -> str:
    return t("tg_heating_stale") if sensor.get("stale") else ""


def _sensors_by_room(sensors: list, rooms: list) -> tuple[dict, list]:
    """Indoor sensors with a reading, grouped under their room: the room the controller links
    them to, else the room with the same name. The rest are returned as others."""
    mac_by_name = {r["settings"]["name"]: r["settings"]["mac"] for r in rooms}
    by_room: dict = {}
    others = []
    for s in sensors:
        if s.get("role") == "outdoor" or (s.get("latest") or {}).get("temp_c") is None:
            continue
        mac = s.get("room") or mac_by_name.get(s.get("name"))
        if mac:
            by_room.setdefault(mac, []).append(s)
        else:
            others.append(s)
    return by_room, others
