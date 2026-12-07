import json
import os
import shutil

import pytest

from memory_hooks import recall

EXAMPLE = os.path.join(os.path.dirname(__file__), '..', 'example-vault')


@pytest.fixture
def vault(tmp_path, monkeypatch):
    dst = tmp_path / 'vault'
    shutil.copytree(EXAMPLE, dst)
    monkeypatch.setenv('MEMORY_VAULT', str(dst))
    monkeypatch.delenv('MEMORY_SESSIONS', raising=False)
    return dst


def titles(hits):
    return [h[1] for h in hits]


def test_title_match_is_case_insensitive(vault):
    assert titles(recall.match('what is left on the GARDEN APP?')) == ['Garden App']


def test_trigger_regex_matches(vault):
    assert 'Jane Doe' in titles(recall.match('should I email jane today'))


def test_word_boundary_blocks_partial_words(vault):
    assert recall.match('janeway is a captain') == []


def test_longest_match_ranks_first(vault):
    hits = recall.match('jane asked about the watering schedule')
    assert titles(hits)[0] == 'Garden App'  # 'watering schedule' is longer than 'jane'


def test_bad_regex_in_one_note_does_not_break_others(vault):
    (vault / 'wiki' / 'Broken.md').write_text("---\ntriggers:\n  - '([unclosed'\n---\n# Broken\n")
    assert 'Garden App' in titles(recall.match('garden'))


def test_limit_caps_notes(vault):
    for i in range(5):
        (vault / 'wiki' / f'Note {i}.md').write_text("---\ntriggers:\n  - 'shared'\n---\n# x\n")
    assert len(recall.match('shared word')) == recall.MAX_NOTES


def test_long_notes_are_truncated(vault):
    (vault / 'wiki' / 'Long.md').write_text('# Long\n' + 'x' * 5000)
    ctx = recall.build_context('long')
    assert 'truncated, read the file for the rest' in ctx


def test_hook_output_shape(vault, monkeypatch, capsys):
    monkeypatch.setattr('sys.stdin', __import__('io').StringIO(json.dumps({'session_id': 'abc', 'prompt': 'garden'})))
    recall.main()
    out = json.loads(capsys.readouterr().out)
    assert out['hookSpecificOutput']['hookEventName'] == 'UserPromptSubmit'
    assert 'Garden App' in out['hookSpecificOutput']['additionalContext']


def test_session_filter_skips_other_sessions(vault, monkeypatch, capsys):
    monkeypatch.setenv('MEMORY_SESSIONS', 'keep-me')
    monkeypatch.setattr('sys.stdin', __import__('io').StringIO(json.dumps({'session_id': 'other', 'prompt': 'garden'})))
    recall.main()
    assert capsys.readouterr().out == ''
