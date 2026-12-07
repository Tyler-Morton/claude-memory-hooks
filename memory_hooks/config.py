"""Settings shared by every hook, read from environment variables so nothing personal lives in the code.

    MEMORY_VAULT     folder that holds wiki/, outputs/ and raw/   (default: ~/MemoryVault)
    MEMORY_SESSIONS  comma-separated Claude Code session id prefixes to act on (default: every session)
    MEMORY_TZ        time zone for chat-log day files              (default: UTC)
    MEMORY_USER      name used for your messages in the chat log   (default: User)
"""
import os
from zoneinfo import ZoneInfo


def vault():
    return os.path.abspath(os.path.expanduser(os.environ.get('MEMORY_VAULT', '~/MemoryVault')))


def sessions():
    raw = os.environ.get('MEMORY_SESSIONS', '').strip()
    return tuple(s.strip() for s in raw.split(',') if s.strip())


def session_allowed(session_id):
    allowed = sessions()
    return not allowed or (session_id or '').startswith(allowed)


def tz():
    return ZoneInfo(os.environ.get('MEMORY_TZ', 'UTC'))


def user_name():
    return os.environ.get('MEMORY_USER', 'User')
