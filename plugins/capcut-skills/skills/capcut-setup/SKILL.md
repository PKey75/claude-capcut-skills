---
name: capcut-setup
description: One-time setup for the Claude + CapCut skills (capcut-find, reel-cut, auto-caption) on a Mac. Use when the user says "set up my CapCut skills", "install the CapCut skills", "finish the CapCut setup", or when reel-cut or auto-caption stop because the speech environment or the helper tools are missing.
---

# CapCut skills setup

Go step by step and tell the user in plain words what you are doing. Ask before you install or download anything.
During setup never open, change or control CapCut or any CapCut project. Never change a system setting yourself.

The three skills sit next to this one in the same plugin: `capcut-find`, `reel-cut` and `auto-caption`. In the steps
below, SKILLS means the folder that holds this skill's folder (this skill's base directory, one level up). So
`SKILLS/reel-cut/tool` is the reel-cut tool folder.

1. Read the SKILL.md of capcut-find, reel-cut and auto-caption in SKILLS first.
2. Check the Mac. It must be a Mac with Apple Silicon (`uname -m` says arm64). Check that python3, swiftc and ffmpeg
   exist and tell the user which are missing. For each missing one, tell the one command that installs it (python3 and
   swiftc come with `xcode-select --install`, ffmpeg with `brew install ffmpeg`) and wait for the user's yes before you
   run it.
Everything the setup installs goes into one fixed folder, `~/.capcut-skills`, outside the plugin, so plugin updates
never delete it and never download it again.

3. From inside SKILLS/reel-cut/tool build the five small helpers from their Swift source into `~/.capcut-skills/bin`:
   `mkdir -p ~/.capcut-skills/bin && for f in click curtain ocr ocrfind ocrboxes; do swiftc -O $f.swift -o ~/.capcut-skills/bin/$f; done`
4. Make the Python environment in `~/.capcut-skills/venv`. Ask first, with the total: about 2 GB, once (0.6 GB now, and the speech model (Whisper large-v3 turbo, about 1.5 GB) downloads once, the first time a clip is cut). pip prints "mlx-whisper requires torch, which is not installed": that is expected and fine, transcription does not use torch (it is left out on purpose, it would add 0.7 GB):
   `python3 -m venv ~/.capcut-skills/venv && ~/.capcut-skills/venv/bin/pip install --upgrade pip && ~/.capcut-skills/venv/bin/pip install mlx-whisper --no-deps && ~/.capcut-skills/venv/bin/pip install mlx numba numpy scipy tiktoken huggingface_hub more-itertools tqdm`
   If that fails with the default python3, use Apple's own /usr/bin/python3 for the first part instead.
   auto-caption uses this same environment. Do not make a second one. If `~/.capcut-skills/venv` already works
   (`~/.capcut-skills/venv/bin/python -c "import mlx_whisper, numpy"`), skip this step.
5. Look at config.json in SKILLS/reel-cut/tool (the defaults). If the folder in "capcut_projects" does not exist on this
   Mac, find where CapCut keeps its projects. If CapCut was never opened on this Mac (no projects anywhere), ask the
   user to open CapCut once and make one project, then go on. Otherwise find it (look at folder names only, do not open any project), tell the user what
   you would change and wait for the yes, then write it to `~/.capcut-skills/config.json` as
   `{"capcut_projects": "<folder>"}`. Never edit the defaults file. Leave "timecode_region" as it is for now.
6. Run the safe self-check from inside SKILLS/reel-cut/tool: `~/.capcut-skills/venv/bin/python selfcheck.py`. It does not touch CapCut. Tell the result in
   plain words. Fix what it marks MISSING, asking first.
7. Run the safe self-check of the captions: `python3 SKILLS/auto-caption/scripts/ppc.py selfcheck`. It opens no
   project and does not touch CapCut. Tell the result in plain words and how many saved presets it found. If it says
   the Fade In and Fade Out animations are missing, say it is optional: captions still work, with hard cuts; one
   click in CapCut (the fix it prints) gives the soft crossfade.
8. Check that the project finder runs: `python3 SKILLS/capcut-find/scripts/capcut_find.py --where`. It only prints the
   folder where CapCut keeps projects.
9. **Mac permissions.** Name the app Claude Code runs in (`echo $TERM_PROGRAM`: Apple_Terminal = Terminal,
   iTerm.app = iTerm, vscode = Visual Studio Code or Cursor; the Claude app = Claude; empty = ask the user which app they run Claude Code in). Open the two pages for the user,
   one at a time, and ask them to switch that app on in each (you never switch it yourself):
   `open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"` (Accessibility), then
   `open "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"` (Screen Recording).
   If the app is not in the list, they click +, pick it and switch it on. The third one, Automation, asks by itself
   the first time a cut runs: they click OK.
10. Finish with a short list: what is installed, and anything still missing. Then tell the user to quit Claude Code's
   app completely and open it again (the permissions need it, and it loads the skills), then try, on a test project:
   `cut my CapCut project NAME OF YOUR TEST PROJECT` (or `/capcut-skills:reel-cut NAME OF YOUR TEST PROJECT`), then `Auto-caption using "NAME OF YOUR PRESET"` (or `/capcut-skills:auto-caption`). Finding a project: `find my CapCut project NAME` (or `/capcut-skills:capcut-find`).
   Remind them that their caption style must be saved as a preset in CapCut first, and that the name to type is the one
   shown under "My presets".

Note: the Python environment, the helpers, the backups and your settings live in `~/.capcut-skills`. A plugin update
keeps them. To remove everything later, delete that folder after uninstalling the plugin.

## Always end with the next step

The user should never have to remember a command. End every run (finished, or stopped with a fix) with one short
block they can copy, filled in with the REAL names from this run (their project name, their preset name), never with
placeholders when you know the name. Exactly this shape, plain words, no other text after it:

Next step:
To {goal}, type:
{line}

Give at most two of these. The slash form of every command starts with the plugin name: `/capcut-skills:`.

After setup, run `python3 SKILLS/capcut-find/scripts/capcut_find.py` and take the newest project name, then end with:

Next step:
To cut your raw clip with J-cuts (try it on a copy of a project first), type:
cut my CapCut project <newest project name>     (or: /capcut-skills:reel-cut <newest project name>)

If there are no projects yet, tell them to make one in CapCut with one raw talking-head clip first.
