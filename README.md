# claude-memory-hooks

Long-term memory for [Claude Code](https://claude.com/claude-code), built from plain Markdown notes and two hooks.

Claude Code forgets everything between sessions, and long sessions get summarized. I wanted my agent to just
*know* the people, deadlines and projects I talk about without me pasting context every time. These hooks do that:

1. **Recall** (before every message): scans my vault for notes whose title or trigger patterns appear in what I
   typed, and injects up to 3 of them into Claude's context.
2. **Export** (after every reply): appends the conversation to a daily chat log, so nothing is lost when the
   session is summarized.
3. **Link**: tags each chat day with the notes it talked about, so the vault's graph (e.g. in Obsidian) shows which
   topics each day touched.

No embeddings or vector database: notes are matched with regexes the note itself declares, so recall is fast,
predictable, and easy to debug. When the agent learns something new, it updates the note, and the next session
gets the new fact.

## How it works

```
you type a message
      │
      ▼
UserPromptSubmit hook ── recall.py ── matches titles + `triggers:` regexes in wiki/ and outputs/
      │                                 → injects the top 3 notes as additionalContext
      ▼
Claude answers (and updates notes when facts change)
      │
      ▼
Stop hook ── export_chat.py ── appends new messages to raw/chat/YYYY-MM-DD.md
         └── link_days.py   ── adds a **Topics:** block to each day + monthly timeline notes
```

## Vault layout

```
MemoryVault/
├── wiki/       one note per person, project or topic (Claude keeps these current)
├── outputs/    drafts and write-ups Claude produced
└── raw/chat/   the daily chat log (written by the export hook)
```

A note opts into recall with a `triggers:` list in its frontmatter. The title always matches too.

```markdown
---
triggers:
  - 'garden'
  - 'watering schedule'
---
# Garden App
...
```

See [`example-vault/`](example-vault) for a tiny working example.

## Setup

```bash
git clone https://github.com/Tyler-Morton/claude-memory-hooks.git ~/claude-memory-hooks
```

Add the hooks to `~/.claude/settings.json` (or a project's `.claude/settings.local.json`):

```json
{
  "env": {
    "MEMORY_VAULT": "~/MemoryVault",
    "MEMORY_TZ": "America/Denver",
    "MEMORY_USER": "Me"
  },
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [{ "type": "command", "timeout": 10,
                    "command": "cd ~/claude-memory-hooks && python3 -m memory_hooks.recall" }] }
    ],
    "Stop": [
      { "hooks": [{ "type": "command", "timeout": 60, "async": true,
                    "command": "cd ~/claude-memory-hooks && python3 -m memory_hooks.export_chat --hook && python3 -m memory_hooks.link_days --quiet" }] }
    ]
  }
}
```

Then tell Claude about the vault once (for example in your `CLAUDE.md`): *"When I mention a person, deadline or
project, update its note in the vault. Give new notes `triggers:` so they get recalled."*

| Variable | Default | What it does |
|---|---|---|
| `MEMORY_VAULT` | `~/MemoryVault` | Where the vault lives |
| `MEMORY_SESSIONS` | *(all)* | Comma-separated session id prefixes to act on, if you only want one chat to build memory |
| `MEMORY_TZ` | `UTC` | Time zone used to split the chat log into days |
| `MEMORY_USER` | `User` | Your name in the chat log |

To backfill a vault from an existing session:

```bash
python3 -m memory_hooks.export_chat ~/.claude/projects/<project>/<session-id>.jsonl
python3 -m memory_hooks.link_days
```

## What I learned

- **Simple matching beats clever matching here.** Every recall is explainable: the note was injected because its
  trigger matched these words. When recall is wrong, I fix one regex instead of re-tuning an embedding.
- **Broad triggers are noisy.** A class note that triggers on `exam` is right for recall but wrong for linking, so
  notes can declare a narrower `links:` list for the day linker.
- **Memory needs a write path, not just a read path.** Injecting notes is half of it; the instruction to update
  notes when facts change is what keeps them from going stale.
- **Hooks must never break the session.** A bad regex in one note is skipped, the export reads only complete
  transcript lines, and every script is safe to re-run.

## Tests

```bash
python3 -m pytest
```

Python 3.10+, standard library only (pytest for the tests).

## License

MIT
