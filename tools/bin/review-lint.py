import json, sys
from review_lib import Lint, locked_keys, values

if len(sys.argv) < 2: sys.exit('Usage: i18n.sh lint <lang> [key...]   (every unlocked key when none is given)')
lang, keys = sys.argv[1], sys.argv[2:]
target, locked, lint = values(lang), locked_keys(), Lint(lang)
hits = 0
for key in keys or sorted(target):
    if key in locked or key not in target: continue
    flags = lint.flags(target[key])
    if flags:
        hits += 1
        print(json.dumps({'key': key, 'value': target[key], 'flags': flags}, ensure_ascii=False))
print(f'# {hits} flagged in {lang}.json', file=sys.stderr)
