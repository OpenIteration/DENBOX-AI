"""DENBOX CompControl, the panel "Computer use" beside the message box: which apps can be chosen, and the app a task was started for. The work itself is done
by agent.py, gate.py and control.py as in Computer mode, and skydive.py asks the model for one checked command at a time.
"""
import os, pathlib, plistlib, runpy, unicodedata

HERE = pathlib.Path(__file__).resolve().parent
PLACES = ('/Applications', '/System/Applications', '/Applications/Utilities', '/System/Applications/Utilities', os.path.expanduser('~/Applications'))
SKY = runpy.run_path(str(HERE / 'skydive.py'))
opening, aloud = SKY['opening'], SKY['aloud']


def order(text, apps):
    """dict(text, app) when a sentence wants something done in one of these apps, else None. apps: a function, asked only when the words look like it."""
    if not SKY['orders'](text): return None
    have = apps(); name = SKY['order'](text, [a['name'] for a in have])
    return dict(text=text.strip()[:4000], app=next(a['bundle'] for a in have if a['name'] == name)) if name else None


def certain(text):
    """Whether the sentence can only be meant for the app. For any other, like “Make a list of what I need to know in Numbers”, the person is asked before that app is opened and read."""
    return SKY['certain'](' '.join(str(text).split()))


def installed(places=PLACES):
    """The apps on this Mac: [dict(name, bundle, path)]."""
    out = []
    for place in places:
        try: found = sorted(pathlib.Path(place).glob('*.app'))
        except OSError: continue
        for p in found:
            try: about = plistlib.loads((p / 'Contents/Info.plist').read_bytes()); bundle = about.get('CFBundleIdentifier')
            except (OSError, ValueError, AttributeError, plistlib.InvalidFileException): continue
            if isinstance(bundle, str) and bundle and not about.get('LSUIElement') and not about.get('LSBackgroundOnly'): out.append(dict(name=p.stem, bundle=bundle, path=str(p.resolve())))
    return out


def choices(running, refusal, have=None):
    """What the panel offers: the open apps first, then the others, each once, without the ones that are never available (control.py)."""
    out, seen = [], set()
    for a, on in [*((a, True) for a in running), *((a, False) for a in (installed() if have is None else have))]:
        if a['bundle'] in seen or refusal(a['bundle'], a['name'], a['path']): continue
        seen.add(a['bundle']); out.append(dict(name=shown(a['name']), bundle=a['bundle'], open=on))
    return sorted(out, key=lambda a: (not a['open'], a['name'].casefold()))


def shown(name): return ' '.join(''.join(c for c in name if unicodedata.category(c)[0] != 'C').split())[:80]


def target(bundle, running, refusal, have=None):
    """The app with this identity as it is now, for one task: (dict(name, bundle, path, pid), ''), or (None, why not). The page only names it; everything else is looked up here."""
    for a in [*running, *(installed() if have is None else have)]:
        if a['bundle'] == bundle:
            why = refusal(a['bundle'], a['name'], a['path'])
            return (None, why) if why else (dict(name=shown(a['name']), bundle=bundle, path=a['path'], pid=a.get('pid', 0)), '')
    return None, 'That app is not on this Mac any more. Choose the app again.'
