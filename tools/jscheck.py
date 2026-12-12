"""Quick safety check for index.html's JavaScript (runs in a second, no browser needed).

    python3 tools/jscheck.py                 # check ./index.html against the last commit
    python3 tools/jscheck.py --base origin/main
    python3 tools/jscheck.py --html dist/store/index.html --base none

It does three things and exits 1 if any fails:
 1. Syntax: Node parses the whole <script> (a typo here would make the app a blank page).
 2. ES5 only: no `let`, `const`, `=>`, template strings or `class` (older iPads and the house style).
 3. Lost code: lists functions that existed in the base version but are gone now. A big edit once
    deleted the supply-orders code by accident; a removed function must be on purpose, so pass
    --allow-removed name1,name2 when it is.
"""
import os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def script_of(html):
    m = re.findall(r'<script>(.*?)</script>', html, re.S)
    if len(m) != 1:
        raise SystemExit(f'expected one inline <script>, found {len(m)}')
    return m[0]


def strip_strings(js):
    """Blank out strings, regexes and comments so the ES5 scan doesn't trip on words inside them."""
    out, i, n = [], 0, len(js)
    prev = ''
    while i < n:
        c = js[i]
        if js.startswith('//', i):
            j = js.find('\n', i); i = n if j < 0 else j; continue
        if js.startswith('/*', i):
            j = js.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if c in '"\'`':
            j = i + 1
            while j < n and js[j] != c:
                j += 2 if js[j] == '\\' else 1
            out.append(c + c if c != '`' else '``'); i = j + 1; prev = 'x'; continue
        if c == '/' and prev in '(,=:[!&|?{};+-*%<>~^' :
            j = i + 1; cls = False
            while j < n and (js[j] != '/' or cls) and js[j] != '\n':
                if js[j] == '\\': j += 1
                elif js[j] == '[': cls = True
                elif js[j] == ']': cls = False
                j += 1
            out.append('/r/'); i = j + 1; prev = 'x'; continue
        out.append(c)
        if not c.isspace(): prev = c
        i += 1
    return ''.join(out)


def functions(js):
    return set(re.findall(r'\bfunction\s+([A-Za-z_$][\w$]*)\s*\(', js))


def main():
    html_path = arg('--html', os.path.join(ROOT, 'index.html'))
    base = arg('--base', 'HEAD')
    allow = set(filter(None, (arg('--allow-removed', '') or '').split(',')))
    js = script_of(open(html_path, encoding='utf-8').read())
    ok = True

    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(js); tmp = f.name
    try:
        r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
    finally:
        os.unlink(tmp)
    if r.returncode:
        ok = False; print('FAIL syntax error in the <script>:\n' + (r.stderr or r.stdout)[-1500:])
    else:
        print('PASS syntax')

    bare = strip_strings(js)
    bad = []
    for pat, what in [(r'\blet\s+[A-Za-z_$\[{]', 'let'), (r'\bconst\s+[A-Za-z_$\[{]', 'const'), (r'=>', 'arrow function =>'),
                      (r'``', 'template string'), (r'\bclass\s+[A-Za-z_$]', 'class')]:
        for m in re.finditer(pat, bare):
            bad.append(f'{what} near: {bare[max(0, m.start() - 40):m.start() + 40]!r}')
    if bad:
        ok = False; print('FAIL not ES5:\n  ' + '\n  '.join(bad[:10]))
    else:
        print('PASS ES5 only')

    if base != 'none':
        try:
            old = subprocess.run(['git', '-C', ROOT, 'show', f'{base}:index.html'], capture_output=True, text=True, check=True).stdout
            gone = sorted(functions(script_of(old)) - functions(js) - allow)
            if gone:
                ok = False; print('FAIL functions removed since ' + base + ' (pass --allow-removed if on purpose): ' + ', '.join(gone))
            else:
                print(f'PASS no functions lost since {base} ({len(functions(js))} functions)')
        except subprocess.CalledProcessError:
            print(f'SKIP lost-code check: {base} not found')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
