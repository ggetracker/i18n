import json, re, sys
from review_lib import REVIEW_DIR, Lint, has_words, locked_keys, paths, values, values_at
from key_context import load

SNIPPET_BEFORE, SNIPPET_AFTER = 25, 45
SELF_EXPLAINING_CHARS = 80
NOTE_SECTIONS = re.compile(r'^## (Registre|Glossaire|Termes)', re.IGNORECASE)


def usage():
    sys.exit('Usage: i18n.sh batch <lang> [--base <git-ref>]   (default base: HEAD)')


def slim_context(context, path, key, text):
    summary = context.summary(path)
    if not summary['count']: return 'not found in the frontend'
    use = summary['uses'][0]
    code = '' if len(text) > SELF_EXPLAINING_CHARS or use['as'] == 'dynamic' else use['code']
    at = code.find(key.split('.')[-1])
    code = code[max(0, at - SNIPPET_BEFORE):at + len(key) + SNIPPET_AFTER] if at >= 0 else code[:SNIPPET_BEFORE + SNIPPET_AFTER]
    line = f"{use['as']}{' composed' if use.get('composed') else ''} {use['at'].rsplit('/', 1)[-1]}" + (f': {code}' if code else '')
    return line + (f' (+{summary["count"] - 1} more)' if summary['count'] > 1 else '')


def glossary_notes(lang):
    notes = REVIEW_DIR / f'{lang}.md'
    if not notes.exists(): return None
    kept, keep = [], False
    for line in notes.read_text(encoding='utf-8').splitlines():
        if line.startswith('## '): keep = bool(NOTE_SECTIONS.match(line))
        if keep and line.strip(): kept.append(line)
    return '\n'.join(kept) + '\n'


def main(argv):
    if not argv or argv[0].startswith('-'): usage()
    lang, base = argv[0], 'HEAD'
    if len(argv) == 3 and argv[1] == '--base': base = argv[2]
    elif len(argv) != 1: usage()
    fr, en, target, fr_before = values('fr'), values('en'), values(lang), values_at(base, 'fr')
    if not fr_before: sys.exit(f'fr.json not found at {base}')
    reason = {k: 'new' for k in fr if k not in fr_before}
    reason |= {k: 'fr-changed' for k in fr if k in fr_before and fr[k] != fr_before[k]}
    locked, lint, context, key_paths = locked_keys(), Lint(lang), load(), paths()
    rows, skipped = [], {'locked': 0, 'no words': 0}
    for key in sorted(reason):
        if key in locked: skipped['locked'] += 1; continue
        if not has_words(fr[key]): skipped['no words'] += 1; continue
        row = {'key': key, 'fr': fr[key]}
        if reason[key] == 'fr-changed': row['fr_was'] = fr_before[key]
        if lang != 'en': row['en'] = en[key]
        row['value'] = target[key]
        flags = lint.flags(target[key])
        if target[key] == fr[key]: flags.append('same as fr')
        if lang != 'en' and target[key] == en[key]: flags.append('same as en')
        if flags: row['flags'] = flags
        if context: row['ctx'] = slim_context(context, key_paths[key], key, fr[key])
        rows.append(row)
    REVIEW_DIR.mkdir(exist_ok=True)
    out = REVIEW_DIR / f'{lang}.batch.jsonl'
    out.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), encoding='utf-8')
    notes = glossary_notes(lang)
    if notes: (REVIEW_DIR / f'{lang}.glossary.md').write_text(notes, encoding='utf-8')
    flagged = sum(1 for row in rows if 'flags' in row)
    print(f'{out.relative_to(REVIEW_DIR.parent)}: {len(rows)} keys vs {base} ({flagged} flagged), skipped {skipped}'
        + ('' if context else ', no ctx (set I18N_FRONTEND_SRC)')
        + (f'; .review/{lang}.glossary.md written' if notes else '; no .review notes for a glossary'), file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1:])
