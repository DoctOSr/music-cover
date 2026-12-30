#!/usr/bin/env python3
"""v0.2.6 i18n coverage helper: report Chinese UI strings that are NOT wrapped in t()/tm().

Usage:
  python3 scripts/check_i18n.py                # all web/src files
  python3 scripts/check_i18n.py web/src/components/MixWorkbench.vue ...
Exit code 0 when clean, 1 when unwrapped CJK text is found.

Notes:
- Comments and the English dictionaries (web/src/lib/locales/en/*) are ignored.
- t('...') / tm('...') / t("...") / tm("...") / t(`...`) / tm(`...`) calls are treated as translated
  (their Chinese source keys are removed before scanning).
- A tiny allowlist covers the native language names (简体中文 / English) in LANG_OPTIONS.
"""
from __future__ import annotations
import glob
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r'[\u4e00-\u9fff]')
ALLOW = ("简体中文",)


def strip_comments(s: str) -> str:
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    s = re.sub(r'(?m)(^|\s)//[^\n]*$', r'\1', s)
    return s


def remove_translated_calls(s: str) -> str:
    """Blank out the first string argument of t(...) / tm(...) calls (keeps line numbers)."""
    pat = re.compile(r"\b(?:t|tm)\(\s*(['\"`])((?:\\.|(?!\1).)*?)\1", re.S)
    def repl(m: re.Match) -> str:
        return ' ' * (len(m.group(0))) if not re.search(r'[\u4e00-\u9fff]', m.group(2)) else 'T(' + ' ' * (len(m.group(0)) - 3) + ')'
    return pat.sub(repl, s)


def scan_text(text: str, *, label: str, base_line: int = 1) -> list[tuple[str, int, str]]:
    out = []
    for i, line in enumerate(text.splitlines()):
        if not CJK.search(line):
            continue
        # Heuristic lines that match Chinese words in raw log text (classification, not UI copy).
        if '.test(line)' in line or re.match(r'^\s*\[/', line):
            continue
        s = line
        for a in ALLOW:
            s = s.replace(a, '')
        if not CJK.search(s):
            continue
        # strip t()/tm() Chinese arguments that may remain
        s2 = remove_translated_calls(s)
        if not CJK.search(s2):
            continue
        out.append((label, base_line + i, line.strip()[:160]))
    return out


def scan_file(path: Path) -> list[tuple[str, int, str]]:
    raw = path.read_text(encoding='utf-8')
    out: list[tuple[str, int, str]] = []
    if path.suffix == '.vue':
        tpl = re.search(r'<template>(.*)</template>', raw, re.S)
        scr = re.search(r'<script[^>]*>(.*?)</script>', raw, re.S)
        if tpl:
            body = strip_comments(tpl.group(1))
            base = raw[: tpl.start(1)].count('\n') + 1
            # remove {{ t('...') }} / :prop="t('...')" wrapped calls before scanning
            body = remove_translated_calls(body)
            out += scan_text(body, label='template', base_line=base)
        if scr:
            body = strip_comments(scr.group(1))
            base = raw[: scr.start(1)].count('\n') + 1
            body = remove_translated_calls(body)
            out += scan_text(body, label='script', base_line=base)
    elif path.suffix in ('.ts', '.js', '.mjs'):
        body = strip_comments(raw)
        body = remove_translated_calls(body)
        out += scan_text(body, label='ts', base_line=1)
    return out


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith('-')]
    if args:
        files = [Path(a) if Path(a).is_absolute() else ROOT / a for a in args]
    else:
        files = [Path(p) for p in sorted(glob.glob(str(ROOT / 'web/src/**/*.vue'), recursive=True) + glob.glob(str(ROOT / 'web/src/**/*.ts'), recursive=True))]
    skip = ('/locales/en/', '/lib/i18n.ts', '/dev-main.ts', '/web/mock-bridge.ts')
    files = [f for f in files if not any(s in str(f).replace('\\', '/') for s in skip)]
    total = 0
    for f in files:
        if not f.is_file():
            continue
        hits = scan_file(f)
        if hits:
            total += len(hits)
            rel = f.relative_to(ROOT) if str(f).startswith(str(ROOT)) else f
            print(f'\n== {rel} ({len(hits)} unwrapped CJK lines) ==')
            for label, ln, txt in hits[:80]:
                print(f'  {label}:{ln}: {txt}')
            if len(hits) > 80:
                print(f'  ... {len(hits) - 80} more')
    print(f'\nTOTAL unwrapped CJK lines: {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
