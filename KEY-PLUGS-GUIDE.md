# Don't want to build your own caption style?

The caption skill in this pack needs one thing from you: a caption style saved as a preset in CapCut. This pack does not include any presets. You can design a style yourself in CapCut. Or you can use one that is already made.

**Key Plugs** is my pack of ready-made caption styles for CapCut. 200+ styles, with the fonts, colours and animation already set. Normally you drag a style onto your timeline and retype the words. With the caption skill, Claude types the words for the whole video.

Key Plugs is a separate product. It is not part of this repo.

## Use a Key Plugs style with the caption skill

1. Install Key Plugs the way its own install video shows: the Key Plugs project and its fonts.
2. Open the Key Plugs project in CapCut. Every style sits on the timeline as one clip.
3. Pick a caption style. The ones with one or two lines of text work best.
4. Save that style as a preset: select the clip on the timeline, right-click it and choose "Save as preset" (the wording can differ a little between CapCut versions).
5. Open "My presets" in CapCut. Your style is there now. Read its name. CapCut gives it a name like `My presets12` unless you type your own.
6. Go to CapCut's home screen. Your own project should be a copy and already cut. In Claude Code type, with the name you just read:

   ```text
   Auto-caption using "My presets12"
   ```

Claude listens to your video, plans the lines, and builds one copy of that style per caption. Then you open your project and look.

## What you get

- Real text layers, one per caption, built from the preset you saved. This is not CapCut's auto captions button.
- The look comes from the style. The words, the line breaks and the timing come from Claude, and you can ask it to change them.

## Good to know

- Not every style can carry captions. A style with no text in it (a background, for example) is refused with a clear message, and nothing in your project is changed.
- Styles with the words side by side work too. They hold fewer words per caption.
- The captions use the fonts as CapCut shows them on your Mac. If a style shows in the wrong font in the Key Plugs project, fix the font first, then save it as a preset.
- The limits of this pack still apply: Mac only (Apple Silicon), English speech, a 30 fps project, as it is, no support. See the README.

Key Plugs: https://www.keyplugs.com/?utm_source=github&utm_medium=guide&utm_campaign=claude-skills
