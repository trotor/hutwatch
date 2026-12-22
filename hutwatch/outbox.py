"""Persistent queue for Telegram notifications that must not get lost."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import TYPE_CHECKING, Awaitable, Callable

from .i18n import t

if TYPE_CHECKING:
    from .db import Database

logger = logging.getLogger(__name__)

SETTING_KEY = "alert_outbox"
RETRY_INTERVAL = 60  # seconds between delivery attempts
LATE_AFTER = 120  # seconds after which a message states when it was raised
MAX_QUEUED = 100  # oldest messages are dropped beyond this


class AlertOutbox:
    """Delivers notifications in order and keeps them until they are sent.

    Alert state changes only once per threshold crossing, so a message lost to a
    network outage would never be repeated. Each message is therefore written to
    the settings table before the first attempt and removed after a delivery.
    A crash between the two can repeat a message, but cannot lose one.
    """

    def __init__(
        self, db: "Database", send: Callable[[str], Awaitable[bool]],
    ) -> None:
        self._db = db
        self._send = send  # returns False when the message should be retried
        self._lock = asyncio.Lock()
        self._queue: list[dict] = self._load()

    @property
    def pending(self) -> int:
        """Number of messages waiting for delivery."""
        return len(self._queue)

    async def deliver(self, text: str) -> None:
        """Queue a message and try to send everything that is waiting."""
        self._queue.append(
            {"text": text, "at": datetime.now().isoformat(timespec="seconds")}
        )
        if len(self._queue) > MAX_QUEUED:
            dropped = len(self._queue) - MAX_QUEUED
            del self._queue[:dropped]
            logger.error("Alert queue full, dropped %d oldest messages", dropped)
        self._save()
        await self.flush()

    async def flush(self) -> None:
        """Send waiting messages, oldest first, until one fails."""
        async with self._lock:
            while self._queue:
                item = self._queue[0]
                try:
                    sent = await self._send(self._render(item))
                except Exception as e:
                    logger.error("Alert delivery failed: %s", e)
                    sent = False
                if not sent:
                    logger.warning(
                        "%d alert message(s) waiting for delivery", len(self._queue),
                    )
                    return
                # The queue may have been trimmed while sending
                if self._queue and self._queue[0] is item:
                    self._queue.pop(0)
                self._save()

    async def run(self) -> None:
        """Retry waiting messages until cancelled."""
        while True:
            await asyncio.sleep(RETRY_INTERVAL)
            try:
                await self.flush()
            except Exception as e:
                logger.error("Alert queue error: %s", e)

    @staticmethod
    def _render(item: dict) -> str:
        """Add the original time to a message that is delivered late."""
        raised = datetime.fromisoformat(item["at"])
        if (datetime.now() - raised).total_seconds() < LATE_AFTER:
            return item["text"]
        return t(
            "alert_delayed", text=item["text"], time=raised.strftime("%d.%m. %H:%M"),
        )

    def _load(self) -> list[dict]:
        raw = self._db.get_setting(SETTING_KEY)
        if not raw:
            return []
        try:
            items = json.loads(raw)
            for item in items:
                datetime.fromisoformat(item["at"])
                item["text"]
            return items
        except (ValueError, TypeError, KeyError) as e:
            logger.error("Ignoring unreadable alert queue: %s", e)
            return []

    def _save(self) -> None:
        try:
            self._db.set_setting(
                SETTING_KEY, json.dumps(self._queue, ensure_ascii=False),
            )
        except Exception as e:
            logger.error("Could not save alert queue: %s", e)
