import asyncio
import gc

from app.services.batch_executor import LoopBoundSemaphore


def test_contended_loop_is_released():
    """A loop that had to wait on the semaphore must not be kept alive by it."""
    limiter = LoopBoundSemaphore(1)
    loop = asyncio.new_event_loop()

    async def contend() -> None:
        started = asyncio.Event()

        async def hold() -> None:
            async with limiter:
                started.set()
                await asyncio.sleep(0)

        async def wait() -> None:
            await started.wait()
            async with limiter:  # waits, which is what used to pin the loop
                pass

        await asyncio.gather(hold(), wait())

    loop.run_until_complete(contend())
    loop.close()
    del loop
    gc.collect()

    assert len(limiter._semaphores) == 0
