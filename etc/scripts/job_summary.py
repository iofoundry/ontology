"""Errors and warnings on a GitHub Actions job's summary page.

The hygiene and module IRI checks report problems as workflow annotations
(``::error file=F,line=N,title=T::message``); this groups them by test category (the
annotation's title) under a headline with the counts: a table of the counts per category,
then each category's findings in a collapsed block. It appends that to
``$GITHUB_STEP_SUMMARY`` (nothing is written outside GitHub Actions).
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys

ANNOTATION = re.compile(r'^::(error|warning)(?: (.*?))?::(.*)$')


def parse(line: str) -> dict | None:
    """{level, title, file, line, message} of an error or warning annotation, else None."""
    m = ANNOTATION.match(line.rstrip('\n'))
    if not m:
        return None
    props = dict(p.split('=', 1) for p in (m.group(2) or '').split(',') if '=' in p)
    return {'level': m.group(1), 'title': props.get('title', ''), 'file': props.get('file', ''),
            'line': props.get('line', ''), 'message': m.group(3)}


def _cell(text: str) -> str:
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _plural(n: int, word: str) -> str:
    return f'{n} {word}' + ('' if n == 1 else 's')


def section(heading: str, findings: list) -> str:
    """'## ❌ heading: 1 error, 2 warnings', a table of the counts per test category (the
    annotation's title), then each category's findings in a collapsed block, errors first."""
    errors = sum(f['level'] == 'error' for f in findings)
    warnings = len(findings) - errors
    icon = '❌' if errors else ('⚠️' if warnings else '✅')
    out = [f"## {icon} {heading}: {_plural(errors, 'error')}, {_plural(warnings, 'warning')}\n"]
    categories = {}
    for f in findings:
        categories.setdefault(f['title'] or '(no category)', []).append(f)
    counts = {name: (sum(f['level'] == 'error' for f in rows), sum(f['level'] == 'warning' for f in rows))
              for name, rows in categories.items()}
    order = sorted(categories, key=lambda name: (-counts[name][0], -counts[name][1], name.lower()))
    if order:
        out.append('| Category | Errors | Warnings |\n|---|---:|---:|')
        out += [f'| {_cell(name)} | {counts[name][0]} | {counts[name][1]} |' for name in order]
        out.append('')
    for name in order:
        n_err, n_warn = counts[name]
        found = ', '.join(_plural(n, w) for n, w in ((n_err, 'error'), (n_warn, 'warning')) if n)
        out.append(f"<details><summary>{'❌' if n_err else '⚠️'} <b>{_cell(name)}</b>: {found}</summary>\n")
        out.append('| | File | Message |\n|---|---|---|')
        rows = sorted(categories[name], key=lambda f: f['level'] != 'error')
        out += [f"| {'❌' if f['level'] == 'error' else '⚠️'} "
                f"| {_cell(f['file'] + (':' + f['line'] if f.get('line') else ''))} | {_cell(f['message'])} |"
                for f in rows]
        out.append('\n</details>\n')
    return '\n'.join(out) + '\n'


def append(markdown: str) -> None:
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if path:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(markdown)


class _Tee(io.TextIOBase):
    def __init__(self, stream, findings):
        self.stream, self.findings, self.pending = stream, findings, ''

    def write(self, text):
        self.stream.write(text)
        self.pending += text
        *lines, self.pending = self.pending.split('\n')
        self.findings += [f for f in map(parse, lines) if f]
        return len(text)

    def flush(self):
        self.stream.flush()


@contextlib.contextmanager
def recording():
    """Yield a list that collects every error and warning annotation printed meanwhile."""
    findings = []
    tee = _Tee(sys.stdout, findings)
    with contextlib.redirect_stdout(tee):
        yield findings
    if tee.pending:
        findings += [f for f in [parse(tee.pending)] if f]
