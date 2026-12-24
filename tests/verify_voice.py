"""Live voice with real Whisper and Qwen4 in the real window. No microphone is used and nothing is played aloud.
Start it with ./stage.command voice."""
import json, pathlib, re, subprocess, sys, time
bad = 0
watch = subprocess.Popen(['/bin/sh', '-c', 'while :; do ps -axo command | grep -E "python3? .*(worker4|talkworker|agentworker|visual)\\.py" | grep -vc grep; sleep .3; done > models.log'])
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'voice.html', part], stdout=-1, text=True, timeout=900).stdout
    lines = [l for l in out.splitlines() if not l.startswith(('snapshot', 'TEST MARK True'))]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE ERROR', extra); bad += 1
    for name, ok, detail in json.loads(result):
        print(name if name.startswith('    ') else ('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
watch.terminate(); most = max([0] + [int(l) for l in pathlib.Path('models.log').read_text().split()]); ok = most == 1; bad += not ok; print('ok   ' if ok else 'FAIL ', 'never two copies of Qwen4 loaded at once:', most)
time.sleep(1)
left = subprocess.run(['pgrep', '-fl', 'transcribe.py|fakemic.py|talkworker.py'], capture_output=True, text=True).stdout
print('FAIL still running: ' + left if left else 'ok   nothing keeps listening after quitting'); bad += bool(left)
spoken = sorted(pathlib.Path('.').glob('spoken-*.aiff'), key=lambda p: p.stat().st_mtime)
code = 'import mlx_whisper,sys,subprocess,numpy as np\nfor f in sys.argv[1:]:\n subprocess.run(["/usr/bin/afconvert",f,"t.wav","-d","LEI16@16000","-f","WAVE"],check=True)\n import wave\n w=wave.open("t.wav");a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768\n print("SAID",mlx_whisper.transcribe(a,path_or_hf_repo="./whisper")["text"])'
said = subprocess.run(['speech/bin/python', '-I', '-c', code, *map(str, spoken)], capture_output=True, text=True).stdout
for word in ('paris', 'france', '12|twelve'):
    ok = bool(re.search(word, said, re.I)); bad += not ok; print('ok   ' if ok else 'FAIL ', 'the recording of the spoken answer contains', word, '' if ok else said)
wavs = [p for p in pathlib.Path('.').rglob('*') if p.suffix in ('.wav', '.raw', '.pcm') and 'fixtures' not in p.parts and p.name != 't.wav' and not p.is_symlink() and not any(q.is_symlink() for q in p.parents)]
print('FAIL microphone sound left on disk: ' + str(wavs) if wavs else 'ok   no microphone sound is left on disk'); bad += bool(wavs)
print('PASS voice' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
