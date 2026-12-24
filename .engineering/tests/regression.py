"""Run focused, offline regression suites against the current development bundle sources."""
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
P = [str(ROOT / 'build/runtime/bin/python3'), '-IB']
SUITES = [
    ('model compatibility', P + ['.engineering/tests/download/test_compat.py']),
    ('model search and paging', P + ['.engineering/tests/download/test_catalog.py']),
    ('WebKit catalog retry', ['/bin/zsh','-f','.engineering/tests/catalog.zsh']),
    ('answer feedback', P + ['.engineering/tests/stream/test_feedback.py']),
    ('prompt history and migration', P + ['.engineering/tests/stream/test_prompts.py']),
    ('WebKit prompt library', ['/bin/zsh','-f','.engineering/tests/prompts.zsh']),
    ('Unicode chat search', P + ['.engineering/tests/stream/test_search.py']),
    ('WebKit search', ['/bin/zsh','-f','.engineering/tests/search.zsh']),
    ('chat import and export', P + ['.engineering/tests/stream/test_roundtrip.py']),
    ('branch fidelity and temporary chats', P + ['.engineering/tests/stream/test_branch.py']),
    ('stop and recovery', P + ['.engineering/tests/stream/test_stop_retry.py']),
    ('WebKit stream, retry, branch and export', ['/bin/zsh','-f','.engineering/tests/stream.zsh']),
    ('interrupted downloads', P + ['.engineering/tests/download/test_transfer.py']),
    ('model removal and discard', P + ['.engineering/tests/download/test_remove.py']),
    ('storage and recommendation rules', P + ['tests/test_models.py']),
    ('chat storage', P + ['tests/test_store.py']),
    ('chat versions', P + ['tests/test_chats.py']),
    ('attachment preparation', P + ['tests/test_attachments.py']),
    ('attachment formats and refusals', P + ['.engineering/tests/attach/test_formats.py']),
    ('text contrast of every theme', P + ['.engineering/tests/ui/test_contrast.py']),
    ('composer state', P + ['.engineering/tests/composer/test_composer.py']),
    ('quit and window close', P + ['.engineering/tests/composer/test_quit.py']),
    ('native entry point', P + ['.engineering/tests/test_launcher.py']),
    ('profile preservation', P + ['.engineering/tests/test_preserve.py']),
    ('synthetic release metadata', P + ['.engineering/preflight/test_updatepreflight.py']),
    ('bundle version equality', P + ['.engineering/tests/version_binding.py','.engineering/preflight']),
    ('synthetic policy checks', P + ['.engineering/inspection/test_bundleinspect.py']),
    ('conflicting verdicts', P + ['.engineering/tests/assessment_conflicts.py','.engineering/inspection']),
    ('active transfer display', ['/bin/zsh','-f','.engineering/tests/transfer.zsh']),
    ('WebKit model removal and discard', ['/bin/zsh','-f','.engineering/tests/remove.zsh']),
    ('WebKit attachments with a stand-in engine', ['/bin/zsh','-f','.engineering/tests/attachwin.zsh']),
    ('WebKit PDF attachments, protected and damaged PDFs, chat switching', ['/bin/zsh','-f','.engineering/tests/pdfwin.zsh']),
    ('WebKit model file verification with a synthetic model', ['/bin/zsh','-f','.engineering/tests/modelverify.zsh']),
    ('WebKit simulated permission states', ['/bin/zsh','-f','.engineering/tests/permstates.zsh']),
    ('WebKit Word, Excel, PowerPoint, HEIC and CSV attachments; damaged and protected documents', ['/bin/zsh','-f','.engineering/tests/formatswin.zsh']),
    ('Chat store opened with a damaged file or damaged records', P + ['.engineering/tests/store/test_damage.py']),
    ('Long documents: the model is told what was not read', P + ['.engineering/tests/attach/test_long.py']),
    ('Which requests point at a file (check on the model guessing a text file)', P + ['.engineering/tests/test_names_a_file.py']),
    ('Copied Files line removed from the answer being written', P + ['.engineering/tests/store/test_streamed.py']),
    ('Forty turns in one chat with stops and attachments, stand-in engine', ['/bin/zsh', '-f', '.engineering/tests/turnswin.zsh', '40']),
    ('Copied Files line never shown in the window', ['/bin/zsh', '-f', '.engineering/tests/fileslinewin.zsh', 'files']),
    ('WebKit injected fault: damaged settings and records', ['/bin/zsh','-f','.engineering/tests/faultswin.zsh','settings']),
    ('WebKit injected fault: history file that is not a database', ['/bin/zsh','-f','.engineering/tests/faultswin.zsh','garbage']),
    ('WebKit injected fault: history file cut short', ['/bin/zsh','-f','.engineering/tests/faultswin.zsh','cut']),
    ('WebKit injected fault: full disk while attaching, sending and saving a setting', ['/bin/zsh','-f','.engineering/tests/faultswin.zsh','diskfull']),
    ('WebKit keyboard-only pass with real key events', ['/bin/zsh','-f','.engineering/tests/keyswin.zsh']),
    ('WebKit diagnostics, crashes and safe mode with a stand-in engine', ['/bin/zsh','-f','.engineering/tests/healthwin.zsh']),
    ('terminate signal: drafts kept, clean ending, engine stopped', ['/bin/zsh','-f','.engineering/tests/sigterm.zsh']),
    ('Computer and Browse steps: permissions, limits, records, stopping, refusals', P + ['tests/test_gate.py']),
    ('Computer mode in the window with the real helper, a made-up app and a scripted model; repeated without a model', ['/bin/zsh','-f','.engineering/tests/gatewin.zsh']),
    ('Agent tasks started from the chat box, with refusals, a crash and no model', ['/bin/zsh','-f','.engineering/tests/chatagent.zsh']),
    ('Performance page with real readings, and what each mode starts a message with', ['/bin/zsh','-f','.engineering/tests/power.zsh']),
    ('PerfLimiter in the window with a made-up plctl: missing, reconnected, adapting, quitting; every started program is allowed', ['/bin/zsh','-f','.engineering/tests/perflimiter.zsh']),
    ('WebKit long chat list', ['/bin/zsh','-f','.engineering/tests/longlist.zsh']),
    ('What DENBOX AI records under the report of a coding task: a false claim, an imitation, Stop, a killed app', ['/bin/zsh','-f','.engineering/tests/recordwin.zsh']),
    ('Help with no model and no network', ['/bin/zsh','-f','.engineering/tests/helpwin.zsh']),
    ('WebKit settings search', ['/bin/zsh','-f','.engineering/tests/settingsfind.zsh']),
    ('WebKit accessible names and announcements', ['/bin/zsh','-f','.engineering/tests/a11y.zsh']),
    ('WebKit picture-making card', ['/bin/zsh','-f','.engineering/tests/making.zsh']),
    ('WebKit keyboard pass over dialogs, menus and Preferences', ['/bin/zsh','-f','.engineering/tests/keysall.zsh']),
    ('A chat of an older version and a cloud model in the window', ['/bin/zsh','-f','.engineering/tests/olderwin.zsh']),
    ('offline setup and model selection', ['/bin/zsh','-f','.engineering/tests/offline.zsh']),
]

def run():
    if (ROOT/'studio.py').read_bytes() != (ROOT/'release.py').read_bytes():
        sys.exit('Development and release sources differ.')
    failures = []
    for label, argv in SUITES:
        start = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, timeout=90)
        except subprocess.TimeoutExpired:
            failures.append(label)
            print('TIMEOUT', label, flush=True)
            continue
        if result.returncode:
            failures.append(label)
            print(result.stdout[-1800:])
        for line in result.stdout.splitlines():
            if 'KNOWN GAP' in line:
                print(line)
        print('FAIL' if result.returncode else 'PASS', label, f'{time.monotonic()-start:.2f}s', flush=True)
    if failures:
        sys.exit('Failed suites: ' + ', '.join(failures))

if __name__=='__main__':
    run()
