# Claude + CapCut Skills

Claude Code skills that find your CapCut project, cut your raw talking-head clip with J-cuts, and caption it with your own preset, on a Mac.

## Install (one paste)

Open Claude Code on your Mac and paste this:

```text
Install and set up the CapCut skills from github.com/PKey75/claude-capcut-skills
```

Claude installs the skills, checks your Mac and asks before it downloads anything (about 2 GB, once).
You do two things yourself: switch on two Mac permissions (Claude opens the right page for you), then quit and
reopen Claude Code. After that, just say what you want, for example `cut my CapCut project MY TEST`.

Prefer to type it yourself? In Claude Code: `/plugin marketplace add PKey75/claude-capcut-skills`, then
`/plugin install capcut-skills@capcut-skills`, restart Claude Code and say `set up my CapCut skills`.

### For Claude: how to install this

If a user asked you to install these skills, do exactly this:

1. Run: `claude plugin marketplace add PKey75/claude-capcut-skills && claude plugin install capcut-skills@capcut-skills`
   (if `claude` is not found, ask the user to type the two `/plugin` lines above, then go on).
2. Set up in this same session, no restart needed for it: find the setup file with
   `ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/capcut-skills/capcut-skills/*/skills/capcut-setup/SKILL.md | sort -V | tail -1`,
   read it and follow it. Its SKILLS folder is the `skills` folder in that path.
3. The skills load the next time Claude Code starts. Setup ends by telling the user to quit and reopen it.

## Requirements

- A Mac with Apple Silicon (M1 or newer). Windows is not supported yet.
- A paid Claude plan with Claude Code.
- CapCut desktop for Mac, English menus, on a Retina screen.

## The commands

Say it in plain words, or type the slash command. Plugin commands start with the plugin name, `/capcut-skills:`.

Try them on a copy first: in CapCut, duplicate a project (or make a new one with one raw talking-head clip) and give it a name you will type below.

- `find my CapCut project NAME OF YOUR TEST PROJECT` (or `/capcut-skills:capcut-find NAME OF YOUR TEST PROJECT`) finds your CapCut project by name.
- `cut my CapCut project NAME OF YOUR TEST PROJECT` (or `/capcut-skills:reel-cut NAME OF YOUR TEST PROJECT`) cuts your raw clip (last clean take of every line, pauses and restarts out) and adds J-cuts. Your open timeline updates on screen. This is the "reload tool".
- `Auto-caption using "NAME OF YOUR PRESET"` (or `/capcut-skills:auto-caption NAME OF YOUR PRESET`) builds real text layers, one per caption, from your own saved preset (the name shown under "My presets" in CapCut). This is not CapCut's auto captions button.

Work on a copy of your project. Not affiliated with CapCut, and a CapCut update can break it. Made by Patrik Key (@itspatrikkey).

## If it gets stuck

The screen looks frozen while the tool reloads the project. Open Spotlight (Cmd + Space), type `Terminal`, press Enter, type `pkill curtain` and press Enter. Or tell Claude: "run pkill curtain".

More fixes are inside each skill. Ask Claude: "run the selfcheck from the reel-cut skill and tell me what is missing".

## Like it?

If it saved you time, star the repo. It takes a second and helps others find it.

## No caption style yet?

See [KEY-PLUGS-GUIDE.md](KEY-PLUGS-GUIDE.md) for a ready-made style. Key Plugs presets for CapCut: https://www.keyplugs.com/?utm_source=github&utm_medium=readme&utm_campaign=claude-skills

## Want the whole reel edited for you?

Captee edits your reels in the browser: cuts, captions and style, no setup. https://captee.ai/?utm_source=github&utm_medium=readme&utm_campaign=claude-skills
