"""The live stream must hear about the tick that delivers the last order."""

import asyncio
from contextlib import suppress

from twiggy import main, tools


def test_final_delivery_is_announced(monkeypatch):
    ticks = iter([True, False])
    monkeypatch.setattr(main, "advance", lambda: next(ticks, False))
    monkeypatch.setattr(tools.Activity, "version", 0)

    async def scenario():
        task = asyncio.create_task(main.simulator())
        await asyncio.sleep(2.5)
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
    assert tools.Activity.version == 2
