"""
Background Task System
=======================
Simple async task queue for background operations.
Supports in-process asyncio tasks (dev) and can be extended to Redis queues (production).
Only active when ENABLE_BACKGROUND_TASKS = True in app_features.py.
"""

import asyncio
from typing import Any, Callable, Optional
from datetime import datetime, timezone

from app.utils.logging import get_logger

logger = get_logger("tasks")


class TaskQueue:
    """
    Simple async background task queue.
    Tasks are fire-and-forget — they run in the event loop without blocking the response.
    """

    def __init__(self):
        self._tasks: dict[str, Callable] = {}
        self._running: set[asyncio.Task] = set()

    def register(self, name: str, func: Callable):
        """Register a task function by name."""
        self._tasks[name] = func
        logger.info(f"Registered background task: {name}")

    async def enqueue(self, name: str, *args, **kwargs) -> Optional[str]:
        """
        Enqueue a task to run in the background.
        Returns a task ID for tracking, or None if the task isn't registered.
        """
        func = self._tasks.get(name)
        if func is None:
            logger.warning(f"Task not found: {name}")
            return None

        task_id = f"{name}_{datetime.now(timezone.utc).timestamp()}"

        async def _run():
            try:
                logger.info(f"Starting task: {name} ({task_id})")
                await func(*args, **kwargs)
                logger.info(f"Completed task: {name} ({task_id})")
            except Exception as e:
                logger.error(f"Task failed: {name} ({task_id}): {e}", exc_info=True)

        task = asyncio.create_task(_run())
        self._running.add(task)
        task.add_done_callback(self._running.discard)

        return task_id

    @property
    def pending_count(self) -> int:
        return len(self._running)


# Module-level task queue singleton
task_queue = TaskQueue()


def init_background_tasks():
    """
    Initialize background tasks from application_variables/app_tasks.py.
    Called during app startup when background tasks are enabled.
    """
    try:
        from application_variables.app_tasks import REGISTERED_TASKS
        for name, func in REGISTERED_TASKS.items():
            task_queue.register(name, func)
        logger.info(f"Loaded {len(REGISTERED_TASKS)} background task(s)")
    except ImportError:
        logger.warning("No app_tasks.py found in application_variables/")
