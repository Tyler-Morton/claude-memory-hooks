import json
import os
import shutil

import pytest

from memory_hooks import export_chat, link_days

EXAMPLE = os.path.join(os.path.dirname(__file__), '..', 'example-vault')


@pytest.fixture
def vault(tmp_path, monkeypatch):
    dst = tmp_path / 'vault'
    shutil.copytree(EXAMPLE, dst)
    monkeypatch.setenv('MEMORY_VAULT', str(dst))
    monkeypatch.setenv('MEMORY_TZ', 'America/Denver')
    monkeypatch.setenv('MEMORY_USER', 'Sam')
    monkeypatch.delenv('MEMORY_SESSIONS', raising=False)
    return dst


def line(kind, text, ts='2026-02-01T17:00:00Z', **extra):
    return json.dumps({'type': kind, 'timestamp': ts, 'message': {'content': text}, **extra})


def test_parse_keeps_typed_text_and_drops_tool_noise():
    lines = [
        line('user', 'hello <system-reminder>secret</system-reminder>'),
        line('user', '<tool_result>ignored</tool_result>'),
        line('assistant', [{'type': 'text', 'text': 'hi back'}, {'type': 'tool_use', 'name': 'Bash'}]),
        line('user', 'meta', isMeta=True),
        'not json',
    ]
    days = export_chat.parse(lines, tz=__import__('zoneinfo').ZoneInfo('UTC'), user='Sam')
    msgs = days['2026-02-01']
    assert len(msgs) == 2
    assert 'secret' not in msgs[0] and '**Sam**' in msgs[0]
    assert 'hi back' in msgs[1] and 'Bash' not in msgs[1]


def test_day_uses_local_time_zone(vault):
    # 03:00 UTC on Feb 2 is still Feb 1 in Denver
    days = export_chat.parse([line('user', 'late night', ts='2026-02-02T03:00:00Z')])
    assert list(days) == ['2026-02-01']


def test_hook_export_appends_only_new_lines(vault, tmp_path):
    transcript = tmp_path / 'session.jsonl'
    transcript.write_text(line('user', 'first') + '\n')
    event = {'transcript_path': str(transcript), 'session_id': 'abc'}
    os.makedirs(export_chat.out_dir(), exist_ok=True)
    export_chat.hook_export(event)
    with open(transcript, 'a') as f:
        f.write(line('assistant', 'second') + '\n' + '{"half": ')  # last line still being written
    export_chat.hook_export(event)
    text = (vault / 'raw' / 'chat' / '2026-02-01.md').read_text()
    assert text.count('first') == 1 and text.count('second') == 1
    assert text.startswith('---\ndate: 2026-02-01')


def test_link_day_adds_block_once(vault):
    day = vault / 'raw' / 'chat' / '2026-01-05.md'
    cnotes = link_days.compiled_notes()
    assert link_days.link_day(str(day), cnotes) == ['Garden App']  # Jane is mentioned only once
    first = day.read_text()
    link_days.link_day(str(day), cnotes)
    assert day.read_text() == first  # re-running is a no-op
    assert first.count(link_days.START) == 1


def test_month_notes_are_written(vault):
    link_days.main(['--quiet'])
    month = (vault / 'wiki' / 'timeline' / 'January 2026.md').read_text()
    assert '[[2026-01-05]]' in month
