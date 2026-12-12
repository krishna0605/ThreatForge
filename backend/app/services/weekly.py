"""Sends the weekly summary on Monday mornings to everyone who asked for it.

No separate timer is needed: every scan worker looks a few times per hour whether it is time.
Redis remembers who got the summary, so several workers or a restart never send it twice.
"""
import logging
import threading
import time
from datetime import datetime, timezone

from ..supabase_client import supabase
from . import notifications

logger = logging.getLogger('threatforge.weekly')

MONDAY, FROM_HOUR = 0, 3  # 03:00 UTC is 08:30 in India
LOOK_EVERY_SECONDS = 600
SENT = 'threatforge:weekly:'
REMEMBER_SECONDS = 8 * 86400
PAUSE_SECONDS = 0.6  # the email service takes two emails per second


def is_due(now: datetime) -> bool:
    return now.weekday() == MONDAY and now.hour >= FROM_HOUR


def send_summaries(redis_client, now: datetime) -> int:
    """Email everyone who did not get the summary of this week yet. Returns how many were sent."""
    if not is_due(now) or not notifications.email_ready():
        return 0
    week = '{}-{}'.format(*now.isocalendar())
    people = supabase.table('notification_preferences').select('user_id') \
        .eq('email_weekly_digest', True).execute().data or []
    sent = 0
    for person in people:
        if not redis_client.set(f"{SENT}{week}:{person['user_id']}", '1', nx=True, ex=REMEMBER_SECONDS):
            continue
        if notifications.send_weekly_digest(person['user_id']):
            sent += 1
            time.sleep(PAUSE_SECONDS)
    if sent:
        logger.info('Sent %d weekly summaries', sent)
    return sent


def keep_sending(app, redis_client, stopped: threading.Event):
    while not stopped.wait(LOOK_EVERY_SECONDS):
        try:
            with app.app_context():
                send_summaries(redis_client, datetime.now(timezone.utc))
        except Exception:
            logger.exception('Could not send the weekly summaries')
