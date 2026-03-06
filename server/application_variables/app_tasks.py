"""
App Tasks
==========
Background task definitions for your application.
Only loaded when ENABLE_BACKGROUND_TASKS = True in app_features.py.

┌─────────────────────────────────────────────────────────┐
│  DEFINE YOUR BACKGROUND TASKS HERE                      │
└─────────────────────────────────────────────────────────┘

Tasks are async functions that run outside the request/response cycle.
Use them for: email sending, notifications, data processing, cleanup jobs.

Example:
    async def send_welcome_email(user_email: str, username: str):
        '''Send a welcome email after registration.'''
        # Your email sending logic here
        pass

    async def cleanup_expired_tokens():
        '''Periodic task to remove expired refresh tokens.'''
        pass
"""

from typing import Callable


# ── Task Registry ─────────────────────────────────────────────────────
# Register tasks that should be available to the background task system.
# Key = task name, Value = async callable

REGISTERED_TASKS: dict[str, Callable] = {
    # "send_welcome_email": send_welcome_email,
    # "cleanup_expired_tokens": cleanup_expired_tokens,
}

# ── Scheduled Tasks (cron-like) ───────────────────────────────────────
# Tasks that run on a schedule. Format: (task_name, cron_expression)
# Cron format: "minute hour day_of_month month day_of_week"

SCHEDULED_TASKS: list[tuple[str, str]] = [
    # ("cleanup_expired_tokens", "0 */6 * * *"),  # Every 6 hours
]
