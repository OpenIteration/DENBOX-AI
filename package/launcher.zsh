#!/bin/zsh
# DENBOX AI launcher (embedded in Contents/Resources by the native launcher).
# The program and its Python runtime are inside this app and are never changed. Chats, files, settings and
# downloaded models live in the data folder. Nothing else needs to be installed.
# Optional: on a Mac that already has the Harbor runtime (oMLX, an oMLX model, picture, video and speech
# engines), those are linked so they keep working. They are never copied, changed or downloaded here.
# The app keeps its own files private. What Code, its terminal and the agent's commands make in the owner's projects gets the owner's usual rights.
export DENBOX_UMASK="${DENBOX_UMASK:-$(umask)}"
umask 077
setopt null_glob
CODE="${0:A:h:h}/Resources/denbox"
RUNTIME="${0:A:h:h}/Resources/runtime"
DATA="${DENBOX_HOME:-$HOME/Library/Application Support/DENBOX AI}"
EXTRAS="${DENBOX_RUNTIME:-$HOME/Library/Application Support/HarborLocal}"
OPTIONAL=(oMLX.app Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP image video speech flux ltx gemma whisper)

note() { print -r -- "$(date '+%F %T') launcher: $1" >>"$DATA/app.log" }

ask() {
  [[ -n "${DENBOX_HEADLESS:-}" ]] && { print -r -- "$1" >&2; return 1 }
  /usr/bin/osascript - "$1" "$2" <<'EOF' 2>/dev/null
on run argv
  if item 2 of argv is "" then
    display dialog (item 1 of argv) with title "DENBOX AI" buttons {"OK"} default button 1 with icon note
    return "OK"
  end if
  set b to button returned of (display dialog (item 1 of argv) with title "DENBOX AI" buttons {"Quit", item 2 of argv} default button 2 cancel button "Quit" with icon caution)
  return b
end run
EOF
}

# From Finder nobody sees what mkdir and chmod print, so the reason is said in a message.
mkdir -p "$DATA" && chmod 700 "$DATA" || {
  ask "DENBOX AI cannot prepare its data folder: $DATA. Check the permissions of this folder and of the folder it is in, and the free space on the disk. Then start DENBOX AI again." "OK"
  exit 1
}
# Check before the first note or redirect. A linked log could modify an unrelated file.
if [[ -L "$DATA/app.log" || ( -e "$DATA/app.log" && ! -f "$DATA/app.log" ) ]]; then
  ask "DENBOX AI cannot write its log safely. Move the unexpected app.log out of the data folder and retry. It was left untouched." "OK"
  exit 3
fi
[[ -d "$CODE" && -f "$CODE/release.py" && -x "$RUNTIME/bin/python3" ]] || { ask "This copy of DENBOX AI is incomplete. Download it again." "OK"; exit 1 }
[[ "$(/usr/bin/uname -m)" == arm64 ]] || { ask "DENBOX AI needs a Mac with Apple silicon (M1 or later)." "OK"; exit 1 }
# One copy runs at a time. If there is one already, for example when a new version is started straight from its disk
# image, the links below must stay as they are: the running copy works through them. The lock is the one that
# release.py holds while it runs. A copy that is just quitting gets three seconds.
if [[ -f "$DATA/instance" && ! -L "$DATA/instance" && "$("$RUNTIME/bin/python3" -I -c '
import fcntl, sys, time
f = open(sys.argv[1], "a")
for n in range(16):
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
    except BlockingIOError: time.sleep(.2)
else: print("taken")' "$DATA/instance" 2>/dev/null)" == taken ]]; then
  running="$(readlink "$DATA/denbox-runtime")"; running="${running%/Contents/Resources/runtime}"
  note "another copy is running: $running"
  if [[ "$running" != "${CODE:h:h:h}" ]]; then
    ask "DENBOX AI is already open, so this second copy was not started. To use this copy, quit DENBOX AI first and then start this copy again." "" >/dev/null
  fi
  if [[ -n "${DENBOX_HEADLESS:-}" ]]; then print -r -- "front: $running" >&2
  elif [[ "$running" == *.app && -d "$running" ]]; then /usr/bin/open "$running"
  fi
  exit 4
fi
# Rotate the log so it never grows without bound (one older copy is kept). Only plain files are rotated:
# if app.log.1 is a folder or a link, it belongs to the person and the log is left to grow instead.
if [[ -f "$DATA/app.log" && ! -L "$DATA/app.log" && $(stat -f %z "$DATA/app.log") -gt 5000000 ]]; then
  if [[ ! -L "$DATA/app.log.1" && ( -f "$DATA/app.log.1" || ! -e "$DATA/app.log.1" ) ]]; then mv -f "$DATA/app.log" "$DATA/app.log.1"
  else note "not rotating app.log: app.log.1 is not a plain file and was left untouched"; fi
fi

# Point the data folder at this copy of the code and at the runtime. The launcher identifies managed
# links by their names and destination patterns. Hand-created links with identical patterns are indistinguishable.
#
# ours NAME: true when $DATA/NAME is a link made by this launcher, by any version of it or any copy of the app.
# Such a link always points to an item with the link's own name: code to <an app>/Contents/Resources/denbox/NAME,
# the runtime to <an app>/Contents/Resources/runtime, engines, the lock and the old .venv to <a runtime>/NAME.
ours() {
  [[ -L "$DATA/$1" ]] || return 1
  local t; t="$(readlink "$DATA/$1")" || return 1
  if [[ "$1" == denbox-runtime ]]; then [[ "$t" == */Contents/Resources/runtime ]]
  elif [[ "$1" == .venv || "$1" == gpu.lock ]] || (( ${OPTIONAL[(Ie)$1]} )); then [[ "$t" == */"$1" ]]
  else [[ "$t" == */Contents/Resources/denbox/"$1" ]]
  fi
}

# 1. Decide every link first. Nothing is changed in this step.
typeset -A want
for f in "$CODE"/*; do want+=("${f:t}" "$f"); done
want+=(denbox-runtime "$RUNTIME")
for a in $OPTIONAL; do [[ -e "$EXTRAS/$a" ]] && want+=("$a" "$EXTRAS/$a"); done
# One GPU lock per Mac: shared with an existing Harbor runtime when there is one.
[[ -f "$EXTRAS/gpu.lock" && ( -L "$DATA/gpu.lock" || ! -e "$DATA/gpu.lock" ) ]] && want+=(gpu.lock "$EXTRAS/gpu.lock")

# 2. Look for anything in the way: a real file or folder, or a link the launcher did not make. If there is one,
#    stop before changing anything, so the data folder is never left half pointing at this copy.
blocked=()
for n in ${(ok)want}; do
  if [[ -L "$DATA/$n" ]]; then
    ours "$n" || [[ "$(readlink "$DATA/$n")" == "${want[$n]}" ]] || { note "refusing to replace $DATA/$n, which is a link to something else"; blocked+=("$n") }
  elif [[ -e "$DATA/$n" ]]; then note "refusing to replace $DATA/$n, which is not a link"; blocked+=("$n")
  fi
done
# The program opens gpu.lock for writing, so a link there that leads to something else must not be followed.
if [[ -L "$DATA/gpu.lock" && -z "${want[gpu.lock]:-}" ]] && ! ours gpu.lock; then
  note "refusing to use $DATA/gpu.lock, which is a link to something else"; blocked+=(gpu.lock)
fi
if (( $#blocked == 1 )); then ask "DENBOX AI found an unexpected file in its data folder: ${blocked[1]}. It was left untouched." "OK"; exit 3
elif (( $#blocked )); then ask "DENBOX AI found unexpected items in its data folder: ${(j:, :)blocked}. They were left untouched." "OK"; exit 3
fi

# 3. Remove links of ours that are no longer wanted (a file dropped from this version, an engine that was removed,
#    the .venv link of version 0.9.0). A lock link of ours that still works is kept, as before.
for l in "$DATA"/*(@) "$DATA"/.*(@); do
  n="${l:t}"
  (( ${+want[$n]} )) && continue
  ours "$n" || continue
  [[ "$n" == gpu.lock && -e "$l" ]] && continue
  rm -f "$l"
done

# 4. Make the links.
# A link that is right already is left alone: on a full disk it could be taken away and not made again.
for n in ${(ok)want}; do
  [[ -L "$DATA/$n" && "$(readlink "$DATA/$n")" == "${want[$n]}" ]] && continue
  ln -sfn "${want[$n]}" "$DATA/$n" || { ask "DENBOX AI could not prepare its data folder. If this Mac's disk is full, free some space and start DENBOX AI again. Your chats and files are still there." "OK"; exit 3 }
done
[[ -e "$DATA/gpu.lock" || -L "$DATA/gpu.lock" ]] || : >"$DATA/gpu.lock"
mkdir -p "$DATA/artifacts" "$DATA/hf-local"
note "starting from ${CODE:h:h:h}; extras from ${EXTRAS} where present"
cd "$DATA" || exit 1
exec ./denbox-runtime/bin/python3 -I release.py >>app.log 2>&1
