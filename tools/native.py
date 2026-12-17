#!/usr/bin/env python3
"""Copy the App Store build into the native (Capacitor) app and update its iOS project.

    python3 tools/native.py              # build both versions, copy dist/store -> native/www, then `cap sync ios`
    python3 tools/native.py --no-build   # use the dist/store that is already there
    python3 tools/native.py --no-sync    # copy only (no Node needed)

Only the App Store build (ED.store, storage key ezaide.v1) may go into the native app: this script refuses anything else.
`cap sync` needs Node 24+ and `npm install` run once in native/. Building the iOS app itself needs Xcode (a Mac or a
cloud build service); see native/README.md.
"""
import os, re, sys, shutil, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVE = os.path.join(ROOT, 'native')
WWW = os.path.join(NATIVE, 'www')
SRC = os.path.join(ROOT, 'dist', 'store')


def main(a):
    if '--no-build' not in a:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import build as B
        try:
            B.build()
        except B.BuildError as e:
            print('BUILD REFUSED: ' + str(e)); return 1
    if not os.path.exists(os.path.join(SRC, 'index.html')):
        print('No App Store build yet: run tools/build.py first (or drop --no-build).'); return 1
    html = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()
    ed = re.search(r'/\* ==== EDITION ====.*?/\* ==== END EDITION ==== \*/', html, re.S)
    if not ed or "store:true" not in ed[0] or "key:'ezaide.v1'" not in ed[0]:
        print('REFUSED: dist/store/index.html is not the App Store build (ED.store / ezaide.v1)'); return 1
    if os.path.exists(WWW):
        shutil.rmtree(WWW)
    shutil.copytree(SRC, WWW)
    print(f'Copied {SRC} -> {WWW}')
    if '--no-sync' in a:
        return 0
    if not os.path.isdir(os.path.join(NATIVE, 'node_modules')):
        print('Run `npm install` in native/ first (needs Node 24+).'); return 1
    return subprocess.call(['npx', 'cap', 'sync', 'ios'], cwd=NATIVE)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
