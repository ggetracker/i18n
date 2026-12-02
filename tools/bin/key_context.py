"""Where each translation key is used in the frontend, so a short label can be read in its context."""
import json, os, re, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_FRONTEND = REPO.parent / 'gge-tracker' / 'gge-tracker-frontend' / 'src' / 'app'
MAX_USES = 3
MAX_NEAR = 6
NEAR_LINES = {'.html': 10, '.ts': 3}
SNIPPET_CHARS = 160

LITERALS = [re.compile(r"'((?:[^'\\\n]|\\.)*)'"), re.compile(r'"((?:[^"\\\n]|\\.)*)"'), re.compile(r"`((?:[^`\\$]|\\.|\$(?!\{))*)`")]
DYNAMIC_PREFIX = re.compile(r"`([\w.-]+[.-])\$\{|'([\w.-]+[.-])'\s*\+")
HTML_ATTRIBUTE = re.compile(r"\[?(?:attr\.)?([\w.-]+)\]?\s*=\s*\"[^\"]*$")
HTML_TAG = re.compile(r"<([a-zA-Z][\w-]*)")
TS_PROPERTY = re.compile(r"(\w+)\s*:\s*$")
TS_CONCATENATION = re.compile(r"\+\s*['\"`\w(]|['\"`)\]]\s*\+")


def frontend_root():
    root = Path(os.environ.get('I18N_FRONTEND_SRC', DEFAULT_FRONTEND))
    return root if root.is_dir() else None


def flat(d, p=()):
    for k, v in d.items():
        if isinstance(v, dict): yield from flat(v, p + (k,))
        else: yield p + (k,), v


def unescape(text):
    return re.sub(r"\\(.)", r"\1", text)


class Source:
    def __init__(self, path, root):
        self.name = str(path.relative_to(root))
        self.text = path.read_text(encoding='utf-8', errors='replace')
        self.lines = self.text.split('\n')
        self.line_starts = [0]
        for line in self.lines[:-1]:
            self.line_starts.append(self.line_starts[-1] + len(line) + 1)
        self.literals = {}
        for pattern in LITERALS:
            for match in pattern.finditer(self.text):
                self.literals.setdefault(unescape(match.group(1)), []).append(match.start())
        self.prefixes = {}
        for match in DYNAMIC_PREFIX.finditer(self.text):
            self.prefixes.setdefault(match.group(1) or match.group(2), []).append(match.start())

    def line_of(self, offset):
        low, high = 0, len(self.line_starts) - 1
        while low < high:
            middle = (low + high + 1) // 2
            if self.line_starts[middle] <= offset: low = middle
            else: high = middle - 1
        return low

    def role(self, offset):
        line = self.line_of(offset)
        before = self.text[self.line_starts[line]:offset]
        if self.name.endswith('.html'):
            attribute = HTML_ATTRIBUTE.search(before)
            if attribute and not attribute.group(1).startswith(('*ng', '[ng', 'ng')):
                return attribute.group(1)
            tags = HTML_TAG.findall(self.text[max(0, offset - 2000):offset])
            return f'<{tags[-1]}>' if tags else 'text'
        prop = TS_PROPERTY.search(before)
        return f'{prop.group(1)}:' if prop else 'code'

    def composed(self, offset):
        line = self.lines[self.line_of(offset)]
        if self.name.endswith('.html'):
            return line.count('{{') >= 2 or bool(TS_CONCATENATION.search(line))
        return line.count('${') >= 2 or bool(TS_CONCATENATION.search(line))

    def snippet(self, offset):
        line = self.lines[self.line_of(offset)]
        column = offset - self.line_starts[self.line_of(offset)]
        start = max(0, column - SNIPPET_CHARS // 2)
        return re.sub(r'\s+', ' ', line[start:start + SNIPPET_CHARS]).strip()


class KeyContext:
    def __init__(self, keys, root):
        self.keys = keys
        self.literal_of = {path: '.'.join(path) if len(path) > 1 else path[0] for path in keys}
        self.known = set(self.literal_of.values())
        self.sources = [Source(p, root) for p in sorted(root.rglob('*')) if p.suffix in ('.ts', '.html') and not p.name.endswith('.spec.ts')]

    def uses(self, path):
        literal = self.literal_of[path]
        found = [(source, offset, False) for source in self.sources for offset in source.literals.get(literal, [])]
        if not found and len(path) > 1:
            prefix = '.'.join(path[:-1]) + '.'
            for source in (s for s in self.sources if prefix in s.prefixes):
                offsets = source.literals.get(path[-1]) or source.prefixes[prefix][:1]
                found += [(source, offset, True) for offset in offsets]
        if not found:
            for source in self.sources:
                found += [(source, offsets[0], True) for prefix, offsets in source.prefixes.items() if prefix.endswith('-') and literal.startswith(prefix)]
        return [self.describe(literal, *use) for use in found]

    def describe(self, literal, source, offset, dynamic):
        line = source.line_of(offset)
        near, window = [], NEAR_LINES[Path(source.name).suffix]
        for value, offsets in source.literals.items():
            if value != literal and value in self.known and any(abs(source.line_of(o) - line) <= window for o in offsets):
                near.append(value)
        use = {'at': f'{source.name}:{line + 1}', 'as': 'dynamic' if dynamic else source.role(offset), 'code': source.snippet(offset)}
        if near: use['near'] = sorted(near)[:MAX_NEAR]
        if source.composed(offset): use['composed'] = True
        return use

    def summary(self, path):
        uses = self.uses(path)
        uses = list({use['code']: use for use in reversed(uses)}.values())[::-1]
        uses.sort(key=lambda use: not use.get('composed'))
        return {'count': len(uses), 'uses': uses[:MAX_USES]} if uses else {'count': 0}


def load(repo=REPO):
    root = frontend_root()
    if root is None: return None
    keys = [path for path, _ in flat(json.load(open(repo / 'fr.json', encoding='utf-8')))]
    return KeyContext(keys, root)


def main(argv):
    context = load()
    if context is None:
        sys.exit(f'Frontend not found at {DEFAULT_FRONTEND}; set I18N_FRONTEND_SRC to its src/app folder.')
    if argv == ['--unused']:
        for path in context.keys:
            if not context.uses(path): print(json.dumps(list(path), ensure_ascii=False))
        return
    if not argv:
        sys.exit('Usage: i18n.sh context <key>... | --unused   (a nested key is written with dots: chronicle.n_reign)')
    by_literal = {literal: path for path, literal in context.literal_of.items()}
    for key in argv:
        path = by_literal.get(key)
        if path is None:
            print(json.dumps({'key': key, 'error': 'not a key of fr.json'}, ensure_ascii=False)); continue
        print(json.dumps({'path': list(path), 'count': len(uses := context.uses(path)), 'uses': uses}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(sys.argv[1:])
