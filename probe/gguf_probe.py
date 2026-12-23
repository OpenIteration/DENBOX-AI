"""What macOS 15 on GitHub says, before tests/test_gguf.py: how long the name of this Mac takes, and why the old check of the sandbox failed."""
import ctypes, json, os, pathlib, platform, runpy, socket, subprocess, sys, tempfile, time
P = pathlib.Path
b = ctypes.create_string_buffer(4096); ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(os.getpid(), b, 4096); real = P(os.fsdecode(b.value)).resolve(); named = P(sys.executable).resolve()
print('macOS', platform.mac_ver()[0], 'Python', platform.python_version()); print('named  ', named); print('running', real); print('prefix ', sys.base_prefix)
for n in range(3):
    for what in (socket.getfqdn, socket.gethostbyaddr):
        t = time.monotonic()
        try: said = what('127.0.0.1')
        except OSError as e: said = repr(e)
        print('%s: %.2f s, %s' % (what.__name__, time.monotonic() - t, said), flush=True)
with tempfile.TemporaryDirectory() as t:
    M = runpy.run_path('llamacpp.py'); M['profile'].__globals__['shaders'] = lambda: P(t).resolve()
    dial = "import socket\ns=socket.socket(); s.settimeout(3)\ntry: s.%s; print('open')\nexcept OSError as e: print(type(e).__name__)"
    for label, exe, root in (('as the old test did it', named, named.parent.parent), ('the program that really runs', real, P(sys.base_prefix).resolve())):
        for what in ("connect(('192.0.2.1', 443))", "connect(('127.0.0.1', 9))", "bind(('127.0.0.1', 0))"):
            r = subprocess.run(['/usr/bin/sandbox-exec', '-p', M['profile'](exe, [P('/etc/hosts')]) + '\n(allow file-read-data (subpath %s))' % json.dumps(str(root)), str(exe), '-I', '-c', dial % what], capture_output=True, text=True, timeout=60)
            print('%s | %s | exit %d | %r | %s' % (label, what, r.returncode, r.stdout.strip(), r.stderr.strip()[-300:]), flush=True)
