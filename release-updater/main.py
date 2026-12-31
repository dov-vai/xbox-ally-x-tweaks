import asyncio

import decky
from release_updater import UpdaterError
from release_updater.updater import Updater

# How often to see whether the daily check is due. Short, because the device sleeps a lot.
TICK = 30 * 60


class Plugin:
    async def _main(self):
        self.updater = Updater(
            decky.DECKY_HOME, decky.DECKY_PLUGIN_SETTINGS_DIR, decky.DECKY_PLUGIN_RUNTIME_DIR, decky.logger
        )
        self.updater.clean()
        await asyncio.to_thread(self.updater.reconcile, True)
        self.loop = asyncio.create_task(self._daily())

    async def _unload(self):
        if hasattr(self, "loop"):
            self.loop.cancel()

    async def _daily(self):
        await asyncio.sleep(30)  # let the network come up
        if self.updater.unread():
            await self._run(self.updater.read_list)
        while True:
            if self.updater.due():
                await self._run(self.updater.check)
            await asyncio.sleep(TICK)

    async def _run(self, action, *args):
        try:
            return {"ok": True, "result": await asyncio.to_thread(action, *args)}
        except UpdaterError as e:
            return {"ok": False, "error": str(e)}
        except Exception:
            decky.logger.exception("Unexpected error")
            return {"ok": False, "error": "Something went wrong. See the plugin's log."}
        finally:
            await decky.emit("changed")

    async def get_state(self):
        return self.updater.state()

    async def take_notices(self):
        return self.updater.take_notices()

    async def get_suggestions(self):
        return await asyncio.to_thread(self.updater.suggestions)

    async def check(self):
        return await self._run(self.updater.check)

    async def add(self, repo):
        return await self._run(self.updater.add, repo)

    async def remove(self, source_id):
        return await self._run(self.updater.remove, source_id)

    async def update(self, source_id, force=False):
        return await self._run(self.updater.update, source_id, force)

    async def update_all(self):
        return await self._run(self.updater.update_all)

    async def rollback(self, source_id):
        return await self._run(self.updater.rollback, source_id)

    async def set_option(self, source_id, option, value):
        return await self._run(self.updater.set_option, source_id, option, value)

    async def reconcile(self):
        return await self._run(self.updater.reconcile)
