"""What the GGUF engine is built from, for package/llama.command. Reads files only.

    python3 -I package/engine.py tree <archive.tar.gz>        the git tree of the files in it, to compare with the commit
    python3 -I package/engine.py parts <source> <build>       which foreign parts were compiled in; stops when one has no licence text
    python3 -I package/engine.py files <engine folder>        the finished files with size, SHA-256 and what is in them
    python3 -I package/engine.py own <engine folder>          stops unless package/llama.command, as it is now, built this engine and nothing else is in the folder

`parts` goes by what the compiler itself wrote down about every file it opened (*.d). Each file below vendor/, and each line anywhere that names a
copyright or a licence or says that it was taken from somewhere, must belong to a part "llama/…" of licences/index.json: by "sources" (file names) or
"says" (words of the line). A line that only means another place inside llama.cpp, or a value, stands in SETTLED, after a person has read it."""
import fnmatch, hashlib, json, pathlib, re, sys, tarfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTICE = re.compile(r'(?i)copyright\b|\(c\) ?(?:19|20)\d\d|spdx-license|licen[cs]ed? under|(?:mit|bsd|apache|gpl|unlicen[cs]e)[- ]licen[cs]ed?|public domain|all rights reserved')
OWN = re.compile(r'(?i)the ggml authors|ggml-org|georgi gerganov|^\W*spdx-license-identifier: mit\W*$')   # llama.cpp's own lines
HINT = re.compile(r'(?i)\b(?:adapted|taken|copied|ported|borrowed|derived|stolen) from\b')   # taken from somewhere: a part, or SETTLED
LOOK = re.compile(r'(?i)\b(?:based (?:up)?on|(?:port|reimplementation|implementation|translation|version) of|inspired by|modified from|credits?|courtesy|thanks to)\b.*https?://(?!github\.com/(?:ggml-org|ggerganov)/)')   # printed for a person to read; stops nothing
# Read at v1.2.0 on 2026-12-23: {file: words of the line}. Not foreign code. Another file or other words with such a line stop the build again.
SETTLED = {
    'common/arg.cpp': "template taken from model's metadata", 'common/chat-auto-parser.h': r'\(derived from [\w, -]+ comparisons?\)', 'common/chat.h': 'derived from common_chat_params',
    'common/parsers/kimi-k3.cpp': 'taken from the tool schema', 'ggml/include/ggml-backend.h': 'buffer/backend is then derived from this', 'ggml/src/ggml-metal/ggml-metal-fusion.cpp': 'derived from ops_all',
    'src/llama-chat.cpp': r'research: https://github\.com/ggml-org/llama\.cpp/issues/5527',   # a list of templates in llama.cpp's own forum
    'src/llama-context.cpp': 'copied from (?:the backend for each output row|device memory)', 'src/llama-memory-hybrid-idx.cpp': 'Derived from mem instead', 'src/llama-memory-recurrent.h': 'where states should be copied from',
    'src/llama-moe-cache.cpp': 'experts copied from the cache', 'src/models/clef-omni.cpp': 'copied from llama_model_qwen3vlmoe::graph', 'src/models/clef.cpp': 'copied from llama_model_qwen35::graph',
    'src/models/clef2.cpp': 'copied from llama_model_qwen4exp::graph', 'src/models/dots3note.cpp': r'adapted from deepseek32\.cpp .+ and step35\.cpp', 'src/models/dream.cpp': 'copied from qwen2$',
    'src/models/mistral3.cpp': 'taken from the tensor itself', 'src/models/zonos3.cpp': 'copied from qwen35 build_layer_attn_linear', 'tools/mtmd/models/zonos3-gen.cpp': r'adapted from qwen3tts code2wav tfm_layer_forward\(\)',
    'tools/mtmd/mtmd-impl.h': 'decoder positions of all tiles are derived from it', 'tools/mtmd/mtmd.cpp': 'copied from common_tokenize', 'tools/server/server-models.h': 'model name derived from the args',
    'tools/server/server-task.cpp': 'copied from task_result_state', 'tools/server/server-task.h': 'copied from task_result_state'}


def tree(archive):
    """The git tree of an archive from GitHub, read from the archive itself, so that unpacking cannot change it."""
    root = {}
    with tarfile.open(archive) as tar:
        for m in tar:
            names = m.name.split('/')[1:]   # without the outer folder
            if m.isdir() or not names: continue
            if not (m.isfile() or m.issym()): sys.exit('Not a plain file: ' + m.name)
            data = m.linkname.encode() if m.issym() else tar.extractfile(m).read(); at = root
            for n in names[:-1]: at = at.setdefault(n, {})
            at[names[-1]] = b'120000' if m.issym() else b'100755' if m.mode & 0o100 else b'100644', hashlib.sha1(b'blob %d\0' % len(data) + data).digest()

    def digest(folder):
        rows = [(n.encode(), b'40000', digest(v)) if isinstance(v, dict) else (n.encode(), *v) for n, v in folder.items()]
        body = b''.join(mode + b' ' + n + b'\0' + h for n, mode, h in sorted(rows, key=lambda r: r[0] + b'/' * (r[1] == b'40000')))
        return hashlib.sha1(b'tree %d\0' % len(body) + body).digest()
    return digest(root).hex()


def own(folder):
    """Why an engine folder is not what package/llama.command makes: the program that llama.cpp publishes, another release, a file that an older engine left behind. [] if it is."""
    script = (ROOT / 'package/llama.command').read_text(); folder = pathlib.Path(folder); pin = lambda name: re.search(r'(?:^|; )%s=([\w.]+)' % name, script, re.M)[1]
    first, second, names = re.search(r'^for f in (\S+) (\S+) lib\{([\w,-]+)\}\.1\.dylib; do cp -L', script, re.M).groups(); made = {first, second, *('lib%s.1.dylib' % n for n in names.split(',')), 'LICENSE', 'VERSION'}
    want = 'llama.cpp %s (%s), own build of llama.cpp-%s.tar.gz, SHA-256 %s,' % (pin('VERSION'), pin('TAG'), pin('VERSION'), pin('WANT')); have = {p.name for p in folder.iterdir()} if folder.is_dir() else set()
    said = (folder / 'VERSION').read_text('utf-8', 'replace').strip() if 'VERSION' in have else 'nothing'
    return ([] if said.startswith(want) else ['not an own build of the pinned source: its VERSION says ' + (said[:160] or 'nothing')]) + ['not made by package/llama.command: ' + n for n in sorted(have - made)] + ['missing: ' + n for n in sorted(made - have - {'VERSION'})]


def compiled(source, build):
    """{file of the source, relative: {names of the targets that opened it}}"""
    source, build, out = pathlib.Path(source).resolve(), pathlib.Path(build).resolve(), {}
    for d in sorted(build.rglob('*.d')):
        words = re.split(r'(?<!\\)\s+', d.read_text('utf-8', 'replace').replace('\\\n', ' ').partition(': ')[2])
        target = next((p[:-4] for p in d.parts if p.endswith('.dir')), '?')
        for w in filter(None, words):
            p = pathlib.Path(w.replace('\\ ', ' ')); p = (p if p.is_absolute() else d.parent / p).resolve()
            if p.is_relative_to(source) and not p.is_relative_to(build): out.setdefault(str(p.relative_to(source)), set()).add(target)
    if not out: sys.exit('The build left no notes about the files it read (*.d)')
    for p in sorted((source / 'ggml/src/ggml-metal').rglob('*')):   # goes in as text, not through the compiler
        if p.suffix in ('.metal', '.h'): out.setdefault(str(p.relative_to(source)), set()).add('metal text')
    return out


def parts(source, build, index):
    """([lines to print], [what is missing])"""
    source = pathlib.Path(source); entries = {k: v for k, v in index['parts'].items() if k.split('/')[0] == 'llama'}; files = compiled(source, build); used, gaps, notices, hints, looks = {}, [], {}, [], []
    for name, targets in sorted(files.items()):
        owners = [k for k, e in entries.items() if any(fnmatch.fnmatch(name, g) for g in e.get('sources', []))]
        if name.startswith('vendor/') and not owners: gaps.append('%s: a foreign file without a part in licences/index.json' % name)
        for n, line in enumerate((source / name).read_text('utf-8', 'replace').splitlines(), 1):
            said = NOTICE.search(line); line = ' '.join(line.split())[:200]; from_ = not said and not name.startswith('vendor/') and HINT.search(line)
            if from_ and name in SETTLED and re.search(SETTLED[name], line): hints.append('%s:%d: %s' % (name, n, line))
            elif said or from_:
                by = [k for k, e in entries.items() if e.get('says') and re.search(e['says'], line)] or owners
                if not by and not OWN.search(line): gaps.append('%s:%d: %s' % (name, n, line))
                owners += [k for k in by if k not in owners]
                notices.setdefault(line, []).append('%s:%d' % (name, n))
            elif not name.startswith('vendor/') and LOOK.search(line): looks.append('%s:%d: %s' % (name, n, line))
        for k in owners: used.setdefault(k, {}).setdefault(name, targets)
    gaps += ['part %s: no licence text' % k for k in used if not entries[k].get('texts') or any(t not in index['texts'] or not (ROOT / 'licences/texts' / t).is_file() for t in entries[k]['texts'])]
    out = ['%d files of the source were compiled in' % len(files)]
    for k in sorted(entries): out.append('PART %s: %s' % (k, '%d files, in %s; %s' % (len(used[k]), ', '.join(sorted(set().union(*used[k].values()))), ', '.join(sorted(used[k])[:4]) + (' …' if len(used[k]) > 4 else '')) if k in used else 'llama.cpp itself' if k == 'llama' else 'NOT compiled in: its text is not needed'))
    out += ['NOTICE %s | %s%s' % (line, ', '.join(at[:3]), ' and %d more' % (len(at) - 3) if len(at) > 3 else '') for line, at in sorted(notices.items())] + ['SETTLED ' + h for h in hints] + ['LOOK ' + h for h in looks]
    return out, gaps


if __name__ == '__main__':
    a = sys.argv[1:]; index = json.loads((ROOT / 'licences/index.json').read_text())
    if a[:1] == ['tree'] and len(a) == 2: print(tree(a[1]))
    elif a[:1] == ['parts'] and len(a) == 3:
        out, gaps = parts(a[1], a[2], index); print('\n'.join(out + ['MISSING ' + g for g in gaps]))
        if gaps: sys.exit('%d places without a licence text; nothing was built' % len(gaps))
    elif a[:1] == ['files'] and len(a) == 2:
        for f in sorted(pathlib.Path(a[1]).iterdir()): print('FILE %s | %d bytes | SHA-256 %s | %s' % (f.name, f.stat().st_size, hashlib.sha256(f.read_bytes()).hexdigest(), ', '.join(index['files'].get('llama/' + f.name, [])) or '-'))
    elif a[:1] == ['own'] and len(a) == 2:
        if bad := own(a[1]): sys.exit('\n'.join(bad))
    else: sys.exit(__doc__)
