---
name: auto-caption
description: Caption a CapCut video on a Mac with the user's own saved preset(s). Triggered by "Auto-caption using <PRESET NAME>" (one or more names from CapCut's "My presets", for example: Auto-caption using "Bold Yellow"), by /auto-caption <preset name>, or when the user drops a preset on the timeline and asks for captions ("caption this with my preset", "fill my captions", "make the captions more engaging"). Loads the named presets from the library (or uses the dropped ones), gets word timings from the cut, plans two-line, one-line and word-by-word captions (max 16 characters a line, broken where the sentence breaks), builds one clone of the preset per caption and crossfades them on two tracks - even if they don't say "skill".
---

# Auto-caption using <PRESET NAME>

The user says `Auto-caption using "<preset name>"` (one or more presets saved in CapCut's "My presets"), or drags presets
onto the timeline above the video, and asks for captions. You turn it into a full set of captions in that preset's look.
The preset decides the look (fonts, colours, animation, position); you decide the words, the breaks, the rhythm and the timing.

**Be honest about what this is.** Every caption is a real text layer cloned from the user's own preset.
It is NOT CapCut's auto captions button, and it does not make presets work with that button. Never say it does.

Script: `scripts/ppc.py` next to this file (inside this skill's base directory). Run it with
`python3`. Mac only (Apple Silicon), English speech, a 30 fps project.

It listens with the same speech model and Python environment that the `reel-cut` skill of this pack installs
(`~/.capcut-skills/venv`, made by the capcut-setup skill). Nothing is downloaded a second time. If `reel-cut` is not installed, `words`
stops and says so: run the capcut-setup skill first (the user says "set up my CapCut skills").

First time on this Mac, or when a step fails: `python3 scripts/ppc.py selfcheck`. It opens no project and never
touches CapCut. Fix what it marks MISSING, asking the user first.

## What must be true before you write anything

- The user named ONE project, and it is a duplicate or a test project. Ask once: "Is this a copy? I will add caption
  layers to it." The script also saves a backup of the project folder before every write.
- The video is already cut. Captions follow the main track as it is now (after `/reel-cut` is the usual moment).
- The caption design is saved as a preset in CapCut. The name to type is the one shown under "My presets".
- The user never goes to CapCut's menu. CapCut only saves a project when it closes and overwrites anything written
  while it is open, so every step that writes (`add`, `build`, `xfade`, `save`) closes the open project, writes and
  reopens it by itself: the same reload as `/reel-cut` (the screen freezes for a moment). It needs the permissions
  from setup and CapCut's menus in English. If the reload cannot run, the command stops and says what to do.

## Steps

0. **Which project, which presets.** Every command takes the project's whole name as CapCut shows it; case and
   spaces do not matter ("cut test" finds "CUT TEST"), part of a name is never used. No name given = `open` (the project
   open in CapCut, else the last one edited); say which one you picked. `ppc.py find [text]` lists projects newest
   first, `*` = open in CapCut. Several matches: show them and ask.
   - A preset name the user typed is checked against the library: `ppc.py presets [text]` lists the names. A name
     that does not exist stops with the closest names and the names the user has: show them and ask which one.
     Never guess a preset.
   - No name given: use the preset(s) the user dropped on the timeline (skip `add`).

1. **Make sure the file is current.** Right after `/reel-cut` it is. If the user changed the project by hand since
   (for example dropped the preset on the timeline), run `ppc.py save <project>` first: it closes and reopens the
   project so CapCut saves it. Never ask the user to go to the home screen.
2. **Load the preset(s) by name:** `ppc.py add <project> "<preset name>" ["<name 2>" ...]`. Each lands above the video,
   in the caption zone under the chin (text centred at y -0.40, or `--y <value>`; 0 is the middle of the frame, -1 the
   bottom edge). Skip this when the user dropped the preset by hand.
3. **See what is on the timeline:** `ppc.py inspect <project>`. It prints the preset, its position, and its text slots:
   - `lines`: stacked lines (top first), for example a white line over an accent line.
   - `row`: words side by side, for example a three-word preset.
4. **Word timings:** `ppc.py words <project> [wrong=right ...]`. Fix names the speech model mishears (for example
   `cloth=Claude`). Read the printed transcript; run it again with more fixes if a name is still wrong.
   About 10 seconds per 30 seconds of video. The very first run on a Mac downloads the speech model if reel-cut has
   not done it yet (about 1.5 GB, once).
5. **Draft plan:** `ppc.py plan <project> [--max 16]` writes `caps.json` (it prints the path, in `~/.capcut-skills/auto-caption/cache/`).
6. **Make it engaging (your judgment, the important step).** Edit `caps.json` by hand:
   - Break where the sentence breaks, never after a little word ("a", "the", "to", "of", "your") and never in the middle
     of a name, a number or a fixed phrase ("New York", "version 5.2", "millions of views" stays whole or moves whole).
   - Every line is 16 characters or shorter (or the user's number) including spaces. A single long word may stand alone.
   - Mix the three kinds so the eye keeps moving:
     - `"2"` two lines: explanations ("build your / own style").
     - `"1"` one line, in the accent slot: short statements and labels ("This is how", "Fix number one", "every week").
     - `"w"` one word (or a tight pair) alone and 25 % bigger: rhythm and emphasis. Repeats ("never / ever / ever"),
       the thing being counted ("these / three / things"), the payoff of a line ("high / effort"), the last line of a
       section ("ever / again"), and the call to action ("go / make / some / content"). Use it in short runs, a few per
       video, not everywhere.
   - No punctuation on captions (numbers keep theirs: 5.2, 1,500, 30%). No emoji.
   - Every word that is said appears once, in order. One caption per entry; a "w" run is several entries.
   - For a `row` preset each caption holds at most as many words as the preset has slots.
   - **Several presets** (for example a two-line one and a one-line one): `inspect` lists them as preset 0, 1, ...
     (timeline order). Give each caption `"preset": <index>` and, when it should use only some lines, `"slots": [..]`
     (slot numbers from `inspect`, top first). Example: two-line captions use the two-line preset; statements use the
     one-line preset; word-by-word beats use the big line of the two-line preset alone (`"slots": [0], "scale": 1.0`).
   - **Width:** a line must fit the frame. Big display fonts can draw wider than the script predicts: known ratios are
     in `assets/font_cal.json`. For a font not listed there, build, ask the user to look at the widest caption in
     CapCut, and add the font's ratio (seen width / predicted width) before trusting the widths. Keep big lines under
     about 90 % of the frame; a caption a touch too wide can take `"scale": 0.9` instead of breaking a phrase.
7. **Check:** `ppc.py check <project> [--max 16]`. Fix whatever it reports. A "does not match what is said" error can
   also be the transcript's fault (a small word like "for" was missed): compare with the transcript or run `words`
   again; when the captions are right, correct `words.json` and check again.
8. **Build and crossfade, one command:** `ppc.py build <project> --write --xfade`. It backs the project up, clones the whole preset once per caption (every
   id renewed, so each clone renders on its own), keeps the preset's position and scale, puts the words in, drops
   unused slots, removes the loaded preset clip and adds a `captions` track on top. For a `row` preset it spaces the
   words with even gaps and centres the line. Without `--write` it is a dry run.
9. **The crossfade** (the `--xfade` part; alone: `ppc.py xfade <project> --write`). Captions alternate between two tracks; each starts 4 frames before its
   first word with a 2-frame Fade In, stays up until the next caption has arrived (through pauses), overlaps it by 3 frames
   and leaves with a 2-frame Fade Out. After a silence longer than 1.5 s a caption ends 0.5 s after its last word.
   The words themselves fade in 0.20 s into the caption: the clip arrives first, the words land a beat later.
   If CapCut has not downloaded Fade In and Fade Out yet, it makes hard cuts instead and prints a note: pass the
   note on (one click in CapCut, then `ppc.py xfade <project> --write` gives the soft crossfade).
10. **Look.** The project reopens by itself with the captions on the timeline. Ask the user to look at a few
    captions: a two-line one, a one-line one, a word-by-word run, one after a long pause. Say plainly what you
    checked yourself and what only they can see.

## When short captions never finish their entrance

A caption needs the word delay (0.2 s) plus the preset's own In animation to settle. If a preset has a long In
animation (0.5 s, for example), captions shorter than about 0.8 s never land. After `xfade`, with the project closed
and after a backup, shorten the `type: "in"` animations inside those short captions: 0.25 s when the caption is shorter
than 0.8 s, 0.17 s when it is shorter than 0.5 s. Leave longer captions at the preset's own value. Measure a caption
by its clip on the `captions A` / `captions B` track, not by the text inside it. Walk the clip's
`extra_material_refs` into `materials.drafts` (recursively) to find that caption's animations, and make the same
change in every copy of the timeline the project has (`draft_info.json` and `Timelines/*/draft_info.json`).
Only do this when the user reports the problem, and say what you changed.

## When the user fixes one caption by hand

Close the project, compare that caption with an untouched one of the same kind (positions, scales, keyframes, animations,
durations, text styles) and apply the same change to every caption. Write the rule under "Your own rules" at the end of
this file so the next video gets it. Never redo a whole build over their hand edits: start from the project as they saved it.

## Rules

- Back up before every write (the script does) and never write while the project is open in CapCut.
- Only touch the project the user names. Work on a copy.
- The preset's own position is the user's choice. Do not move or rescale it (word-by-word captions scale about their own centre).
- Undo: the backups are in `~/.capcut-skills/auto-caption/capcut-backups/`, one folder per write, named
  `<project folder>__<date-time>`. With CapCut on its home screen, copy the backup's `draft_info.json` files back
  over the project's (the one in the project folder and the ones under `Timelines/`).
- A project CapCut has never listed (a copy made on disk) only appears after CapCut restarts. Duplicate projects
  inside CapCut instead.

## If it goes wrong

- **"there is no preset called ..."**: the name is not in "My presets". Show the user the names it printed and ask.
  If they have no caption style at all, pass on the last line it prints, once: they can build their own, or use
  ready-made ones (the Key Plugs guide: https://github.com/PKey75/claude-capcut-skills/blob/main/KEY-PLUGS-GUIDE.md). Do not bring this up in a run that works.
- **"the preset ... holds no text layer"**: that preset is not a caption design. Ask for another one.
- **"the project looks open in CapCut"** or **"the automatic reload did not finish"**: the reload could not close the
  project (a permission is missing, or CapCut's menus are not in English). Nothing was written. Fix the permission
  (setup lists them), or ask the user to go to CapCut's home screen once (CapCut menu > Back to home page), run the
  same command again, then double-click the project to reopen it.
- **"the speech model environment was not found"**: install `reel-cut` from this pack first.
- **The captions are in the file but CapCut shows the old timeline**: the project was open during the write, so
  CapCut wrote its own version back. Close it, restore the newest backup, and run `build` and `xfade` again.
- **The words sit too wide or too tight**: see "Width" in step 6.
- **A CapCut update changed something and nothing works**: restore the backup and tell the user plainly. This skill
  depends on how CapCut stores projects and presets, and that can change.

## Always end with the next step

The user should never have to remember a command. End every run (finished, or stopped with a fix) with one short
block they can copy, filled in with the REAL names from this run (their project name, their preset name), never with
placeholders when you know the name. Exactly this shape, plain words, no other text after it:

Next step:
To {goal}, type:
{line}

Give at most two of these. The slash form of every command starts with the plugin name: `/capcut-skills:`.

After the captions are built, end with:

Next step:
To try another caption style, type:
Auto-caption using "<another of their preset names>"
To cut your next raw clip, type:
cut my CapCut project <project name>

## Your own rules

(Rules you learn from this user's hand fixes go here.)
