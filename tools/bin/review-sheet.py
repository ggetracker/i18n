import json, sys
from key_context import load
lang, start, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])


def flat(d, p=()):
    for k, v in d.items():
        if isinstance(v, dict): yield from flat(v, p + (k,))
        else: yield p + (k,), v


fr = json.load(open('fr.json'))
files = {l: dict(flat(json.load(open(f'{l}.json')))) for l in ('fr', 'en', lang)}
locked = set()

for line in open('tools/data/ingame-keys.conf', encoding='utf-8'):
    local = line.rstrip('\n').rsplit('=', 1)[0]
    head, _, tail = local.partition('.')
    locked.add((head, tail) if tail and isinstance(fr.get(head), dict) else (local,))

paths = sorted(files['fr'])
context = load()
if context is None:
    print('# frontend not found: no ctx field (set I18N_FRONTEND_SRC)', file=sys.stderr)
for path in paths[start:start + count]:
    print(json.dumps({
        'path': list(path),
        'locked': path in locked,
        'fr': files['fr'][path],
        'en': files['en'][path],
        lang: files[lang][path],
        **({'ctx': context.summary(path)} if context else {})
    }, ensure_ascii=False))
print(f'# {min(start + count, len(paths))}/{len(paths)} keys', file=sys.stderr)
