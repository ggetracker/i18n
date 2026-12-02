import json, re, subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REVIEW_DIR = REPO / '.review'
PLACEHOLDER = re.compile(r'\{\{\s*[\w.]+\s*\}\}|<[^>]+>|%[sd]')


def flat(d, p=()):
    for k, v in d.items():
        if isinstance(v, dict): yield from flat(v, p + (k,))
        else: yield p + (k,), v


def literal(path):
    return '.'.join(path)


def read_locale(lang):
    return json.loads((REPO / f'{lang}.json').read_text(encoding='utf-8'))


def write_locale(lang, data):
    (REPO / f'{lang}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def values(lang):
    return {literal(p): v for p, v in flat(read_locale(lang))}


def values_at(ref, lang):
    shown = subprocess.run(['git', '-C', str(REPO), 'show', f'{ref}:{lang}.json'], capture_output=True, text=True)
    return {literal(p): v for p, v in flat(json.loads(shown.stdout))} if shown.returncode == 0 else {}


def paths():
    return {literal(p): p for p, _ in flat(read_locale('fr'))}


def locked_keys():
    lines = (REPO / 'tools/data/ingame-keys.conf').read_text(encoding='utf-8').splitlines()
    return {line.rsplit('=', 1)[0] for line in lines if '=' in line}


def placeholders(text):
    return sorted(PLACEHOLDER.findall(text))


def has_words(text):
    return bool(re.search(r'[^\W\d_]', PLACEHOLDER.sub('', text)))


class Lint:
    def __init__(self, lang):
        rules = json.loads((REPO / 'tools/data/review-rules.json').read_text(encoding='utf-8')).get(lang, {})
        self.checks = [('term', rule) for rule in rules.get('terms', [])]
        if 'register' in rules: self.checks.append(('register', rules['register']))
        self.checks.append(('typography', {'avoid': '[\u2013\u2014\u00a0\u202f\u2009\u200b]', 'use': 'plain hyphen and plain space only', 'case': True}))
        if lang != 'fr': self.checks.append(('typography', {'avoid': ' [:!?](?!\\w)', 'use': 'no space before : ! ?', 'case': True}))
        self.compiled = [(kind, rule, re.compile(rule['avoid'], 0 if rule.get('case') else re.IGNORECASE)) for kind, rule in self.checks]

    def flags(self, text):
        found = []
        for kind, rule, pattern in self.compiled:
            match = pattern.search(PLACEHOLDER.sub('X', text))
            if match: found.append(f'{kind}: "{match.group(0)}" -> {rule["use"]}')
        return found
