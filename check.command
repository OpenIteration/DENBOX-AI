#!/bin/zsh
set -eu
umask 077
export DENBOX_NO_KEYCHAIN=1   # no test may reach the Keychain of this Mac; extend.py then refuses it
cd "${0:A:h}"
H="$HOME/Library/Application Support/HarborLocal"
P="${DENBOX_PY:-$PWD/build/runtime/bin/python3}"; [[ -x "$P" ]] || P="$H/.venv/bin/python"
"$P" -I - <<'PY'
from pathlib import Path
for path in [*Path('.').glob('*.py'), *Path('tests').glob('*.py')]:
    compile(path.read_bytes(),str(path),'exec')
assert Path('studio.py').read_bytes()==Path('release.py').read_bytes(), "Keep studio.py and release.py synchronized"
assert not Path('built.html').is_symlink(), "Refusing a linked output"
# The tests read built.html. One that is older than the page files would have them test a page that is not the one.
import runpy
assert Path('built.html').read_text()==runpy.run_path('bundle.py')['build'](), "built.html is not what bundle.py builds from the page files now: run bundle.py first"
PY
# A test in which macOS reads pictures. 75: macOS itself refused that (tests/real_vision.py). It gets two more tries as a new process; after that it is counted, and check.command does not pass.
REFUSED=()
vision() {
  local n rc
  for n in 1 2 3; do
    rc=0; "$P" -I "$1" || rc=$?
    (( rc == 75 )) || return $rc
    (( n == 3 )) || sleep 20
  done
  REFUSED+=("$1"); echo "NOT CHECKED: $1, macOS refused to read pictures"
}
# A test that could check only a part of what it is for says PARTIAL or SKIPPED. That is named at the end, and is no pass unless
# DENBOX_PARTIAL_OK says that this computer cannot do that part (GitHub's runner has no Accessibility permission for the app's helper).
PARTLY=()
part() {
  local out rc=0
  out="$("$P" -I "$1" 2>&1)" || rc=$?
  print -r -- "$out"
  (( rc )) && return $rc
  [[ "$out" != *PARTIAL* && "$out" != *SKIPPED* ]] || PARTLY+=("$1")
}
"$P" -I tests/test_names.py
"$P" -I tests/test_store.py
"$P" -I tests/test_linked_core.py
"$P" -I tests/test_linked_extract.py
"$P" -I tests/test_linked_store.py
"$P" -I tests/test_linked_cases.py
"$P" -I tests/test_linked_export.py
"$P" -I tests/test_linked.py
"$P" -I tests/test_linked_page.py
"$P" -I tests/test_flow_page.py
"$P" -I tests/test_scene_store.py
"$P" -I tests/test_scene.py
"$P" -I tests/test_scene_page.py
# The modules of the 3D workspace on their own. They need Node.js 20 or later, which the app itself does not: without it they are named at the end, and the page above was still tested.
NONODE=()
for t in tests/scene/*.test.mjs; do
  if command -v node >/dev/null && (( $(node -p 'process.versions.node.split(".")[0]') >= 20 )); then node "$t"; else NONODE+=("$t"); fi
done
"$P" -I tests/test_numbers.py
"$P" -I tests/test_longchat.py
vision tests/test_attachments.py
vision tests/test_ocr.py
vision tests/test_documents.py
"$P" -I tests/test_refused.py
"$P" -I tests/test_reading.py
"$P" -I tests/test_health.py
"$P" -I tests/test_help.py
"$P" -I tests/test_readings.py
"$P" -I tests/test_models.py
"$P" -I tests/test_runtimes.py
"$P" -I tests/test_gguf.py
"$P" -I tests/test_lying.py
"$P" -I tests/test_llama.py
"$P" -I tests/test_servers.py
"$P" -I tests/test_tested.py
"$P" -I tests/test_adapters.py
"$P" -I tests/qualify_mlx.py --quick
"$P" -I tests/test_probes.py
"$P" -I tests/test_bench.py
"$P" -I tests/test_benchcases.py
"$P" -I tests/test_catalog.py
"$P" -I tests/test_variants.py
"$P" -I tests/test_downloads.py
"$P" -I tests/test_chats.py
"$P" -I tests/test_chatfiles.py
"$P" -I tests/test_chatpage.py
"$P" -I tests/test_donate.py
"$P" -I tests/test_backup.py
"$P" -I tests/test_backup_whole.py
"$P" -I tests/test_stage.py
"$P" -I tests/test_menu.py
"$P" -I tests/test_restore.py
"$P" -I tests/test_repairs.py
"$P" -I tests/test_erase.py
"$P" -I tests/test_doctor.py
"$P" -I tests/test_folder_check.py
"$P" -I tests/test_own_code.py
"$P" -I tests/test_left_out.py
"$P" -I tests/test_redact.py
"$P" -I tests/test_scan_release.py
"$P" -I tests/test_lock.py
"$P" -I tests/test_workflows.py
"$P" -I tests/test_gpl.py
"$P" -I tests/test_origins.py
"$P" -I tests/test_licences.py
"$P" -I tests/test_readme.py
"$P" -I tests/test_sources.py
vision tests/test_cases.py
"$P" -I tests/test_case_checks.py
"$P" -I tests/test_casedocs.py
"$P" -I tests/test_kept_whole.py
vision tests/test_scans.py
vision tests/test_knowledge.py
"$P" -I tests/test_citations.py
vision tests/test_assistants.py
"$P" -I tests/test_characters.py
"$P" -I tests/test_icon.py
"$P" -I tests/test_alive.py
"$P" -I tests/test_waitfigure.py
"$P" -I tests/test_restpage.py
"$P" -I tests/test_voiceover.py
"$P" -I tests/test_codekeys.py
"$P" -I tests/test_focus.py
"$P" -I tests/test_discard.py
"$P" -I tests/test_firstline.py
"$P" -I tests/test_narrow.py
"$P" -I tests/test_name.py
"$P" -I tests/test_compare.py
"$P" -I tests/test_resolve.py
"$P" -I tests/test_savedfiles.py
"$P" -I tests/test_devspace.py
"$P" -I tests/test_agent.py
"$P" -I tests/test_textagent.py
"$P" -I tests/test_steady.py
"$P" -I tests/test_record.py
"$P" -I tests/test_gate.py
"$P" -I tests/test_oncenamed.py
"$P" -I tests/test_evidence.py
"$P" -I tests/test_said.py
"$P" -I tests/test_watch.py
"$P" -I tests/test_netuse.py
"$P" -I tests/test_turn.py
"$P" -I tests/test_beforelookup.py
"$P" -I tests/test_turnpage.py
"$P" -I tests/test_webforms.py
"$P" -I tests/test_formpage.py
"$P" -I tests/test_folder.py
"$P" -I tests/test_checkout.py
part tests/test_work.py
part tests/test_obedient.py
part tests/test_workpage.py
"$P" -I tests/test_lab.py
"$P" -I tests/test_improve.py
"$P" -I tests/test_toolindex.py
part tests/test_runview.py
part tests/test_labpage.py
"$P" -I tests/test_team.py
part tests/test_teampage.py
"$P" -I tests/test_searchers.py
"$P" -I tests/test_takeover.py
"$P" -I tests/test_controls.py
"$P" -I tests/test_ownomlx.py
"$P" -I tests/test_stop.py
"$P" -I tests/test_goal.py
part tests/test_video.py
"$P" -I tests/test_perf.py
"$P" -I tests/test_policy.py
"$P" -I tests/test_companion.py
"$P" -I tests/test_companion_review.py
"$P" -I tests/test_assistantlink.py
"$P" -I tests/test_serve.py
"$P" -I tests/test_serveorder.py
"$P" -I tests/test_servepage.py
"$P" -I tests/test_pull.py
"$P" -I tests/test_flight.py
"$P" -I tests/test_skydive.py
"$P" -I tests/test_restcore.py
"$P" -I tests/test_restfiles.py
"$P" -I tests/test_rest.py
"$P" -I tests/test_restmore.py
"$P" -I tests/test_dorestpage.py
"$P" -I tests/test_compcontrol.py
"$P" -I tests/test_comppage.py
"$P" -I tests/test_flightways.py
"$P" -I tests/test_flightpage.py
"$P" -I tests/test_ready.py
"$P" -I tests/test_launch.py
"$P" -I tests/test_forms.py
"$P" -I tests/test_coverage.py
"$P" -I tests/test_fit.py
"$P" -I tests/test_budget.py
"$P" -I tests/test_compute.py
"$P" -I tests/test_computepage.py
"$P" -I tests/test_earlier.py
"$P" -I tests/test_onefigure.py
"$P" -I tests/test_firstrun.py
"$P" -I tests/test_cancelpage.py
"$P" -I tests/test_modelpage.py
"$P" -I tests/test_firstpage.py
"$P" -I tests/test_newchatpage.py
"$P" -I tests/test_pagemessages.py
"$P" -I tests/test_codepage.py
"$P" -I tests/test_gitpage.py
"$P" -I tests/test_hostpage.py
"$P" -I tests/test_paneledit.py
"$P" -I tests/test_agentpage.py
"$P" -I tests/test_keepplace.py
"$P" -I tests/test_keyboard.py
"$P" -I tests/test_answers.py
"$P" -I tests/test_questions.py
"$P" -I tests/test_limits.py
"$P" -I tests/test_promises.py
"$P" -I tests/test_preview.py
"$P" -I tests/test_madepage.py
"$P" -I tests/test_secondcopy.py
"$P" -I tests/test_pages.py
"$P" -I tests/test_voice.py
"$P" -I tests/test_interrupted.py
"$P" -I tests/test_together.py
"$P" -I tests/test_guard.py
"$P" -I tests/test_memory.py
"$P" -I tests/test_upgrade.py
"$P" -I tests/test_extend.py
"$P" -I tests/test_cloud.py
"$P" -I tests/test_older.py
"$P" -I tests/test_routing.py
"$P" -I tests/test_datapaths.py
"$P" -I tests/test_boundaries.py
"$P" -I tests/test_compat.py
"$P" -I tests/test_connect.py
"$P" -I tests/test_starts.py
"$P" -I tests/test_import.py
"$P" -I tests/test_versions.py
"$P" -I tests/test_samples.py
"$P" -I tests/test_browse.py
"$P" -I tests/test_reachrules.py
"$P" -I tests/test_pagescript.py
"$P" -I tests/test_browsersave.py
"$P" -I tests/test_fields.py
"$P" -I tests/test_labels.py
"$P" -I tests/test_agentasks.py
"$P" -I tests/test_declined.py
"$P" -I tests/test_taskday.py
"$P" -I tests/test_byhand.py
"$P" -I tests/test_caller.py
part tests/test_control.py
part tests/test_targets.py
"$P" -I shared/fixtures/check.py
"$P" -I shared/fixtures/test.py
"$P" -I shared/records/check.py
"$P" -I shared/perf/check.py
"$P" -I shared/perf/test.py
"$P" -I shared/visual/test.py
vision tests/test_shared.py
"$P" -I .engineering/tests/composer/test_composer.py
"$P" -I .engineering/tests/composer/test_quit.py
"$P" -I .engineering/tests/stream/test_branch.py
"$P" -I .engineering/tests/stream/test_feedback.py
"$P" -I .engineering/tests/stream/test_prompts.py
"$P" -I .engineering/tests/stream/test_roundtrip.py
"$P" -I .engineering/tests/stream/test_search.py
"$P" -I .engineering/tests/stream/test_stop_retry.py
"$P" -I .engineering/tests/stream/test_faults.py
"$P" -I .engineering/tests/store/test_damage.py
"$P" -I .engineering/tests/store/test_rescue.py
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc terminal.js tests/test_terminal.js
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc outgoing.js tests/test_outgoing.js
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/test_answer_style.js
"$P" -I bundle.py
(( ! $#NONODE )) || echo "NOT CHECKED, because Node.js 20 or later is not on this computer: $NONODE. The app does not need it."
(( ! $#PARTLY )) || echo "NOT CHECKED in full: $PARTLY ran only in part (see PARTIAL or SKIPPED above)."
if (( $#REFUSED )); then echo "NOT CHECKED, macOS refused to read pictures: $#REFUSED of the tests ($REFUSED). Everything else passed. This is no pass: run check.command again later."; exit 75; fi
if (( $#PARTLY )) && [[ -z "${DENBOX_PARTIAL_OK:-}" ]]; then echo "This is no pass. To go on without these parts, set DENBOX_PARTIAL_OK=1."; exit 75; fi
echo 'Built the development copy only.'
