#!/usr/bin/env python3
"""Check that an alert raised during a network outage is still delivered.

Uses the real AlertManager, app routing and TelegramBot.send_message with a fake
Telegram connection and a temporary database. Needs the [telegram] extra.
"""

import asyncio
import logging
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
logging.disable(logging.CRITICAL)

from telegram.error import BadRequest, NetworkError  # noqa: E402

from hutwatch.alerts import AlertInputs, AlertManager  # noqa: E402
from hutwatch.app import HutWatchApp  # noqa: E402
from hutwatch.db import Database  # noqa: E402
from hutwatch.i18n import init_lang  # noqa: E402
from hutwatch.telegram.bot import TelegramBot  # noqa: E402

MAC = "AA:BB:CC:DD:EE:FF"


class FakeTelegram:
    def __init__(self) -> None:
        self.sent: list[str] = []
        self.online = True
        self.reject_markdown = False
        self.reject_all = False

    async def send_message(self, chat_id, text, parse_mode=None):
        if not self.online:
            raise NetworkError("offline")
        if self.reject_all or (self.reject_markdown and parse_mode):
            raise BadRequest("can't parse entities")
        self.sent.append(text)


def make_app(db: Database, tg: FakeTelegram) -> HutWatchApp:
    app = HutWatchApp.__new__(HutWatchApp)
    bot = TelegramBot.__new__(TelegramBot)
    bot._app = SimpleNamespace(bot=tg)
    bot._tg_config = SimpleNamespace(chat_id=1)
    app._bot, app._tui = bot, None
    try:
        from hutwatch.outbox import AlertOutbox
        app._outbox = AlertOutbox(db, bot.send_message)
    except ImportError:
        app._outbox = None  # code from before the outbox
    return app


async def main() -> list[str]:
    init_lang("fi")
    failures: list[str] = []

    def check(ok: bool, what: str) -> None:
        print(("ok    " if ok else "FAIL  ") + what)
        if not ok:
            failures.append(what)

    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "test.db")
        db.connect()
        alerts, tg = AlertManager(db), FakeTelegram()
        alerts.set_alert(MAC, "temp_low", 5.0, notify_recovery=True)
        app = make_app(db, tg)

        async def measure(temp: float) -> None:
            await app._emit_alerts(alerts.check(AlertInputs(
                readings={MAC: SimpleNamespace(temperature=temp)},
                device_names={MAC: "Mokki"},
            )))

        async def retry() -> None:
            if app._outbox:
                await app._outbox.flush()

        await measure(10.0)
        tg.online = False
        await measure(2.0)
        await measure(1.5)
        await retry()
        check(tg.sent == [], "nothing is sent while offline")

        app = make_app(db, tg)  # restart during the outage
        tg.online = True
        await measure(1.0)
        await retry()
        check(len(tg.sent) == 1 and "2.0" in tg.sent[0],
              "the freeze alert arrives once after the outage and a restart")

        if app._outbox:
            tg.sent.clear()
            tg.online = False
            await measure(8.0)
            await measure(3.0)
            app._outbox._queue[0]["at"] = (
                datetime.now() - timedelta(hours=3)).isoformat()
            tg.online = True
            await retry()
            check(len(tg.sent) == 2 and "viivästyi" in tg.sent[0]
                  and "viivästyi" not in tg.sent[1],
                  "recovery and new alert keep their order; the late one says so")

            tg.sent.clear()
            tg.reject_markdown = True
            await app._outbox.deliver("odd _name")
            check(tg.sent == ["odd _name"], "broken Markdown is sent as plain text")
            tg.reject_all = True
            await app._outbox.deliver("rejected")
            check(app._outbox.pending == 0, "a rejected message does not block the queue")

            tg.reject_all = tg.reject_markdown = False
            app._bot._app = None  # bot is restarting
            await app._outbox.deliver("during restart")
            check(app._outbox.pending == 1, "a message waits while the bot restarts")

            db.set_setting("alert_outbox", "{broken")
            check(make_app(db, tg)._outbox.pending == 0, "an unreadable queue is ignored")
    return failures


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
