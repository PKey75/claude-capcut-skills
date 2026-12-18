---
name: reel-cut
description: Rough-cut a raw talking-head clip inside CapCut desktop on a Mac (last clean take of every line, every pause of 4+ frames out, restarts out, tight starts, full word endings) and then add J-cuts, with the CapCut timeline visibly updating. Use for /reel-cut, "rough cut", "cut the bad takes", "remove silences", "do the J-cuts".
---

# Reel cut: rough cut + J-cuts in CapCut

The tool is the `tool` folder next to this file (the base directory shown when this skill loads, plus `/tool`; this is where the plugin installed it).
Run every command from inside that folder, with the skills Python: `~/.capcut-skills/venv/bin/python` (made by the
capcut-setup skill; it lives outside the plugin so updates never delete it).
The cut rules in plain words: `CUT_RULES.md` next to this file. Do NOT read it before acting; the two commands below
already apply every rule. Read it only when a step fails or the user asks why a cut landed where it did.

How the on-screen update works (the "reload"): CapCut only reads a project file when the project opens. So the tool
freezes the screen with a screenshot, closes the open project (menu CapCut > Back to home page), writes the new
timeline into the project file, clicks the project's tile on CapCut's home screen to reopen it, and drops the freeze.
The user sees the timeline jump from before to after in about a second.

## What must be true before any cut
- The user named ONE project. It holds one raw talking-head clip on the main track, not edited yet. English speech.
  A 30 fps project (the cut maths is on a 30 fps grid).
- It is a duplicate or a test project. Ask once: "Is this a copy? I will change the timeline." The tool also saves a
  backup of the project folder before every write (`~/.capcut-skills/data/capcut-backups/`).
- CapCut desktop is open ON that project, in front, with English menus, on a Retina screen.
- For the few seconds of the cut the user keeps hands off the mouse and keyboard: the tool does one real mouse click.
- Only touch the project the user names. Never run `cut` when another app is in front or the user is typing.

## First time on this Mac, or when a CapCut step fails: preflight (about a minute)
Never change a system setting yourself. Say exactly what to switch on and where.
1. `~/.capcut-skills/venv/bin/python selfcheck.py` (safe: it does not touch CapCut). Fix what it marks MISSING, asking first.
2. Permissions. They belong to the app Claude Code runs in (Terminal, iTerm, the Claude desktop app...) and apply
   only after that app is fully quit and reopened. CapCut must be running with the project open for these checks.
   - Accessibility + Automation:
     `osascript -e 'tell application "System Events" to tell process "CapCut" to get name of menu bar items of menu bar 1'`
     Error -1719 / -25211 / "not allowed assistive access": System Settings > Privacy & Security > Accessibility > add
     the app. Error -1743 / "not authorized to send Apple events": Automation > the app > allow System Events and CapCut.
   - The menu the reload needs (must print `true`):
     `osascript -e 'tell application "System Events" to tell process "CapCut" to exists menu item "Back to home page" of menu 1 of menu bar item "CapCut" of menu bar 1'`
     `false` means CapCut is not in English or this CapCut version names the menu differently. STOP: do not run `cut`.
     Tell the user the reload cannot work on this CapCut as it is.
   - Screen Recording: `screencapture -x /tmp/rc_pf.png && ~/.capcut-skills/bin/ocr /tmp/rc_pf.png | head -c 300`
     It must print words that are inside the CapCut window. Nothing, or only the menu bar: Screen Recording > add the app.
   - Retina: `system_profiler SPDisplaysDataType | grep -iE "resolution|looks like|retina"`. The screen CapCut is on
     must be Retina (2x: "Retina", or "UI Looks like" is half of "Resolution"). On a 1x monitor the tool would click
     in the wrong place. STOP and ask the user to move CapCut to the Retina screen.
3. Projects folder: `~/.capcut-skills/venv/bin/python capcut_live.py status "<project folder>"`. "STOP: no project folder": the folder
   name can differ from the project name. List the folder names in `capcut_projects` (see `config.json`, or `~/.capcut-skills/config.json` if it exists) and pick the
   one whose `draft_info.json` holds the user's clip path. If the whole folder is missing, find where this CapCut keeps
   its projects and put that path in `~/.capcut-skills/config.json` as `capcut_projects`.
4. Timecode position (different on every screen and window layout). With the project open and CapCut in front:
   `~/.capcut-skills/venv/bin/python capcut_screen.py` prints `tc`. Check it: `screencapture -x -R "<tc>" /tmp/rc_tc.png && ~/.capcut-skills/bin/ocr /tmp/rc_tc.png`
   must print two timecodes (playhead, then total length), like `00:00:00:00 00:02:06:11`. Put that value in
   `~/.capcut-skills/config.json` as `timecode_region` (create the file with just that key if it does not exist). If it does not print both, take a screenshot, find the pair under the player
   and try regions (x,y,w,h in screen points = screenshot pixels / 2) until it does.
   Redo this step, and delete `tile_cache.json`, whenever the CapCut window was moved or resized or the screen changed.
Report in one line: "All set: I can control CapCut and see the screen" or exactly what is missing.

## Steps (first visible result fast, short replies, no narrated plans)
1. **Analyze.** Start it the moment you have the project; say one line while it runs ("listening to the clip").
   `~/.capcut-skills/venv/bin/python reel_cut.py analyze "<project folder>"` prints numbered phrases with times and words.
   The first run on a Mac downloads the speech model (about 1.5 GB, once). After that about 10 s per 30 s of clip;
   cached per clip, so a second run is instant.
2. **Take plan** (your judgment, keep it SHORT): the last complete take of every line; drop false starts, repeats,
   "so / you know", lines that do not move the reel (as proposals). Keep the hook whole and the call to action.
   Show a compact list: kept lines in order (number, a few words) + dropped ones in one line + the length.
   **Wait for the user's OK** ("drop 4", "keep the second take").
3. **Cut on screen** (one command: exact pieces, automatic restart pass, check, then the reload). CapCut in front,
   the project open, hands off:
   `~/.capcut-skills/venv/bin/python reel_cut.py cut "<project folder>" "<project name as shown on CapCut's home screen>" "1,3,7-9,12"`
   It prints pieces + length + any restarts it dropped + the check result. Say: "<N> pieces, <raw> to <cut> s."
   The very first cut on a Mac shows CapCut's home screen for a moment (it learns where the project tile is).
4. **J-cuts:** the same command with `--jcuts` (the timeline blinks once more). Or do 3 + 4 together with `--jcuts`
   if the user asked for both.
5. Tell the user where the backup is (`~/.capcut-skills/data/capcut-backups/<folder>__<date-time>`, newest = before the last write).
   The analysis is in `~/.capcut-skills/data/reel-cache/<clip>/` (phrases.json, keeps.json, pieces.txt, caption_plan.json).

## When the user fixes a cut by hand
Read the saved project (`draft_info.json`; CapCut saves it when the user goes to the home screen), measure exactly
what changed (frames, level at the cut, which take) and say the rule you learned in one line. Add it to
`CUT_RULES.md` under "Your own rules".

## When something goes wrong
- **The screen looks frozen** (a still picture, clicks seem to do nothing): run `pkill curtain` at once. The freeze is
  a screenshot shown on top of everything; it stays up if the tool stops in the middle. Then look at CapCut and say
  what state the project is in.
- **"CUT FAILED ... MISMATCH"** after a wait of a minute or more, but the timeline in CapCut did change: the cut is in.
  Only the length check failed, because `timecode_region` does not match this screen. Redo preflight step 4.
- **"tile ... not found on Home"** or "project did not open": the cut is already written. Ask the user to open the
  project by hand from CapCut's home screen, then delete `~/.capcut-skills/tile_cache.json`. The tile is found by reading the project
  name on screen: names with emoji or non-Latin letters fail; ask the user to rename the project to plain letters.
- **A different project opened:** the remembered tile position is stale. Delete `~/.capcut-skills/tile_cache.json`; the user opens the
  right project by hand; the next cut learns the position again.
- **No freeze wanted, or the freeze misbehaves:** `~/.capcut-skills/venv/bin/python fast_edit.py "<folder>" "<project name>" ~/.capcut-skills/data/reel-cache/<clip>/keeps.json [--jcuts]`
  does the same cut with the home screen visible for a few seconds.
- **Undo:** `~/.capcut-skills/venv/bin/python instant_edit.py "<folder>" "<project name>" --restore "<backup folder>"` puts a backup back.
  Or, with the project closed in CapCut, copy the backup's `draft_info.json` files back by hand.
- **The transcript loops** ("as as as"): `~/.capcut-skills/venv/bin/python transcribe_patch.py <wav> <from s> <to s> <out.json>` for that span.
- **"osascript: ..." errors:** a permission is missing or CapCut is not running: preflight step 2.

## Always end with the next step

The user should never have to remember a command. End every run (finished, or stopped with a fix) with one short
block they can copy, filled in with the REAL names from this run (their project name, their preset name), never with
placeholders when you know the name. Exactly this shape, plain words, no other text after it:

Next step:
To {goal}, type:
{line}

Give at most two of these. The slash form of every command starts with the plugin name: `/capcut-skills:`.

After a cut, list the user's saved caption presets (`python3 <this plugin's skills folder>/auto-caption/scripts/ppc.py presets`,
newest first) and end with:

Next step:
To caption this video with your own caption style, type:
Auto-caption using "<their newest preset name>"     (or: /capcut-skills:auto-caption <their newest preset name>)

If they have no saved preset, say first: build one caption style in CapCut and save it as a preset; its name is shown
under "My presets".
