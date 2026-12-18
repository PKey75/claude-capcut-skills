---
name: capcut-find
description: Find a CapCut project by its name on this Mac and, if asked, show its folder or say how to open it. Use for /capcut-find <name>, "find my CapCut project <name>", "where is my project <name>", "which CapCut projects do I have", "what's my latest CapCut project", or before any other CapCut skill when the user names a project loosely - even if they don't say "skill".
---

# Find a CapCut project by name

Mac only. It reads where CapCut keeps projects from CapCut's own settings (Settings > Projects; a moved projects
folder is found too), so nothing has to be set up. Script: `scripts/capcut_find.py` next to this file (inside this skill's base directory). Run it with `python3`. Nothing to install.

## Steps

1. **Search:** `python3 scripts/capcut_find.py "<what the user called it>"`.
   Case, spaces, symbols and part of the name are fine ("cut test", "reel 1", "CUTTEST").
   No name given ("my latest project", "what do I have"): run it with no name; it lists the 15 newest, `*` = open in CapCut now.
2. **Answer in one or two lines:** the project's exact name, when it was last edited, its length, and whether it is open.
   - Several projects share the name: list them (newest first, with dates and lengths) and ask which one. Say that
     renaming one in CapCut tells them apart.
   - Nothing matches: show the newest projects it printed and ask which one they meant.
3. **Details** when asked (or when the next step needs the folder): `... "<name>" --info` gives the folder and the cover image.
   Show the cover with the Read tool if the user wants to see which one it is.
4. **Show the folder** when asked: `... "<name>" --reveal` (Finder).
5. **Open it in CapCut** when asked. The script itself never clicks in CapCut.
   - If you have a screen-control tool (computer use): ask for access to CapCut first, bring CapCut to the front on its
     home screen (if a project is open: CapCut menu > Back to home page), type the exact name into the home screen's
     search box and double-click its tile.
   - If you do not: tell the user the exact name and ask them to double-click that project on CapCut's home screen.
   Then run the search again: `*` in front of the name means it is open.

## Rules

- Read only. Never move, rename, copy or delete projects or their files.
- A project found here is the one the other CapCut skills in this pack should use: pass its exact name on
  (`/reel-cut` also needs the folder from `--info`).
- Not found at all: CapCut keeps projects somewhere unusual. Ask the user to open CapCut > Settings > Projects, then
  run with `CAPCUT_DRAFTS="<that folder>" python3 scripts/capcut_find.py ...`. `--where` prints the folder in use.

## Always end with the next step

The user should never have to remember a command. End every run (finished, or stopped with a fix) with one short
block they can copy, filled in with the REAL names from this run (their project name, their preset name), never with
placeholders when you know the name. Exactly this shape, plain words, no other text after it:

Next step:
To {goal}, type:
{line}

Give at most two of these. The slash form of every command starts with the plugin name: `/capcut-skills:`.

After a project is found, end with:

Next step:
To cut this project with J-cuts, type:
cut my CapCut project <its exact name>     (or: /capcut-skills:reel-cut <its exact name>)
