"""Export a Claude Code session transcript into raw/chat/YYYY-MM-DD.md (your messages + Claude's replies only).

    python3 -m memory_hooks.export_chat <transcript.jsonl>   full re-export (overwrites day files)
    python3 -m memory_hooks.export_chat --hook               Stop hook: reads hook JSON on stdin, appends new messages

Hook mode remembers how far it got in raw/.export_state.json, so each run only reads what's new.
Tool calls, tool results and system reminders are dropped; only typed or pasted text is kept.
"""
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

from memory_hooks import config


def out_dir():
    return os.path.join(config.vault(), 'raw', 'chat')


def state_path():
    return os.path.join(config.vault(), 'raw', '.export_state.json')


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(x.get('text', '') for x in content if isinstance(x, dict) and x.get('type') == 'text')
    return ''


def parse(lines, tz=None, user=None):
    """Turn transcript lines into {day: [message markdown]}."""
    tz, user = tz or config.tz(), user or config.user_name()
    days = defaultdict(list)
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        kind = d.get('type')
        if kind not in ('user', 'assistant') or d.get('isMeta') or d.get('isCompactSummary'):
            continue
        text = text_of(d.get('message', {}).get('content')).strip()
        if kind == 'user':
            # Skip tool results and system notes; keep what the user typed or pasted.
            if text.startswith('<') and not text.startswith('<pasted_content'):
                continue
            text = re.sub(r'<system-reminder>.*?</system-reminder>', '', text, flags=re.S).strip()
            if text.startswith('Caveat:'):
                continue
        if not text or not d.get('timestamp'):
            continue
        local = datetime.fromisoformat(d['timestamp'].replace('Z', '+00:00')).astimezone(tz)
        who = f'**{user}**' if kind == 'user' else '**Claude**'
        days[local.strftime('%Y-%m-%d')].append(f"### {who} · {local.strftime('%I:%M %p').lstrip('0')}\n\n{text}\n")
    return days


def header(day, session):
    return f"---\ndate: {day}\nsource: Claude Code session {session[:8]}\n---\n# Chat log {day}\n\n"


def load_state():
    p = state_path()
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def save_offset(path, offset):
    state = load_state()
    state[path] = offset
    with open(state_path(), 'w') as f:
        json.dump(state, f)


def full_export(path):
    session = os.path.basename(path).split('.')[0]
    with open(path, errors='ignore') as f:
        days = parse(f)
    for day, msgs in sorted(days.items()):
        with open(os.path.join(out_dir(), f'{day}.md'), 'w') as f:
            f.write(header(day, session) + '\n'.join(msgs))
    save_offset(path, os.path.getsize(path))
    print(f'exported {len(days)} days')


def hook_export(event):
    path, session = event.get('transcript_path'), event.get('session_id', '')
    if not path or not config.session_allowed(session) or not os.path.exists(path):
        return
    start = load_state().get(path, 0)
    with open(path, 'rb') as f:
        f.seek(start)
        chunk = f.read()
    # Only take complete lines; a half-written last line waits for the next run.
    end = chunk.rfind(b'\n') + 1
    if end <= 0:
        return
    days = parse(chunk[:end].decode('utf-8', errors='ignore').splitlines())
    for day, msgs in sorted(days.items()):
        out = os.path.join(out_dir(), f'{day}.md')
        new = not os.path.exists(out)
        with open(out, 'a') as f:
            f.write((header(day, session) if new else '\n') + '\n'.join(msgs))
    save_offset(path, start + end)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    os.makedirs(out_dir(), exist_ok=True)
    if argv == ['--hook']:
        hook_export(json.load(sys.stdin))
    elif len(argv) == 1:
        full_export(os.path.expanduser(argv[0]))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
