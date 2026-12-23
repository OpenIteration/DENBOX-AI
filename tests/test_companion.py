"""The optional link to PerfLimiter, with made-up plctl programs. Nothing here runs the real one or changes a setting."""
import os, pathlib, runpy, subprocess, tempfile, time
here = pathlib.Path.cwd(); C = runpy.run_path(str(here / 'companion_perf.py')); trust, read, number = C['trust'], C['read'], C['number']; G = read.__globals__
GB48 = 49152                                                                     # a 48 GB Mac in MiB
assert C['ASK'] == ('gpu-memory', 'now') and all(p.startswith('/') for p in C['PLACES'])
assert C['total_mb']() * 2**20 == int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize']))
# Units: MiB only. 38338 MiB is what macOS allows on a 48 GB Mac: 37.4 GiB, 39258112 KiB, 40200306688 bytes.
assert number(b'38338\n', GB48) == 38338 == number(b'38338', GB48) and round(38338 / 1024, 1) == 37.4
for bad in (b'', b'\n', b'0\n', b'37\n', b'1023\n', b'49153\n', b'39258112\n', b'40200306688\n', b'37.4\n', b'38338 MB\n', b'38,338\n', b'-38338\n', b'+38338\n', b' 38338\n', b'38338\n\n', b'38338\n38338\n',
            b'0x95c2\n', '\u0663\u0668\u0663\u0663\u0668\n'.encode(), b'\xff\xfe', b'nan\n'):
    assert number(bad, GB48) is None, bad
assert number(b'1024\n', GB48) == 1024 and number(b'49152\n', GB48) == 49152

def plctl(folder, body, name='com.perflimiter.plctl', sign=True):
    f = folder / 'plctl'; f.unlink(missing_ok=True); f.write_text('#!/bin/sh\n' + body); f.chmod(0o755)
    if sign: subprocess.run(['/usr/bin/codesign', '-s', '-', '-i', name, str(f)], check=True, capture_output=True)
    return str(f)

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); top = str(t); ask = lambda f, **k: read([f], top, total=GB48, **k)
    d = t / 'bin'; d.mkdir(mode=0o755)
    f = plctl(d, 'echo 38338\n'); assert trust(f, top) == '' and trust(f, top) == ''; r = ask(f)
    assert (r['state'], r['mb'], r['total'], r['why']) == ('ready', 38338, GB48, '') and 0 <= C['clock']() - r['at'] < 5 and abs(time.time() - r['when']) < 5, r
    # Exactly these two words, an almost empty environment, no shell, no input, and not the folder of the chats
    f = plctl(d, 'printf "%s|" "$#" "$@" "$PWD" "$HOME" "$DYLD_INSERT_LIBRARIES" > "${0%/*}/said"; cat >> "${0%/*}/said"; echo 38338\n'); os.environ['DYLD_INSERT_LIBRARIES'] = ''
    assert ask(f)['mb'] == 38338 and (d / 'said').read_text() == '2|gpu-memory|now|/|||'
    # Not trusted: changed after signing, another name, unsigned, a link, writable by others (file, folder, access list), more rights
    with open(f, 'a') as o: o.write('# changed\n')
    assert 'signature' in trust(f, top) and ask(f)['state'] == 'denied' and ask(f)['mb'] is None
    assert 'signature' in trust(plctl(d, 'echo 38338\n', name='com.example.plctl'), top) and 'signature' in trust(plctl(d, 'echo 38338\n', sign=False), top)
    ran = d / 'ran'; f = plctl(d, 'touch "${0%/*}/ran"; echo 38338\n')
    for who, mode, back in ((f, 0o775, 0o755), (f, 0o757, 0o755), (d, 0o775, 0o755), (d, 0o757, 0o755)):
        os.chmod(who, mode); assert 'can change' in trust(f, top), (who, oct(mode)); os.chmod(who, back)
    os.chmod(f, 0o4755); assert 'rights' in trust(f, top); os.chmod(f, 0o644); assert 'may not run' in trust(f, top); os.chmod(f, 0o755)
    subprocess.run(['/bin/chmod', '+a', 'everyone allow write', f], check=True); assert 'right to change' in trust(f, top); subprocess.run(['/bin/chmod', '-N', f], check=True)
    (t / 'link').symlink_to(f); (t / 'folder').symlink_to(d); assert 'link' in trust(str(t / 'link'), top) and 'link' in trust(str(t / 'folder/plctl'), top) and trust(str(d), top)
    real = os.getuid; os.getuid = lambda: 12345; assert 'another user' in trust(f, top); os.getuid = real
    assert not ran.exists() and ask(str(t / 'link'))['state'] == 'denied' and not ran.exists()      # what is not trusted is never started
    assert trust(f, top) == '' and ask(f)['state'] == 'ready' and ran.exists()
    # Every way an answer can be wrong
    for body, state in (('echo 40200306688', 'malformed'), ('echo 37', 'malformed'), ('echo 38338 MB', 'malformed'), ('echo 37.4', 'malformed'), ('true', 'malformed'), ('echo 38338; echo 1', 'old'), ('echo 38338; exit 3', 'malformed'),
                        ('echo "usage: plctl gpu-memory"; exit 1', 'old'), ('echo help; echo more; echo lines', 'old'), ('exit 5', 'old'), ('kill -9 $$', 'malformed'), ('yes 38338', 'malformed'), ('head -c 9000000 /dev/zero', 'malformed')):
        r = ask(plctl(d, body + '\n')); assert r['state'] == state and r['mb'] is None, (body, r)
    # Too slow, also when a child of it keeps the answer open: given up in time, and nothing is left running
    for body in ('echo $$ > "${0%/*}/pid"; exec sleep 60', 'sleep 60 & echo $! > "${0%/*}/pid"; echo 38338'):
        s = time.time(); r = ask(plctl(d, body + '\n'), wait=.6); assert r['state'] == 'hung' and time.time() - s < 5; time.sleep(.2)
        assert subprocess.run(['/bin/kill', '-0', (d / 'pid').read_text().strip()], capture_output=True).returncode, 'left running'
    f = plctl(d, 'touch "${0%/*}/new"; echo 38338\n'); assert ask(f)['state'] == 'ready' == ask(f)['state']   # another file next to it is no reason to refuse; it is only checked again
    # Swapped between the check and the answer
    f = plctl(d, 'chmod 700 "$0"; echo 38338\n'); r = ask(f); assert r['state'] == 'denied' and 'replaced' in r['why'], r
    # The first place that answers is used; nothing installed is not an error
    e = t / 'app'; e.mkdir(mode=0o755); good = plctl(e, 'echo 40960\n'); bad = plctl(d, 'exit 1\n'); assert read([bad, good], top, total=GB48)['mb'] == 40960 and read([str(t / 'none')], top)['state'] == 'missing'
    assert read([plctl(d, 'echo 38338\n', sign=False), good], top, total=GB48)['mb'] == 40960
print('PASS PerfLimiter: trusted program only, one question, one number in MiB')
