"""Link each chat day to the notes it talks about, so Obsidian's graph shows days orbiting their topics.

For every raw/chat/YYYY-MM-DD.md, count matches of each note's title + `triggers:` regexes (the same patterns
recall.py uses). Notes matched at least MIN_HITS times become links in a block under the day's heading:

    <!-- links:start -->
    **Topics:** [[Project X]] · [[Jane Doe]]
    <!-- links:end -->

The block is the only thing this script writes into raw/, and it is rewritten in place, so re-running is safe.
It also regenerates one note per month in wiki/timeline/ listing that month's days.
A note can narrow what counts as a mention with a `links:` list (same format as `triggers:`), for notes whose
recall triggers are too broad to link on.
"""
import calendar
import glob
import os
import re
import sys

from memory_hooks import config
from memory_hooks.recall import frontmatter_list, notes, triggers_for

MIN_HITS = 3
MAX_TOPICS = 8
START, END = '<!-- links:start -->', '<!-- links:end -->'
BLOCK_RE = re.compile(re.escape(START) + r'.*?' + re.escape(END) + r'\n?', flags=re.S)


def compiled_notes(vault=None):
    out = []
    for title, path, text in notes(vault):
        if os.sep + 'timeline' + os.sep in path:
            continue
        narrow = frontmatter_list(text, 'links')
        raw = ([r'\b' + re.escape(title.lower()) + r'\b'] + narrow) if narrow else triggers_for(title, text)
        pats = []
        for p in raw:
            try:
                pats.append(re.compile(p, flags=re.I))
            except re.error:
                pass
        out.append((title, pats))
    return out


def topics_for(body, cnotes, min_hits=MIN_HITS):
    scored = []
    for title, pats in cnotes:
        hits = sum(len(p.findall(body)) for p in pats)
        if hits >= min_hits:
            scored.append((hits, title))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return sorted(t for _, t in scored[:MAX_TOPICS])


def link_day(path, cnotes):
    with open(path, errors='ignore') as f:
        text = f.read()
    body = BLOCK_RE.sub('', text)
    topics = topics_for(body, cnotes)
    new = body
    if topics:
        block = f"{START}\n**Topics:** {' · '.join(f'[[{t}]]' for t in topics)}\n{END}\n"
        m = re.search(r'^# .*\n', body, flags=re.M)
        at = m.end() if m else 0
        new = body[:at] + block + body[at:]
    if new != text:
        with open(path, 'w') as f:
            f.write(new)
    return topics


def write_months(days, vault=None):
    vault = vault or config.vault()
    by_month = {}
    for d in days:
        by_month.setdefault(d[:7], []).append(d)
    for ym, ds in by_month.items():
        y, m = map(int, ym.split('-'))
        name = f'{calendar.month_name[m]} {y}'
        lines = [f'---\ntags: [timeline]\n---\n# {name}\n', f'{len(ds)} chat days.\n']
        lines += [f'- [[{d}]]' for d in ds]
        p = os.path.join(vault, 'wiki', 'timeline', f'{name}.md')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        content = '\n'.join(lines) + '\n'
        if not os.path.exists(p) or open(p).read() != content:
            with open(p, 'w') as f:
                f.write(content)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    vault = config.vault()
    cnotes = compiled_notes(vault)
    paths = sorted(glob.glob(os.path.join(vault, 'raw', 'chat', '2*.md')))
    linked = sum(1 for p in paths if link_day(p, cnotes))
    write_months([os.path.basename(p)[:-3] for p in paths], vault)
    if '--quiet' not in argv:
        print(f'{linked}/{len(paths)} days linked')


if __name__ == '__main__':
    main()
