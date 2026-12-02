import collections, json, sys
from pathlib import Path
from review_lib import locked_keys, paths, placeholders, read_locale, values, write_locale

USAGE = ('Usage: i18n.sh apply <lang> <edits.json> [--dry-run] [--verbose]\n'
         '  edits: [{"key": "a.b", "value": "...", "why": "calque", "back": "French back-translation"},\n'
         '          {"key": "a.c", "note": "unsure: ..."}]   a note without value changes nothing and goes to the log')


def refusal(edit, fr, locked, current):
    key, value = edit.get('key'), edit.get('value')
    if key not in fr: return 'not a key of fr.json'
    if key in locked: return 'locked in-game string'
    if not isinstance(value, str) or not value.strip(): return 'empty value'
    if placeholders(value) != placeholders(fr[key]): return f'placeholders {placeholders(value)} differ from fr {placeholders(fr[key])}'
    if value != value.strip() and fr[key] == fr[key].strip(): return 'leading or trailing space'
    if value == current[key]: return 'unchanged'
    return None


def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def write_log(path, lang, applied, notes):
    kinds = collections.Counter(edit.get('why', '?') for edit, _ in applied)
    lines = [f'# Revue des nouvelles clés `{lang}`', '',
            f'**{len(applied)} valeurs modifiées.** Par type : ' + ', '.join(f'{k} {n}' for k, n in kinds.most_common()), '',
            '## Modifications', '', '| Clé | Avant | Après | Type | Retraduction |', '|---|---|---|---|---|']
    lines += [f"| `{cell(e['key'])}` | {cell(old)} | {cell(e['value'])} | {cell(e.get('why', ''))} | {cell(e.get('back', ''))} |" for e, old in applied]
    if notes:
        lines += ['', '## Notes (incertain, changement de code)', '']
        lines += [f"- `{e['key']}` : {e['note']}" for e in notes]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main(argv):
    dry, verbose = '--dry-run' in argv, '--verbose' in argv
    argv = [a for a in argv if a not in ('--dry-run', '--verbose')]
    if len(argv) != 2: sys.exit(USAGE)
    lang, edits_file = argv[0], Path(argv[1])
    if lang == 'fr': sys.exit('fr.json is the reference: edit it by hand')
    edits = json.loads(edits_file.read_text(encoding='utf-8'))
    fr, current, locked, key_paths = values('fr'), values(lang), locked_keys(), paths()
    data, applied, refused, unchanged = read_locale(lang), [], [], 0
    notes = [e for e in edits if 'value' not in e and e.get('note')]
    for edit in (e for e in edits if 'value' in e):
        reason = refusal(edit, fr, locked, current)
        if reason == 'unchanged': unchanged += 1; continue
        if reason: refused.append((edit.get('key'), reason)); continue
        *parents, leaf = key_paths[edit['key']]
        node = data
        for part in parents: node = node[part]
        node[leaf] = edit['value']
        applied.append((edit, current[edit['key']]))
    if verbose:
        for edit, old in applied: print(f"~ {edit['key']}\n  - {old}\n  + {edit['value']}")
    for key, reason in refused: print(f'! {key}: {reason}')
    written = bool(applied) and not refused and not dry
    if written:
        write_locale(lang, data)
        write_log(edits_file.with_suffix('.md'), lang, applied, notes)
    state = 'applied' if written else 'not written' + (' (nothing is written while one is refused)' if refused else '')
    print(f'# {lang}: {len(applied)} {state}, {len(refused)} refused, {unchanged} unchanged, {len(notes)} notes'
        + (f'; log {edits_file.with_suffix(".md").name}' if written else ''), file=sys.stderr)
    sys.exit(1 if refused else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
