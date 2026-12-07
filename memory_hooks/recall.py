"""UserPromptSubmit hook: when your message mentions something the vault has a note on, hand Claude that note.

No trigger phrase needed. Each note in wiki/ and outputs/ matches on its title, plus any regexes listed under
`triggers:` in its frontmatter (case-insensitive). Up to MAX_NOTES matching notes are injected, longest match first.

    ---
    triggers:
      - 'moody'
      - 'sanjay'
    ---
    # Moody's
    ...
"""
import json
import os
import re
import sys

from memory_hooks import config

MAX_NOTES = 3
MAX_CHARS = 1800
FOLDERS = ('wiki', 'outputs')
_LIST_ITEM = re.compile(r"^\s+-\s*['\"]?(.*?)['\"]?\s*$")


def frontmatter(text):
    m = re.match(r'---\n(.*?)\n---\n', text, flags=re.S)
    return m.group(1) if m else ''


def frontmatter_list(text, key):
    """Return the YAML list under `key:` in the frontmatter (simple `- item` lines only)."""
    block = re.search(rf'^{key}:\s*\n((?:\s+-\s.*\n?)+)', frontmatter(text), flags=re.M)
    if not block:
        return []
    return [_LIST_ITEM.sub(r'\1', line) for line in block.group(1).splitlines() if line.strip()]


def triggers_for(title, text):
    return [r'\b' + re.escape(title.lower()) + r'\b'] + frontmatter_list(text, 'triggers')


def notes(vault=None):
    vault = vault or config.vault()
    for folder in FOLDERS:
        for root, _, files in os.walk(os.path.join(vault, folder)):
            for name in sorted(files):
                if name.endswith('.md'):
                    path = os.path.join(root, name)
                    with open(path, errors='ignore') as f:
                        yield name[:-3], path, f.read()


def match(prompt, vault=None, limit=MAX_NOTES):
    """Notes whose title or triggers appear in `prompt`, best (longest) match first."""
    hits = []
    for title, path, text in notes(vault):
        for pat in triggers_for(title, text):
            try:
                m = re.search(pat, prompt, flags=re.I)
            except re.error:
                continue  # a bad regex in one note shouldn't break recall for the rest
            if m:
                hits.append((len(m.group(0)), title, path, text))
                break
    hits.sort(key=lambda h: (-h[0], h[1]))
    return hits[:limit]


def build_context(prompt, vault=None):
    vault = vault or config.vault()
    parts = [f"Memory vault: {vault}. If this message adds or changes a fact about a person, deadline or "
             "project, update the matching note before finishing."]
    for _, title, path, text in match(prompt, vault):
        body = text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + '\n…(truncated, read the file for the rest)'
        parts.append(f'--- Vault note: {title} ({os.path.relpath(path, vault)}) ---\n{body}')
    return '\n\n'.join(parts)


def main():
    event = json.load(sys.stdin)
    if not config.session_allowed(event.get('session_id')):
        return
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit',
                                             'additionalContext': build_context(event.get('prompt', ''))}}))


if __name__ == '__main__':
    main()
